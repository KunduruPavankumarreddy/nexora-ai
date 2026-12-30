"""Local, metadata-only spans. No prompts, SQL, code, responses or secrets."""
import json
import logging
import os
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from threading import Lock
from app.config.settings import settings

_lock = Lock()

_active = ContextVar("active_span", default=None)
logger = logging.getLogger(__name__)


def trace_path():
    return Path(os.getenv("TRACE_FILE", settings.TRACE_FILE))


def _write(record):
    if os.getenv("TRACE_ENABLED", str(settings.TRACE_ENABLED)).lower() == "false":
        return
    try:
        path = trace_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = (json.dumps(record, allow_nan=False) + "\n").encode()
        with _lock:
            if path.exists() and path.stat().st_size >= settings.TRACE_MAX_BYTES:
                path.replace(path.with_name(path.name + ".1"))
            with open(path, "ab", opener=lambda f, flags: os.open(f, flags, 0o600)) as stream:
                stream.write(data)
    except (OSError, ValueError, TypeError):
        logger.warning("Could not persist trace span")


@contextmanager
def span(kind, name, *, trace_id=None, parent_id=None, **attributes):
    parent = _active.get()
    if parent and (trace_id is None or trace_id == parent["trace_id"]):
        trace_id = trace_id or parent["trace_id"]
        parent_id = parent_id or parent["span_id"]
    record = {
        "trace_id": trace_id or uuid.uuid4().hex,
        "span_id": uuid.uuid4().hex,
        "parent_id": parent_id,
        "kind": kind,
        "name": name,
        "start_ms": time.time_ns() / 1_000_000,
        "status": "ok",
        "attributes": attributes,
    }
    begin = time.perf_counter()
    token = _active.set(record)
    try:
        yield record
    except BaseException as exc:
        record["status"] = "cancelled" if type(exc).__name__ in (
            "CancelledError", "GeneratorExit"
        ) else "error"
        record["attributes"]["error_type"] = type(exc).__name__
        raise
    finally:
        record["duration_ms"] = round((time.perf_counter() - begin) * 1000, 3)
        _active.reset(token)
        _write(record)
        if os.getenv("NEXORA_MONITORING") == "true":
            from app.observability.employee import observe
            observe(record)


def annotate(**attributes):
    current = _active.get()
    if current is not None:
        current["attributes"].update(attributes)


def traced_tool(func):
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        with span("tool", self.name) as item:
            result = func(self, *args, **kwargs)
            if isinstance(result, dict) and result.get("status") == "error":
                item["status"] = "error"
            return result
    return wrapper
