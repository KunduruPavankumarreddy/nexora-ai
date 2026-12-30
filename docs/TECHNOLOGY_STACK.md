# Technology map

Follow one request from the browser to the system that can answer it. See [architecture](architecture.md), [trade-offs](DESIGN_DECISIONS.md) and [costs](../THIRD_PARTY.md).

| Layer | What actually runs | Why it is here |
| --- | --- | --- |
| Client | React 19, TypeScript, Vite 8, Tailwind CSS 4, Lucide, browser fetch | Typed forms and role-filtered navigation. Same-origin cookies; rendering a link is not authorization. Node 24 builds static assets; no separate frontend server at runtime. |
| HTTP | Python 3.12, FastAPI, Uvicorn, Pydantic/settings, python-multipart, python-dotenv | Validated shapes, upload limits, bounded operations and redacted errors. One process serves the SPA and API. |
| Identity | argon2-cffi, opaque random cookies, SQL session digests, Authlib and itsdangerous | Password verification and session revocation. Optional signed OIDC flow with S256, nonce and explicit identity mapping. |
| Business rules | LangGraph StateGraph, typed Python handlers, SQLAlchemy Core, Alembic, psycopg 3 | Deterministic route → scoped evidence → review → response. Separate server-side proposal/confirmation transactions. The legacy pilot is excluded. |
| Persistence | SQLite for lightweight development; PostgreSQL 17 for standard | SQL remains authoritative for identity, rights, business state, receipts and encrypted private sources. Connection and lock waits bounded on PostgreSQL. |
| Retrieval | NumPy, local MiniLM 384-dimensional vectors, lexical BM25, reciprocal rank fusion, optional Qdrant client/server, HTTPX → Ollama Qwen3 1.7B | Eligible candidates only, up to four quotes for model selection; server checks provenance, predicate, contradictions and access again. No learned cross-encoder. |
| Extraction | pypdf, Poppler, Tesseract, defusedxml, ZIP and CSV readers, cryptography/Fernet | Bounded text and OCR extraction, simple Office tables, encrypted source payloads. Not arbitrary visual reasoning, macro execution or full spreadsheet calculation. |
| Acceleration | Python ordered cache, redis-py, Redis 8 | Exact approved policy entries only. Revalidate SQL permissions and versions; fall back locally. No semantic cache of employee answers. |
| Operations | Docker Compose, prometheus-client, Prometheus, OpenTelemetry SDK/OTLP HTTP collector and Grafana | Optional local counters, latency and dashboard queries. Not a hosted tracing service. |
| Verification | uv + uv.lock, npm lock, Ruff, pytest, Playwright/Edge or Chromium, Prettier | Locked development and CI checks; local execution does not prove hosted status. |

See [dependency notices](../THIRD_PARTY.md).

No external judge services are required. Experimental judge environments are not distributed.
