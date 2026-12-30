# Release threat model

Protect sessions, employee records, document plaintext, embeddings and signing material against another employee, a malicious document, accidental telemetry exposure, stale replicas and concurrent/replayed requests.

- Untrusted browser: same-origin custom header, HttpOnly cookies, opaque digests, rotation and revocation. Business identity is never supplied by a model. Recheck grants, organization, ownership and direct reports in SQL.
- Untrusted files and text: size limits, isolated PDF parsing, OCR caps, content screening and exact quotation checks. A selector can pick an index or refuse, not write SQL, invoke a tool or invent citations.
- Replay and races: transactional policy validation, per-proposal locks, unique invoice references, state transitions and audit. No blind retries of mutations.
- Data egress: numeric telemetry and fixed labels only. No production data. Keep Docker and local inference on a trusted machine. Local administrators and compromised hosts are outside the isolation boundary.

Residual risks: filtering cannot detect all indirect commands, OCR and lexical checks can be wrong, and unprotected host access defeats loopback isolation. Require managed TLS, IdP policy, credential rotation, retention controls and independent review before production.


Database boundary: the runtime login can read the dedicated application schema, including password digests, but cannot change passwords or edit prior audit entries. A compromised runtime can still read tenant data and insert rows. Per-tenant row-level security and externally protected audit storage remain potential controls for a real deployment. A database owner and the Docker host remain trusted.

A normalized relation can still confuse a deadline with a price, an actor with a day, or a delayed start with a duration. The verifier rejects ambiguous values, invalid supported date/time forms and conflicting identified actors. English heuristics and reference substrings are not an entailment proof. Keep aggregate false-refusal counts distinct from unsupported emissions. Login format guidance runs before submission; the API remains authoritative and never echoes rejected credentials.

General AI has no access to employee state or business tools. Shape checks, content screening, a response schema and a single concurrent generation slot reduce risk but do not prevent every misleading answer or confidential user input. Do not submit sensitive data. The service does not use a failed workplace request as a prompt. Local OIDC tests use a temporary trust root and synthetic subject, never real MFA. Test HTTP on loopback is not network-safe; use different browser profiles because cookies are not port-scoped.

A warm peer cache is not evidence of a disclosure. The live test now checks that identical authorized aliases use different keys, then requires a cold peer miss on a fresh exact query. Do not clear shared cache entries just to make the assertion pass.

Treat duplicate JSON keys and unsolicited tool calls as invalid model replies. An example identical to its definition is not evidence of understanding. Reject these responses rather than executing, persisting or presenting them. A valid two-field answer still requires human factual review. Do not confuse local OIDC protocol verification with an identity-provider security audit.

Publication boundary: keep reviewer exports, response bundles, frozen answers and secret mounts outside Git and Docker build contexts. An ignored path is not encrypted. Prior public-facing samples are synthetic.
