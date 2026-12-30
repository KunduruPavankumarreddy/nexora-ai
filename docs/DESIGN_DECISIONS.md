# Design decisions and limits

1. **One backend, not a fleet.** A single deployable service shares the transaction boundary and avoids a message broker and Kubernetes overhead on 16 GB. Some controls, including request limits, are process-local. Multiple replicas would require shared rate limits, coordination and separate load evidence.
2. **Route by authority, not model confidence.** LangGraph supplies explicit branches and review. The model does not decide roles, run arbitrary SQL or confirm transactions. Determinism trades free-form coverage for auditability. Two compatible read requests may be combined; mutations remain separate.
3. **Calculate rather than predict.** Bounded exact fractions for supported arithmetic; integer paise and SQL for business decisions. A general definition is generated, not a policy answer. Keeping a separate tab prevents a failed business lookup from silently becoming speculative advice.
4. **Retrieve and quote rather than generate citations.** MiniLM supplies similarity, BM25 preserves rare words, rank fusion avoids comparing unlike scores directly. Exact anchors and conservative review reduce wrong-subject emissions but discard some correct paraphrases. Keep the original scorecard, track refusals by stage, and require fresh labels before claiming improvement. A bigger model did not fix the historical gate.
5. **Cache only what can be checked.** SQL ownership and versions outrank cached content. Encrypted Redis entries and opaque Qdrant references are rebuildable. Additional SQL reads cost latency but prevent stale privileges from becoming permission.
6. **Choose the smallest useful profile.** SQLite for a walkthrough, PostgreSQL for transactional concurrency and migration evidence, monitoring only for a drill. No real payment network, public domain, hosted IdP or paid inference is required. Production identity and independent review remain separate requirements.

Decision records: [transaction boundaries](adr/0001-local-release.md), [evidence](adr/0002-evidence.md), [general mode and evaluation](adr/0003-general.md).

7. **Keep human grading and deterministic metrics.** Only 7 of 20 local judge metric attempts returned scores. The rejected dependency stack also failed audit. Do not use an automated score as independent review.
