import asyncio
import json

import httpx
import pytest

from app.config.settings import settings
from app.rag.provider import EMBED, Unavailable
from app.rag.readiness import preflight


def test_inventory_does_not_echo_unrelated_models():
    def respond(req):
        assert req.method == "GET" and req.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"name": "other"}]})

    result = asyncio.run(preflight(True, httpx.MockTransport(respond)))
    assert not result["ready"] and "other" not in str(result)


def test_warm_only_required_models():
    def respond(req):
        if req.method == "GET":
            return httpx.Response(
                200, json={"models": [{"name": settings.LLM_MODEL}, {"name": EMBED}]}
            )
        body = json.loads(req.content)
        if body["model"] == EMBED:
            return httpx.Response(200, json={"embeddings": [[1] * 384]})
        assert body["model"] == settings.LLM_MODEL
        return httpx.Response(
            200, json={"message": {"content": json.dumps({"choice": "A"})}}
        )

    result = asyncio.run(preflight(True, httpx.MockTransport(respond)))
    assert (
        result["ready"]
        and not result["installed"]["vision"]
        and result["repeat_ms"] >= 0
    )


def test_malformed_inventory_fails_closed():
    with pytest.raises(Unavailable):
        asyncio.run(
            preflight(
                False, httpx.MockTransport(lambda req: httpx.Response(200, json={}))
            )
        )


def test_measurements_omit_messages_and_invalid_values(monkeypatch):
    from prometheus_client import REGISTRY

    from app.observability import employee, tracing
    from app.rag.provider import Local, usage

    body = {
        "message": {"content": '{"choice":"A"}'},
        "prompt_eval_count": 10,
        "eval_count": 5,
        "eval_duration": 250000000,
        "thinking": "not-an-attribute",
    }
    assert (
        usage({"eval_count": True, "eval_duration": -1, "prompt_eval_count": "5"}) == {}
    )
    records = []
    monkeypatch.setattr(tracing, "_write", records.append)
    monkeypatch.setenv("NEXORA_MONITORING", "true")
    monkeypatch.setattr(employee, "tracer", None)

    def total():
        return (
            REGISTRY.get_sample_value(
                "nexora_tokens_total", {"step": "chat", "direction": "output_tokens"}
            )
            or 0
        )

    before = total()
    model = Local(httpx.MockTransport(lambda req: httpx.Response(200, json=body)))
    assert asyncio.run(model.choose("synthetic-input", ["synthetic-quote"])) == 1
    assert (
        total() - before == 5 and records[0]["attributes"]["generation_ns"] == 250000000
    )
    assert not any(
        s in str(records)
        for s in ["synthetic-input", "synthetic-quote", "not-an-attribute", "choice"]
    )
