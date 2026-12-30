"""Owner-only encrypted sources. SQL scopes rows before decryption and local inference."""

import asyncio
import base64
import hashlib
import json
import os
import re
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import delete, func, insert, select

from app.observability.tracing import annotate, span
from app.rag.engine import Engine
from app.rag.extract import passages, screen
from app.rag.provider import EMBED, Local, Unavailable
from app.rag.verification import review

from . import schema as s
from .identity import record
from .vector import rank

table = s.private_sources
provider = Local()


def scope(actor):
    actor.require("self")
    return (table.c.org_id == actor.org) & (table.c.user_id == actor.uid)


def key():
    path = Path(os.environ.get("NEXORA_DOCUMENT_KEY", ".secrets/documents.key"))
    try:
        return Fernet(path.read_bytes().strip())
    except (ValueError, OSError):
        raise Unavailable("Document key unavailable") from None


def decode(actor, row):
    try:
        doc = json.loads(key().decrypt(row.ciphertext.encode()))
    except InvalidToken:
        raise Unavailable("Document integrity failure") from None
    if (doc["org"], doc["uid"], doc["version"], doc["embedding"]) != (
        actor.org,
        actor.uid,
        row.version,
        EMBED,
    ):
        raise Unavailable("Source metadata changed")
    return doc


def sources(db, actor):
    rows = db.execute(select(table).where(scope(actor)).order_by(table.c.id.desc()))
    return [
        {"id": row.id, "name": decode(actor, row)["name"], "version": row.version}
        for row in rows
    ]


def preview(db, actor, version, page):
    row = db.execute(
        select(table).where(scope(actor), table.c.version == version)
    ).first()
    if not row:
        raise HTTPException(404, "Source unavailable")
    doc = decode(actor, row)
    parts = [
        {"part": i, "text": text}
        for i, (n, text, _) in enumerate(doc["chunks"], 1)
        if page == n
    ]
    if not parts:
        raise HTTPException(404, "Page unavailable")
    for part in parts:
        screen(part["text"])
    return {
        "version": version,
        "page": page,
        "pages": sorted({r[0] for r in doc["chunks"]}),
        "passages": parts,
    }


def erase(db, actor, version):
    removed = db.execute(
        delete(table)
        .where(scope(actor), table.c.version == version)
        .returning(table.c.id)
    ).first()
    if not removed:
        raise HTTPException(404, "Source not found")
    record(db, actor.uid, "source.deleted", removed.id)


async def prepare(actor, name, kind, pages):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,95}", name):
        raise ValueError
    screen(name)
    if re.search(r"@|\d{8,}", name + " " + "\n".join(pages)):
        raise ValueError
    chunks = passages(pages)
    if len(chunks) > 80:
        raise ValueError
    cipher = key()
    vectors = []
    async with asyncio.timeout(65):
        for i in range(0, len(chunks), 16):
            vectors.extend(
                await provider.embed([text for _, text in chunks[i : i + 16]])
            )
    encoded = [
        (page, text, base64.b64encode(v.astype("<f4").tobytes()).decode())
        for (page, text), v in zip(chunks, vectors, strict=True)
    ]
    version = uuid4().hex
    doc = {
        "uid": actor.uid,
        "org": actor.org,
        "name": name,
        "kind": kind,
        "chunks": encoded,
        "embedding": EMBED,
        "version": version,
    }
    return {
        "user_id": actor.uid,
        "org_id": actor.org,
        "name_digest": hashlib.sha256(
            f"{actor.org}:{actor.uid}:{name.casefold()}".encode()
        ).hexdigest(),
        "version": version,
        "ciphertext": cipher.encrypt(json.dumps(doc).encode()).decode(),
    }


def save(db, actor, values, replace):
    if (actor.uid, actor.org) != (values["user_id"], values["org_id"]):
        raise HTTPException(403, "Session changed")
    db.execute(select(s.users.c.id).where(s.users.c.id == actor.uid).with_for_update())
    if replace:
        found = db.scalar(
            select(table.c.id).where(
                scope(actor),
                table.c.name_digest == values["name_digest"],
                table.c.version == replace,
            )
        )
        if not found:
            raise HTTPException(409, "Source changed or filename mismatch")
        erase(db, actor, replace)
    if db.scalar(select(func.count()).select_from(table).where(scope(actor))) >= 20:
        raise HTTPException(409, "Source limit reached")
    resource = db.execute(insert(table).values(**values)).inserted_primary_key[0]
    record(db, actor.uid, "source.indexed", resource)
    return {"id": resource, "version": values["version"]}


def versions(db, actor):
    return tuple(
        db.scalars(select(table.c.version).where(scope(actor)).order_by(table.c.id))
    )


class Snapshot:
    def __init__(self, db, actor):
        self.rev = versions(db, actor)
        self.rows = []
        for row in db.execute(select(table).where(scope(actor)).order_by(table.c.id)):
            doc = decode(actor, row)
            self.rows.extend(
                (
                    doc["name"],
                    doc["version"],
                    doc["kind"],
                    page,
                    n,
                    text,
                    base64.b64decode(vector),
                )
                for n, (page, text, vector) in enumerate(doc["chunks"], 1)
            )

    def revision(self):
        return self.rev

    def fetch(self):
        return self.rows


async def ask(snapshot, query):
    # Deliberately don't reuse personalized answers; the caller checks revisions again.
    result = await Engine(snapshot, provider, ttl=0, ranker=rank).ask(query)
    with span("rag", "review"):
        checked = review(query, result, snapshot.rows)
        annotate(reason=checked["verification"])
        return checked
