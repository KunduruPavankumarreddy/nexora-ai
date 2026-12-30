# Nexora AI · Employee copilot

**Runnable AI-assisted portfolio project · Synthetic data · Not production-ready**

[**Try the interactive demo**](https://kundurupavankumarreddy.github.io/nexora-ai/) · [Run the real app locally](#run-on-windows) · [See verification results](#evidence-and-limitations)

The hosted demo is a browser-only simulation with predefined responses. It does not run an LLM or connect to an employee database.

Employees ask about leave, submit travel receipts and need policy answers. These requests look similar in chat but require different evidence. Nexora routes personal questions to SQL, private document questions to checked passages and business actions to an explicit confirmation step. The model does not grant permissions or commit transactions.

[Architecture diagrams](docs/portfolio/ARCHITECTURE.md) · [API](docs/business-workflows/README.md) · [Design decisions](docs/DESIGN_DECISIONS.md) · [Threat model](docs/threat-model.md) · [Dependency notices](THIRD_PARTY.md)

![Synthetic employee dashboard](docs/portfolio/overview.png)

## How it works

```mermaid
flowchart TD
  Browser[React + TypeScript] --> API[FastAPI: validate session and permissions]
  API --> Graph[LangGraph workplace supervisor]
  Graph --> Agent[HR / Finance / IT / Analytics / Knowledge]
  Agent --> SQL[(PostgreSQL: scoped records)]
  Agent -. eligible policies .-> Cache[(Redis / memory)]
  Agent --> Review[Review evidence and propose actions]
  Review -->|explicit confirmation| Commit[Recheck authority and commit once]
  Commit --> SQL
  API --> Private[Owner-filtered private documents]
  Private --> Search[MiniLM + BM25 + rank fusion]
  Search -. dense replica .-> Qdrant
  Search --> Selector[Ollama: select a passage or decline]
  Selector --> Verify[Check quote, numbers, contradictions and current access]
  API --> General[General AI: public concepts or exact arithmetic]
```

- **Business workflows:** Python 3.12, FastAPI, SQLAlchemy and Alembic. LangGraph routes bounded intents to handlers and a reviewer. The model cannot assign a role, select an employee or approve a transaction.
- **Knowledge:** authorized snapshots are decrypted after SQL filtering. The server considers at most four eligible passages and checks exact citation provenance. A missing or conflicting fact can lead to a refusal. Tesseract and Poppler support bounded local OCR.
- **Identity and storage:** Argon2 passwords, opaque HTTP-only sessions and resource-level checks. The migration job uses a different login from the running application. Redis policy hits require current SQL permissions and content; Qdrant is not an authority.
- **Operations:** Docker Compose serves the compiled web client and API on one origin. Optional Prometheus, Grafana and OpenTelemetry configuration is included. No hosted observability service is required.

**Want a preview without installing anything?** Open [the static walkthrough](showcase/index.html) in a browser from a local checkout. It is a simulation using fictional data and predefined responses, not the runnable backend. [Hosting boundary](docs/STATIC-DEMO.md).

## Run on Windows

Use a new checkout with Docker Desktop (Linux containers), Python 3.12, uv and host Ollama. Initial downloads need internet access and free disk space. No cloud keys, paid API or dedicated GPU required. Tested on a 16 GB Windows laptop. Start Docker Desktop and Ollama. From PowerShell in the repository root:

```powershell
docker version
docker compose version
ollama list
# Skip downloads for models already installed.
ollama pull all-minilm
ollama pull qwen3:1.7b
uv sync --locked --python 3.12
uv run --locked python scripts/create_db_secret.py
docker compose -f compose.nexora.yaml --profile standard up -d --build --wait
docker compose -f compose.nexora.yaml --profile standard exec -T employee alembic check
docker compose -f compose.nexora.yaml --profile standard run --rm --no-deps migrate python -m app.enterprise.seed
Invoke-RestMethod http://127.0.0.1:8017/ready
Start-Process http://127.0.0.1:8017
```

Set a **unique demo-only password of at least 14 characters** at the hidden seed prompt. The eight synthetic accounts share it. No password is supplied in this repository. The seed will not reset existing users. Keep generated keys private and preserve them with the database volume.

Sign in as **employee**, lowercase. Additional usernames: **peer**, **manager**, **hr**, **finance**, **support**, **admin**, **auditor**. Use separate browser profiles for different localhost installations; cookies are not port-scoped.

## Linux setup (guidance, not verified on native Linux)

Use Docker Engine with the Compose plugin, Python 3.12, uv and an Ollama server available to the container via the configured host gateway. Docker Desktop for Windows with Linux containers was tested, not a native Linux host. Loopback-only host Ollama may not be reachable from a Linux bridge. Use an isolated, firewall-restricted local connection or Docker Desktop; never expose Ollama to an untrusted network. Do not proceed with private documents until the in-container check succeeds.

```bash
docker version
docker compose version
ollama list
ollama pull all-minilm
ollama pull qwen3:1.7b
uv sync --locked --python 3.12
uv run --locked python scripts/create_db_secret.py
# For a dedicated personal checkout: restrict the directory and allow container UIDs to read mounted secrets.
chmod 700 .secrets
chmod 444 .secrets/{postgres,runtime,documents}.key
docker compose -f compose.nexora.yaml --profile standard up -d --build --wait
docker compose -f compose.nexora.yaml --profile standard exec -T employee alembic check
docker compose -f compose.nexora.yaml --profile standard exec -T employee python -m app.rag.readiness --warm
docker compose -f compose.nexora.yaml --profile standard run --rm --no-deps migrate python -m app.enterprise.seed
curl --fail http://127.0.0.1:8017/ready
```

Open http://127.0.0.1:8017. Use the password you set when prompted, not a database key. The same Compose stop and restart commands work on Linux. Do not use this personal-demo setup on a shared host.

## Five-minute walkthrough

1. As employee, choose My leave balance. Inspect the policy and ledger references. Screenshot balances reflect earlier synthetic activity.
2. Review a future working day in Leave. On a disposable installation only, confirm the proposal. Sign in as manager to approve it and inspect Department.
3. Upload [the synthetic receipt](samples/invoice.txt) to Invoice analysis. Check the eligible amount before submission. Finance approves claims; no payments are made. Support can resolve submitted IT tickets.
4. Upload [the sample PDF](samples/rag/operations.pdf) in Private documents. Ask how long the Atlas backup retention period is. Inspect the page, then remove the document. Try a missing fact to see an abstention.
5. In General AI, compare `Calculate 37 * 6` with a public concept explanation. The first uses exact arithmetic. The second is explicitly unverified. Admin sees historical evaluation aggregates; auditor sees event metadata.

![Employee answer with policy and ledger references](docs/portfolio/answer.png)
![Exact arithmetic without inference](docs/portfolio/calculation.png)

## Inspect the source

| Question | Entry points |
| --- | --- |
| How does a React click reach Python? | [UI](frontend/src/main.tsx), [API client](frontend/src/api.ts), [FastAPI](app/enterprise/api.py) |
| Who can read or change a record? | [Sessions](app/enterprise/identity.py), [SQL scopes](app/enterprise/repository.py), [permissions](app/enterprise/operations.py) |
| What prevents repeated writes? | [LangGraph](app/enterprise/graph.py), [proposals and confirmation](app/enterprise/workflows.py) |
| How are citations verified? | [Owner snapshots](app/enterprise/vault.py), [BM25 and fusion](app/rag/fusion.py), [reviewer](app/rag/verification.py) |
| How are services isolated? | [Compose](compose.nexora.yaml), [schema migrations](migrations/versions), [grants](app/enterprise/provision.py), [cache](app/enterprise/cache.py) |

## Test the public subset

```powershell
$env:TRACE_ENABLED='false'
uv run --locked python -m pytest -q
uv run --locked python -m app.evaluation.evidence
uv run --locked python -m app.rag.readiness --warm
```

The evidence command exercises the verifier on synthetic development passages. The warm check calls Ollama. To exercise retrieval and selection, add `--live --shortlist` to the evidence command. Optional vision inventory is not required.

For frontend checks use Node 24. Docker already builds the frontend; no second web server is needed.

```powershell
Push-Location frontend
npm ci
npm run lint
npm run build
Pop-Location
uv run --locked python -m scripts.browser_check
```

The browser harness uses a disposable SQLite fixture on port 8021 and expects Microsoft Edge on Windows. Set `$env:NEXORA_LIVE_SEARCH='true'` before launching to exercise the local models. Never run mutation tests on real or shared data.

## Evidence and limitations

| Measurement | Result | Interpretation |
| --- | --- | --- |
| Public Python suite | 234 passed | Included tests only, not the larger development repository |
| Public synthetic evidence checks | 102/102 | Forced selection, not end-to-end AI accuracy |
| Historical paired RAG study | 37/40 (92.5%) | 13 supported answers, 24 correct refusals and 3 false refusals. Below the 95% target. |
| Earlier human-adjudicated diagnostic | 5 false refusals out of 8 answerable questions | At most 7/12 correct. Formal human scoring pending; independence not independently established. |

The administrator dashboard displays historical aggregates: an earlier 32/36 RAG run, a separate 48/50 general pilot (23/25 concepts) and synthetic business checks. These are not live ratings for your installation. The pilot is not the employee General AI tab. Private submissions, answer keys and future assessment material are excluded. Fresh independent assessment remains pending. No production certification is claimed.

In isolated local verification the Docker stack passed schema drift checks, live Qwen3 and MiniLM inference, a seven-role Edge browser journey with document indexing and citation preview, and six competing confirmations producing one ticket and audit event. The standalone SQLite browser harness and image-only PDF extraction were also checked. This is local test evidence, not a production guarantee.

### Measurement context

The larger development repository recorded **455 passed, 0 failed, 1 optional native OCR skip**, excluding two live pilot modules. That suite overlaps the public suite; do not add the counts. The public suite had **234 passed, 0 failed, 0 skipped**. Development controls are not independent certification. In the earlier diagnostic, recall@4 was 75% and three emitted responses had exact relevant citations. A grade file was returned, but human provenance and formal scoring are pending. The result cannot exceed 7/12. Do not infer perfect accuracy from three citations.

A prior 40-case CPU study on a Windows i7-1255U / 16 GB laptop, using pre-indexed synthetic passages and local Qwen3 1.7B, measured 208.75 / 2036.56 / 2256.99 ms at P50/P95/P99. Python peak working set across both comparison arms was 139.62 MiB, excluding Ollama. The change recovered one answer but did not improve the median. These are historical development measurements, not a benchmark of this source export or an SLA.

### API guide

The [endpoint reference](docs/business-workflows/README.md) describes request shapes and authorization. The local readiness endpoint is public, but business calls require a session. Use the UI or inspect the [API tests](tests/test_enterprise_api.py) for the login, confirmation and denial flows. Interactive OpenAPI endpoints are disabled. Never share cookies, secret files or private uploads.

### License and scope

See [third-party notices](THIRD_PARTY.md). Original work is provided under the [MIT License](LICENSE), copyright © 2026 Kunduru Pavan Kumar Reddy. Third-party terms still apply. No demonstration video or public backend deployment is claimed.

## Stop, restart and troubleshoot

```powershell
docker compose -f compose.nexora.yaml --profile standard stop
# Next session, with Docker and Ollama running:
docker compose -f compose.nexora.yaml --profile standard up -d --wait
```

Do not remove volumes, replace keys or seed again. If 8017 is occupied, set `$env:NEXORA_PORT='8067'` before starting, keep the same port setting on subsequent commands and use the matching browser URL. The Compose project defaults to nexora-public. For parallel installations use a separate folder, project name and port.

Check service state with `docker compose -f compose.nexora.yaml --profile standard ps`. Readiness checks SQL, not model availability. Check host Ollama, Docker's host gateway and firewall if generation fails. Do not expose the model port publicly. This HTTP demo is for loopback only. A real deployment requires TLS, managed identity, tested recovery and independent security review.

See [technology map](docs/TECHNOLOGY_STACK.md), [architecture](docs/architecture.md) and [static demonstration](docs/STATIC-DEMO.md). This standalone export excludes the unrelated legacy application, raw traces, private evaluation system, rejected judge dependencies and original development history.
