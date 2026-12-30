"""Single-identity, local extractive RAG. A model can select evidence, never write a citation."""
import asyncio
import base64
from cryptography.fernet import Fernet, InvalidToken
from collections import OrderedDict
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from uuid import uuid4

import numpy as np

from app.config.settings import settings
from app.observability.tracing import span, annotate
from app.rag.extract import passages, screen
from app.rag.provider import Local, COUNTS, EMBED, Unavailable, endpoint

ABSTAIN = "I couldn't verify an answer in the indexed sources."
STOP = set("a an and are as at be by can did do does for from give how i in is it many me of on or please tell the to was what when where which who why with".split())


def words(value):
    return set(re.findall(r"\w+",value.casefold())) - STOP


class Index:
    def __init__(self,path=None):
        self.path=Path(path or os.environ.get("RAG_DB",".rag/index.sqlite3"))

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if self.path.is_symlink():
            raise ValueError("Invalid storage location")
        if not self.path.exists():
            self.path.touch(mode=0o600,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=3)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("CREATE TABLE IF NOT EXISTS documents(version TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            with db:
                yield db
        finally:
            db.close()

    def key(self):
        # For managed deployments mount a secret separately from the data volume.
        supplied=os.environ.get("RAG_KEY_FILE")
        path=Path(supplied) if supplied else self.path.with_suffix(".key")
        if path.is_symlink():
            raise Unavailable("Invalid index key path")
        if not path.exists():
            if supplied:
                raise Unavailable("Missing managed key")
            with self.connection() as db:
                if db.execute("SELECT 1 FROM documents LIMIT 1").fetchone():
                    raise Unavailable("Restore the original key or rebuild the index")
            try:
                with open(path,"xb",opener=lambda name,flags:os.open(name,flags,0o600)) as out:
                    out.write(Fernet.generate_key())
            except FileExistsError:
                pass
        key=path.read_bytes().strip()
        if os.name=="posix" and (path.stat().st_mode & 0o077):
            raise Unavailable("Restrict index key permissions to the owner")
        return key

    def documents(self,db,cipher):
        for version,blob in db.execute("SELECT version,payload FROM documents ORDER BY version"):
            try:
                doc=json.loads(cipher.decrypt(blob))
            except InvalidToken:
                raise Unavailable("Index authentication failed") from None
            if doc["version"]!=version or doc["embedding"]!=EMBED:
                raise Unavailable("Index metadata mismatch")
            yield doc

    def sources(self):
        cipher=Fernet(self.key())
        with self.connection() as db:
            return [(d["source"],d["kind"],len(d["chunks"])) for d in self.documents(db,cipher)]

    def remove(self,name):
        cipher=Fernet(self.key())
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            for doc in self.documents(db,cipher):
                if doc["source"]==name:
                    db.execute("DELETE FROM documents WHERE version=?",(doc["version"],))
                    return len(doc["chunks"])
        return 0

    async def add(self,provider,name,kind,pages,replace=False):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,95}",name):
            raise ValueError("Use a simple filename up to 96 characters")
        screen(name)
        chunks=passages(pages)
        version=uuid4().hex
        if not replace and any(row[0]==name for row in self.sources()):
            raise ValueError("Source already present. Use --replace for an intentional update.")
        vectors=[]
        for i in range(0,len(chunks),16):
            vectors.extend(await provider.embed([s for _,s in chunks[i:i+16]]))
        encoded=[(p,s,base64.b64encode(v.astype("<f4").tobytes()).decode("ascii"))
                 for (p,s),v in zip(chunks,vectors,strict=True)]
        cipher=Fernet(self.key())
        payload=cipher.encrypt(json.dumps(dict(source=name,kind=kind,embedding=EMBED,
                                                version=version,chunks=encoded)).encode())
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            count=len(chunks)
            for doc in list(self.documents(db,cipher)):
                if doc["source"]==name:
                    if not replace:
                        raise ValueError("Source already present")
                    db.execute("DELETE FROM documents WHERE version=?",(doc["version"],))
                else:
                    count+=len(doc["chunks"])
            if count>2000:
                raise ValueError("Local index limit reached")
            db.execute("INSERT INTO documents VALUES(?,?)",(version,payload))
        return len(chunks)

    def revision(self):
        key_id=hashlib.sha256(self.key()).digest()
        with self.connection() as db:
            versions=tuple(row[0] for row in db.execute("SELECT version FROM documents ORDER BY version"))
        return key_id,versions,self.path.stat().st_mtime_ns

    def fetch(self):
        cipher=Fernet(self.key())
        with self.connection() as db:
            return [(d["source"],d["version"],d["kind"],page,i,text,base64.b64decode(vector))
                    for d in sorted(self.documents(db,cipher),key=lambda d:d["source"])
                    for i,(page,text,vector) in enumerate(d["chunks"],1)]


