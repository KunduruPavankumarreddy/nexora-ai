"""Same-origin employee API. Do not mount the shared-key legacy API here."""

import asyncio
import json
import time
import uuid
from collections import defaultdict, deque
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from langsmith import tracing_context
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.core.policy import RestrictedTool
from app.observability.employee import lifespan, responses, reviews
from app.observability.tracing import span
from app.rag.extract import extract, screen
from app.rag.provider import Unavailable
from app.rag.readiness import inventory

from . import activity, federation, general, operations, vault, vector
from . import identity as auth
from . import repository as repo
from . import workflows as w
from .cache import cache
from .db import connect, health
from .extraction import read_upload
from .graph import Query, route, run

app = FastAPI(
    lifespan=lifespan, title="Nexora", docs_url=None, redoc_url=None, openapi_url=None
)
engine = connect()
sso = federation.settings()
federation.install(app, engine, sso)
limits = defaultdict(deque)
lock = Lock()
slots = BoundedSemaphore(6)
stats = {"requests": 0, "errors": 0, "total_ms": 0}


def fail(code, detail):
    return JSONResponse({"detail": detail}, status_code=code)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return fail(422, "Invalid input")


@app.exception_handler(RestrictedTool)
async def blocked(request, exc):
    return fail(422, "Remove sensitive or unsafe content")


@app.exception_handler(IntegrityError)
async def duplicate(request, exc):
    return fail(409, "Duplicate or conflicting record")


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return fail(503, "Database unavailable")


@app.middleware("http")
async def boundary(request: Request, call_next):
    start = time.monotonic()
    path = request.url.path
    mutation = request.method not in ("GET", "HEAD")
    if mutation and request.headers.get("x-nexora") != "1":
        return fail(403, "Missing request header")
    size = request.headers.get("content-length", "")
    if mutation and (
        not size.isdigit()
        or len(size) > 9
        or int(size) > (4200000 if path in {"/api/invoice", "/api/sources"} else 8192)
        or request.headers.get("transfer-encoding")
    ):
        return fail(413, "Invalid request size")
    login = path.rstrip("/") == "/api/login"
    with lock:
        bucket = limits[request.client.host if request.client else "local", login]
        while bucket and bucket[0] < start - 60:
            bucket.popleft()
        if len(bucket) >= (12 if login else 240):
            responses.labels("429").inc()
            return fail(429, "Try again later")
        bucket.append(start)
    if not slots.acquire(False):
        return fail(503, "Busy")
    trace = uuid.uuid4().hex
    try:
        with span("http", "enterprise", trace_id=trace) as item:
            try:
                response = await call_next(request)
            except Exception:  # noqa: BLE001 - do not expose private exception values
                response = fail(500, "Request failed")
            item["attributes"]["status"] = response.status_code
            item["attributes"]["route"] = getattr(
                request.scope.get("route"), "path", "unknown"
            )
    finally:
        slots.release()
    responses.labels(str(response.status_code)).inc()
    elapsed = round((time.monotonic() - start) * 1000)
    with lock:
        stats["requests"] += 1
        stats["errors"] += int(response.status_code >= 400)
        stats["total_ms"] += elapsed
    response.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "X-Request-ID": trace,
            "Server-Timing": f"app;dur={elapsed}",
        }
    )
    return response


@contextmanager
def transaction(request, write=False):
    with engine.begin() as db:
        if write and db.dialect.name == "sqlite":
            db.exec_driver_sql("BEGIN IMMEDIATE")
        yield db, auth.authenticate(db, request, write=write)


@app.get("/ready")
def ready():
    health(engine)
    return {"ready": True}


@app.post("/api/login")
def sign_in(data: auth.Login, request: Request, response: Response):
    if sso and not sso.local_login:
        raise HTTPException(403, "Use organization sign-in")
    with engine.begin() as db:
        auth.login(db, data, response, request)
    return {"ok": True}


@app.post("/api/refresh")
@app.post("/api/logout")
def session_action(request: Request, response: Response):
    with engine.begin() as db:
        auth.rotate(db, request, response, request.url.path == "/api/logout")
    return {"ok": True}


class SignOutAll(BaseModel, extra="forbid"):
    confirm: bool = Field(strict=True)


