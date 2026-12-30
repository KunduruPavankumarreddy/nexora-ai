# 0001 — Keep one authoritative transactional store

Accepted for the laptop release. Retain the modular monolith, PostgreSQL (SQLite for disposable development), and local Ollama. Redis and Qdrant are rebuildable accelerators; verify authority and content against SQL and degrade to local processing when replicas fail. Do not issue a business mutation on a retry of inference. Prefer deterministic tools, conservative refusal and explicit confirmation over speculative writes.

Trade-off: one worker, bounded concurrency, no horizontal availability or distributed rate-limit claims. The evaluation and employee paths must share the reviewer; development labels are not release evidence by themselves.


The deployment separates owner-only DDL and seed privileges into a short-lived job. The runtime process receives its own credential and no permission to modify audit rows or role definitions. Both profiles share the application image. Deployment verification uses an isolated Compose project, not a copy of the existing installation.