def rank(query,vector,rows,limit=4,*,normalized_match=None):
    terms=words(query)
    # Do not answer about one named subject using another subject's evidence.
    names={w.casefold() for w in re.findall(r"\b[A-Z][a-zA-Z0-9_-]+\b",query)}
    anchors=(names & terms) | {w for w in terms if w.isdecimal()}
    found=[]
    drops={"anchor":0,"similarity":0,"coverage":0,"score":0}
    for source,version,kind,page,part,text,blob in rows:
        overlap=terms & words(text)
        similarity=float(np.dot(vector,np.frombuffer(blob,dtype="<f4")))
        coverage=len(overlap)/max(len(terms),1)
        if not np.isfinite(similarity):
            raise Unavailable("Invalid index vector")
        if similarity<.40 or not anchors.issubset(overlap):
            drops["similarity" if similarity<.40 else "anchor"]+=1
            continue
        # A second lexical view for inflections only. Never normalize
        # named/numeric anchors. Require strong dense and predicate support.
        if coverage<.50 and normalized_match and anchors and similarity>=.70:
            forms=words(text)
            inflected={w for w in terms-overlap if len(w)>3 and
                       {w+"s", w+("d" if w.endswith("e") else "ed")} & forms}
            expanded=len(overlap|inflected)/len(terms)
            if expanded>=.50 and normalized_match(query,text):
                coverage=expanded
        if coverage<.50:
            drops["coverage"]+=1
            continue
        score=.72*similarity+.28*coverage
        # Only hybrid retrieval can credit full normalized predicate coverage.
        # Exact anchors, vector and lexical floors still apply.
        if (score < .70 <= .72*similarity+.28 and normalized_match is not None
                and normalized_match(query,text)):
            score=.72*similarity+.28
        # Conservative development-set cutoff. The evaluation records false refusals too.
        if score < .70:
            drops["score"]+=1
            continue
        found.append(dict(source=source,version=version,kind=kind,page=page,part=part,
                          quote=text,score=round(score,4)))
    annotate(scoped_rows=len(rows),eligible_count=len(found),**{"rejected_"+k:v for k,v in drops.items()})
    # Withhold answers where otherwise identical statements disagree on numbers.
    seen={}
    for item in found:
        value=item["quote"].casefold()
        pattern=re.sub(r"\d+(?:\.\d+)?", "#", value)
        if pattern in seen and seen[pattern]!=value:
            annotate(numeric_conflict=True)
            return []
        seen[pattern]=value
    return sorted(found,key=lambda x:-x["score"])[:limit]


def grounded(result,rows):
    """Exact provenance test against independent stored text, not semantic correctness."""
    if result.get("status")=="abstained":
        return result.get("answer")==ABSTAIN and result.get("citations")==[]
    refs=result.get("citations",[])
    if result.get("status")!="supported" or len(refs)!=1:
        return False
    c=refs[0]
    return result.get("answer")==c.get("quote") and any(
        tuple(c.get(k) for k in ("source","version","kind","page","part","quote"))==row[:6]
        for row in rows)


class Engine:
    def __init__(self,index=None,provider=None,ttl=300,limit=128,ranker=rank):
        self.ranker=ranker
        self.index=index or Index()
        self.provider=provider or Local()
        self.cache=OrderedDict()
        self.ttl,self.limit=ttl,limit
        self.lock=asyncio.Lock()
        self.revision=None

    async def ask(self,query):
        query=query.strip()
        if not 1<=len(query)<=500:
            raise ValueError("Question must be 1 to 500 characters")
        screen(query)
        with span("rag","answer"):
            try:
                async with asyncio.timeout(85),self.lock:
                    return await self._ask(query)
            except TimeoutError:
                raise Unavailable("Retrieval deadline exceeded") from None

    async def _ask(self,query):
        rev=self.index.revision()
        identity=(rev, endpoint(), EMBED, settings.LLM_MODEL,
                  hashlib.sha256(settings.API_KEY.get_secret_value().encode()).digest())
        if identity!=self.revision:
            self.cache.clear()
            self.revision=identity
        key=hashlib.sha256(query.encode()).digest()
        entry=self.cache.get(key)
        if entry and entry[0]>time.monotonic():
            result=json.loads(entry[1])
            screen(result["answer"])
            screen(result["citations"][0]["source"])
            self.cache.move_to_end(key)
            COUNTS["cache_hits"]+=1
            annotate(cache_hit=True)
            return dict(result,cached=True)
        self.cache.pop(key,None)
        COUNTS["cache_misses"]+=1
        annotate(cache_hit=False)
        rows=self.index.fetch()
        candidates=[]
        if rows:
            with span("rag","retrieve"):
                vector=(await self.provider.embed([query]))[0]
                candidates=self.ranker(query,vector,rows)
        for c in candidates:
            screen(c["quote"])
            screen(c["source"])
        choice=0
        if candidates:
            with span("rag","select",candidate_count=len(candidates)):
                choice=await self.provider.choose(query,[c["quote"] for c in candidates])
        if type(choice) is not int or not 0<=choice<=len(candidates):
            raise Unavailable("Invalid evidence selection")
        annotate(selection="chosen" if choice else "declined" if candidates else "empty")
        if rev!=self.index.revision():
            raise Unavailable("Sources changed during retrieval")
        result=dict(answer=ABSTAIN,citations=[],status="abstained",cached=False)
        if choice:
            cited=candidates[choice-1]
            result.update(answer=cited["quote"],citations=[cited],status="supported")
        if not grounded(result, rows):
            raise Unavailable("Evidence check failed")
        COUNTS[result["status"]]+=1
        annotate(candidate_count=len(candidates),outcome=result["status"])
        if choice and self.ttl>0:
            self.cache[key]=(time.monotonic()+self.ttl,json.dumps(result))
            while len(self.cache)>self.limit:
                self.cache.popitem(last=False)
        return result