@app.post("/api/logout-all")
def sign_out_all(data: SignOutAll, request: Request, response: Response):
    with transaction(request, True) as (db, actor):
        if not data.confirm:
            raise HTTPException(422, "Confirmation required")
        auth.revoke_all(db, actor, response)
    return {"ok": True}


@app.get("/api/me")
def profile(request: Request):
    with transaction(request) as (_, actor):
        return {"name": actor.name, "permissions": sorted(actor.permissions)}


@app.get("/api/balance")
def balance(request: Request):
    with transaction(request) as (db, actor):
        return repo.balance(db, actor, w.today().year)


@app.get("/api/records/{kind}")
def records(request: Request, kind: str, page: int = 1):
    if not 1 <= page <= 10000:
        raise HTTPException(422, "Invalid page")
    with transaction(request) as (db, actor):
        return [
            dict(r)
            for r in db.execute(
                repo.listing(actor, kind).offset((page - 1) * 25).limit(25)
            ).mappings()
        ]


@app.get("/api/analytics")
def analytics(request: Request):
    with transaction(request) as (db, actor):
        return repo.analytics(db, actor)


@app.get("/api/models")
def model_state(request: Request):
    with transaction(request) as (_, actor):
        actor.require("admin")
    return asyncio.run(inventory())


@app.get("/api/metrics")
def metrics(request: Request):
    with transaction(request) as (db, actor):
        ratings = activity.ratings(db, actor)
        with lock:
            return {**stats, **ratings, **cache.stats}


@app.post("/api/general")
def general_answer(request: Request, data: Query):
    with transaction(request) as (_, actor):
        computed = general.calculation(data.query)
        if computed is not None:
            return computed
    result = asyncio.run(general.answer(data.query))
    with transaction(request) as (_, current):
        if current != actor:
            raise HTTPException(409, "Access changed. Retry.")
    return result


@app.post("/api/chat")
def chat(request: Request, data: Query):
    with transaction(request, True) as (db, actor):
        screen(data.query)
        with tracing_context(enabled=False):

            def compute():
                return run(data.query, db, actor)

            result = (
                cache.run(db, actor, data.query, compute)
                if route(data.query) == "knowledge"
                else compute()
            )
        result["message_id"] = activity.receipt(db, actor, result)
        return result


@app.post("/api/leave")
def leave(request: Request, data: w.LeaveInput):
    with transaction(request, True) as (db, actor):
        return w.proposal(
            db, actor, "leave", w.leave_details(db, actor, data.start, data.end)
        )


@app.post("/api/invoice")
async def invoice(request: Request, file: UploadFile):
    def authorize():
        with transaction(request):
            pass

    await run_in_threadpool(authorize)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".png", ".jpg", ".jpeg"}:
        raise HTTPException(422, "Unsupported invoice format")
    try:
        with TemporaryDirectory() as folder:
            path = Path(folder) / ("receipt" + suffix)
            path.write_bytes(await file.read(4194305))
            _, pages = await run_in_threadpool(asyncio.run, extract(path, None))
            text = "\n".join(pages)
            if len(text) > 60000:
                raise ValueError
    except ValueError:
        raise HTTPException(
            422, "Could not extract invoice; try a text receipt"
        ) from None

    def propose():
        with transaction(request, True) as (db, actor):
            return w.invoice(db, actor, text)

    return await run_in_threadpool(propose)


class Confirmation(operations.Confirmed):
    token: str = Field(min_length=40, max_length=60)


@app.post("/api/confirm")
def confirm(request: Request, data: Confirmation):
    with transaction(request, True) as (db, actor):
        return w.confirm(db, actor, data.token)


@app.post("/api/decision/{kind}/{key}")
def decide(
    request: Request, kind: Literal["leave", "expense"], key: int, data: w.Decision
):
    with transaction(request, True) as (db, actor):
        return w.decide(db, actor, kind, key, data.decision)


@app.post("/api/cancel/{key}")
def cancel(request: Request, key: int, data: operations.Confirmed):
    with transaction(request, True) as (db, actor):
        return w.decide(db, actor, "leave", key, "cancelled")


class Rating(BaseModel, extra="forbid"):
    helpful: bool = Field(strict=True)


@app.post("/api/feedback/{key}")
def feedback(request: Request, key: int, data: Rating):
    with transaction(request, True) as (db, actor):
        return activity.feedback(db, actor, key, data.helpful)


