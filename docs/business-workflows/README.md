# Employee API contracts
Same-origin JSON under /api. Mutations require X-Nexora: 1 and a known Content-Length. Sessions are HttpOnly cookies, not the legacy API key. Do not log bodies or cookies. The browser client is [here](../../frontend/src/api.ts). See [integration tests](../../tests/test_enterprise_api.py) for an executable contract.

| Method and path | Inputs and effects |
|---|---|
| POST /login, /refresh, /logout | login and password; rotate with empty JSON; revoke with empty JSON |
| POST /logout-all | literal JSON confirm=true; revoke every session of the current user and audit |
| GET /me, /balance | authenticated profile and available days; no employee selector |
| POST /general | JSON query, 2–400 characters. Exact calculator or educational concept only. Returns kind (calculation or explanation) and answer; no citations, business records, proposals or persistence. 401 expired, 409 access changed, 422 unsupported/unsafe, 503 local busy or unavailable. |
| POST /chat | query string in JSON. Returns route, steps, verification, sources, response ID and optional proposed action |
| POST /leave | ISO start and end. One UTC policy year; working days only |
| POST /invoice | multipart file. One domestic travel receipt with one INR total. Amounts in paise |
| POST /confirm | token from proposal and confirm=true. Retries return the original receipt |
| POST /decision/{leave or expense}/{id} | decision=approved or rejected. Manager direct reports or same-organization finance. No self-approval |
| POST /cancel/{id} | literal JSON confirm=true; owner cancels pending leave, releasing reserved days |
| GET /records/{kind}?page=1 | 25 rows: leave, expenses, tickets, policies, history, leave-inbox, expense-inbox or audit |
| GET /analytics | department counts for managers, minimum cohort five |
| POST /feedback/{message_id} | helpful boolean for own receipt |
| GET /metrics, /evaluation, /models | administrator counters, frozen quality scorecards and installed model availability (no output text) |
| GET /sources/{version}/pages/{page} | authenticated owner-only extracted passages for an exact version; stale and foreign versions return 404 |
| GET or POST /sources | list or upload own documents; replace query parameter must match version and filename |
| POST /sources/remove | token=version and confirm=true |
| POST /search | query against authorized files only; exact quote or abstention |

The supervisor uses bounded intent patterns. Unsupported dates go to the form. Ticket submissions contain the issue description, not a transcript. Approved claims create reimbursement records, not payments. A denial or duplicate business decision cannot double-debit a balance. A browser confirmation is not a cryptographic signature.

```mermaid
sequenceDiagram
 Employee->>Supervisor: Apply for three days next week
 Supervisor->>HR: Authenticated actor
 HR->>Ledger: Policy, holidays, overlap, available days
 HR-->>Employee: Proposed dates + expiring token
 Employee->>Ledger: Explicit confirmation
 Ledger->>Ledger: Lock, revalidate, reserve, audit
 Manager->>Ledger: Decide direct report request
 Ledger->>Ledger: Release reservation, debit if approved, audit
 Ledger-->>Employee: Updated balance
```

Support agents use GET /api/records/queue and POST /api/tickets/{id} with status=in_progress or resolved and confirm=true. Owners can escalate open tickets with status=escalated. Administrators list other enabled accounts at GET /api/accounts and assign non-administrator roles with POST /api/accounts/{id} (role, granted and confirm=true). A change revokes active sessions.


The copilot can pair two authorized reads in one transaction. Each receives its own reviewer pass. Use separate requests for proposals. Explicit ISO ranges and one to five working days next week use the configured holidays; ambiguous instructions do not submit. Boolean confirmation markers must be literal JSON true, not a string or number. The private viewer renders extracted text, not executable source markup.

The admin scorecard shows historical aggregates, not live measurements. Private evaluation tools and submissions are excluded.
