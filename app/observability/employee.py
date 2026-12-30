"""Opt-in aggregate metrics and metadata-only OTLP. No automatic HTTP/SQL capture."""

import os
from contextlib import asynccontextmanager

from prometheus_client import Counter, Histogram, start_http_server

latency = Histogram(
    "nexora_step_seconds",
    "Elapsed time for fixed workflow steps",
    ["kind", "step", "result"],
)
responses = Counter("nexora_http", "HTTP outcomes by numeric status", ["status"])
tokens = Counter("nexora_tokens", "Reported local model tokens", ["step", "direction"])
generation = Counter(
    "nexora_generation_seconds", "Reported model decoding time", ["step"]
)
retries = Counter("nexora_model_retries", "Second attempts by operation", ["step"])
reviews = Counter("nexora_review", "Evidence review outcomes", ["outcome"])
tracer = None


def observe(record):
    kind, name = record["kind"], record["name"]
    if kind == "rag_model":
        if name not in {"chat", "embed"}:
            return
        a = record["attributes"]
        for key in ("input_tokens", "output_tokens"):
            if key in a:
                tokens.labels(name, key).inc(a[key])
        if "generation_ns" in a:
            generation.labels(name).inc(a["generation_ns"] / 1e9)
        if a.get("attempt", 1) > 1:
            retries.labels(name).inc()
    if kind not in {"rag_model", "http", "agent", "rag", "tool", "model", "workflow"}:
        return
    status = record["status"]
    latency.labels(kind, name, status).observe(record["duration_ms"] / 1000)
    if tracer:
        start = int(record["start_ms"] * 1_000_000)
        item = tracer.start_span(
            name,
            start_time=start,
            attributes={
                "nexora.kind": kind,
                "nexora.status": status,
                "nexora.trace_id": record["trace_id"],
                "nexora.span_id": record["span_id"],
                "nexora.parent_id": record["parent_id"] or "",
            },
        )
        item.end(end_time=start + int(record["duration_ms"] * 1_000_000))


@asynccontextmanager
async def lifespan(app):
    global tracer
    if os.getenv("NEXORA_MONITORING") != "true":
        yield
        return
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": "nexora"}))
    provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(endpoint="http://collector:4318/v1/traces", timeout=3),
            max_queue_size=512,
            max_export_batch_size=64,
        )
    )
    tracer = provider.get_tracer("nexora.employee")
    server, thread = start_http_server(9091)
    try:
        yield
    finally:
        tracer = None
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        provider.shutdown()