@app.get("/api/evaluation")
def evaluation(request: Request):
    with transaction(request) as (_, actor):
        actor.require("admin")
        path = (
            Path(__file__).resolve().parents[2]
            / "verification"
            / "business-v1-dev.json"
        )
        try:
            report = json.loads(path.read_text())
            portfolio = json.loads(
                (path.parent / "portfolio-1-1.7b-r2.json").read_text()
            )
            rag = json.loads((path.parent / "rag-1-reviewed-1.7b-r5.json").read_text())
        except (OSError, ValueError):
            raise HTTPException(503, "Evaluation reports unavailable") from None
        quality = rag["summary"]
        general = portfolio["summary"]
        return {
            "frozen_model": rag["model"],
            "frozen_release_checks": [
                {
                    "status": "Portfolio",
                    "count": general["successful"],
                    "total": general["total"],
                },
                {
                    "status": "RAG correctness",
                    "count": quality["passed"],
                    "total": quality["total"],
                },
                {
                    "status": "Grounded answers",
                    "count": quality["emitted"] - quality["unsupported"],
                    "total": quality["emitted"],
                },
            ],
            "false_refusals": quality["false_refusals"],
            "unsupported_answers": quality["unsupported"],
            "quality_gate": "Passed"
            if portfolio["gate"] and rag["gate"]
            else "Not met",
            "dataset": report["dataset"],
            "split": report["split"],
            "passed": report["passed"],
            "total": report["total"],
            "categories": [
                {"status": k, "count": v[0], "total": v[1]}
                for k, v in report["groups"].items()
            ],
        }


@app.exception_handler(Unavailable)
@app.exception_handler(TimeoutError)
async def knowledge_unavailable(request, exc):
    return fail(
        503, "Private knowledge unavailable. Check local models and document key."
    )


@app.get("/api/sources")
def sources(request: Request):
    with transaction(request) as (db, actor):
        return vault.sources(db, actor)


@app.get("/api/sources/{version}/pages/{page}")
def preview(request: Request, version: str, page: int):
    with transaction(request) as (db, actor):
        return vault.preview(db, actor, version, page)


@app.post("/api/sources")
def index_source(request: Request, file: UploadFile, replace: str | None = None):
    with transaction(request) as (_, actor):
        pass
    try:
        kind, pages = read_upload(file)
        values = asyncio.run(vault.prepare(actor, file.filename or "", kind, pages))
    except ValueError:
        raise HTTPException(
            422,
            "Unsupported, sensitive or oversized source. Use simple structured text.",
        ) from None
    with transaction(request, True) as (db, current):
        receipt = vault.save(db, current, values, replace)
    vector.invalidate(replace)
    return receipt


class Removal(operations.Confirmed):
    token: str = Field(pattern=r"^[0-9a-f]{32}$")


@app.post("/api/sources/remove")
def remove_source(request: Request, data: Removal):
    with transaction(request, True) as (db, actor):
        vault.erase(db, actor, data.token)
    vector.invalidate(data.token)
    return {"removed": True}


@app.post("/api/search")
def search(request: Request, data: Query):
    with transaction(request) as (db, actor):
        screen(data.query)
        snapshot = vault.Snapshot(db, actor)
    result = asyncio.run(vault.ask(snapshot, data.query))
    with transaction(request) as (db, current):
        if current != actor or vault.versions(db, current) != snapshot.rev:
            raise HTTPException(409, "Sources or access changed. Retry.")
        reviews.labels(result["verification"]).inc()
        return result


@app.post("/api/tickets/{key}")
def transition(request: Request, key: int, data: operations.Transition):
    with transaction(request, True) as (db, actor):
        return operations.ticket(db, actor, key, data.status)


@app.get("/api/accounts")
def directory(request: Request):
    with transaction(request) as (db, actor):
        return operations.directory(db, actor)


@app.post("/api/accounts/{key}")
def assign(request: Request, key: int, data: operations.Assignment):
    with transaction(request, True) as (db, actor):
        return operations.assign(db, actor, key, data)


# Serve the production bundle only when built; Vite proxies /api in development.


bundle = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if bundle.is_dir():
    app.mount("/", StaticFiles(directory=bundle, html=True), name="workspace")
