"""Exact, permission-revalidated public-policy answers only. Not a transaction cache."""

import hashlib
import json
import os
import re
import time
from collections import Counter, OrderedDict
from threading import Lock

from cryptography.fernet import InvalidToken
from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config.settings import settings
from app.rag.provider import Unavailable

from . import repository as repo
from . import schema as s
from .resilience import Cooldown
from .vault import key


def intent_key(query, visible):
    """Equivalence is limited to an exact authorized policy title or identifier."""
    name = re.sub(
        r"^(?:please )?(?:show|display|read|what is) (?:the )?",
        "",
        query.strip().casefold(),
    ).rstrip("?.")
    matches = [
        r.code for r in visible if name in {r.code.casefold(), r.title.casefold()}
    ]
    if len(matches) == 1 and not re.search(r";|\band\b", query, re.IGNORECASE):
        return ["lookup", matches[0]]
    return ["exact", query]


class PolicyCache:
    def __init__(self, ttl=120, limit=128, remote=None):
        self.ttl = ttl
        self.limit = limit
        self.remote = remote
        self.cooldown = Cooldown()
        self.entries = OrderedDict()
        self.lock = Lock()
        self.stripes = [Lock() for _ in range(32)]
        self.stats = Counter()

    def lookup(self, digest):
        with self.lock:
            item = self.entries.get(digest)
            if item and item[0] > time.monotonic():
                self.entries.move_to_end(digest)
                self.stats["memory_hits"] += 1
                return json.loads(item[1])
            self.entries.pop(digest, None)
        if self.remote is None or not self.cooldown.allowed():
            return None
        success = False
        try:
            payload = self.remote.get("nx:" + digest)
            success = True
            if payload:
                saved = json.loads(key().decrypt(payload, ttl=self.ttl))
                if saved["key"] == digest and isinstance(saved["result"], dict):
                    self.stats["redis_hits"] += 1
                    return saved["result"]
        except (RedisError, InvalidToken, Unavailable, ValueError, KeyError, TypeError):
            self.stats["cache_errors"] += 1
        finally:
            self.cooldown.finish(success)
        return None

    def save(self, digest, result):
        with self.lock:
            self.entries[digest] = (time.monotonic() + self.ttl, json.dumps(result))
            self.entries.move_to_end(digest)
            while len(self.entries) > self.limit:
                self.entries.popitem(last=False)
        if self.remote is not None and self.cooldown.allowed():
            success = False
            try:
                payload = key().encrypt(
                    json.dumps({"key": digest, "result": result}).encode()
                )
                self.remote.setex("nx:" + digest, self.ttl, payload)
                success = True
            except (RedisError, Unavailable):
                self.stats["cache_errors"] += 1

            finally:
                self.cooldown.finish(success)

    def run(self, db, actor, query, compute):
        # Immutable version IDs are scoped to this deployment. Read live grants even on hits.
        d, v = s.documents.c, s.versions.c
        visible = db.execute(
            repo.policies(actor)
            .with_only_columns(d.code, d.title, v.id, v.revision)
            .order_by(d.code)
        ).all()
        identity = [
            "policy-v2",
            actor.org,
            actor.uid,
            sorted(actor.permissions),
            [list(r) for r in visible],
            settings.LLM_MODEL,
            intent_key(query, visible),
        ]
        digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        with self.stripes[int(digest[:2], 16) % len(self.stripes)]:
            result = self.lookup(digest)
            if (
                result
                and result.get("route") == "knowledge"
                and result.get("verification") == "record_checked"
                and isinstance(result.get("sources"), list)
                and len(result["sources"]) == 1
                and isinstance(result["sources"][0], str)
                and "proposal" not in result
            ):
                # Validate cached evidence against live content, even after restore.
                source = result["sources"][0]
                live = next(
                    (r for r in visible if f"{r.code} v{r.revision}" == source), None
                )
                if live and repo.policy(db, actor, live.code).body == result.get(
                    "answer"
                ):
                    return {**result, "cached": True}
            self.stats["misses"] += 1
            result = compute()
            if (
                result["verification"] == "record_checked"
                and result["route"] == "knowledge"
                and result["sources"]
                and "proposal" not in result
            ):
                self.save(digest, result)
            return {**result, "cached": False}


def configured():
    remote = None
    if os.getenv("NEXORA_REDIS") == "true":
        remote = Redis(
            host="redis",
            socket_connect_timeout=0.2,
            socket_timeout=0.25,
            retry=Retry(NoBackoff(), 0),
        )
    return PolicyCache(
        ttl=max(1, min(600, int(os.getenv("NEXORA_POLICY_TTL", "120")))), remote=remote
    )


cache = configured()
