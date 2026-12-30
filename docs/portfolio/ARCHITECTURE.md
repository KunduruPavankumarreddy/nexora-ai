# Nine views of the local build

Read top to bottom. Solid arrows are implemented paths. Dotted edges are optional, never authorities. See [decisions](../DESIGN_DECISIONS.md), [stack](../TECHNOLOGY_STACK.md) and [threats](../threat-model.md).

## 1. System

```mermaid
flowchart LR
  UI[React and TypeScript] --> API[FastAPI single origin]
  API --> Graph[Business graph]
  API --> General[General AI]
  API --> Vault[Private knowledge]
  Graph --> SQL[(SQL authority)]
  Graph -. policy only .-> Cache[(LRU and Redis)]
  Vault --> SQL
  Vault -. dense replica .-> Q[(Qdrant)]
  General --> Calc[Exact fractions]
  General --> Local[Local Ollama]
  Vault --> Local
```

## 2. Request lifecycle

```mermaid
sequenceDiagram
  participant B as Browser
  participant F as FastAPI
  participant D as SQL
  B->>F: POST with cookie and X-Nexora
  F->>F: Bound request, validate input
  F->>D: Live session and grants
  alt Unauthorized
    F-->>B: Deny or request sign-in
  else Authorized business chat
    F->>D: Read scoped evidence, store route receipt
    F-->>B: Answer or time-limited proposal
    opt User explicitly confirms
      B->>F: Confirm token
      F->>D: Authenticate, lock, recheck, commit and audit
      F-->>B: Result or existing receipt
    end
  end
```

## 3. Bounded agents

```mermaid
flowchart LR
  Query --> Supervisor
  Supervisor --> HR[Balance or leave]
  Supervisor --> Finance
  Supervisor --> IT[Support]
  Supervisor --> Analytics
  Supervisor --> Policy[Knowledge]
  Supervisor --> Unknown
  HR & Finance & IT & Analytics & Policy & Unknown --> Reviewer
  Reviewer --> Response[Answer, proposal or refusal]
```

[Workflow](../../app/enterprise/graph.py): the supervisor routes typed intents, not arbitrary code. Two compatible reads run sequentially. Confirmation is outside the graph.

## 4. Ingestion and retrieval

```mermaid
flowchart TD
  Upload --> Limits[Screen type, size and content]
  Limits --> Parse[Text, tables or local OCR]
  Parse --> Embed[Passages and MiniLM vectors]
  Embed --> Store[(Encrypted owner-scoped SQL rows)]
  Request --> Scope[Filter by organization and owner]
  Store --> Scope
  Scope --> Snapshot[Decrypt permitted versions only]
  Snapshot --> Eligible[Subject, numbers, coverage and similarity]
  Eligible --> RRF[BM25 plus dense ordering]
  RRF --> Four[At most four candidates]
```

## 5. Evidence verification

```mermaid
flowchart TD
  Pool --> Check[Screen all, discard individually invalid passages]
  Check --> Model[Qwen chooses a letter or none]
  Model --> Quote[Verify exact stored quote and page]
  Quote --> Review[Full snapshot: predicates, units and conflicts]
  Review --> Fresh[Recheck session and versions]
  Fresh --> Answer
  Check -->|empty| Refuse
  Model -->|none| Refuse
  Review -->|inconsistent| Refuse
  Fresh -->|changed| Retry[Conflict; no stale answer]
```

Inconsistent provenance stops the request. A correct quote is not a proof of entailment.

## 6. Identity and authorization

```mermaid
flowchart LR
  Local[Argon2 login] --> Cookie[Opaque HTTP-only cookie]
  OIDC[Optional OIDC mapped subject] -.-> Cookie
  Cookie --> Hash[Session token digest]
  Hash --> Live[Expiry, enabled account, employee, organization, permissions]
  Live --> Role[Action permission]
  Role --> Resource[Owner, organization or reporting relation]
  Resource --> Operation
  Revoke[Logout or role change] --> Invalidate[Revoke affected sessions]
```

## 7. Database and cache

```mermaid
flowchart TD
  Request --> Grants[SQL visible policies and versions]
  Grants --> Key[User, org, grants, versions, model and intent]
  Key --> LRU[In-process bounded cache]
  LRU -->|miss| Redis[Encrypted Redis entry]
  LRU -->|hit| Verify[Compare current SQL body]
  Redis -->|hit| Verify
  Redis -->|miss or unavailable| Compute[Compute with current SQL facts]
  Verify -->|stale| Compute
  Verify -->|valid| Return
  Compute --> Return
```

No general, HR ledger, transaction or private document answer is served from this policy cache.

## 8. Evaluation separation

```mermaid
flowchart LR
  Dev[Developer controls] --> Improve[Change logic and regress]
  Human[Two separate returns] --> C[Human adjudication and protocol]
  C --> Freeze[Pin snapshot]
  Freeze --> Authorize[Explicit run approval]
  Authorize --> Once[One local output set]
  Once --> Grade[Human grading]
  Grade --> Score[Fingerprint check and scores]
  Score --> Decision[Release gate]
```

The independent assessment process is shown for context only. The human workflow, inputs and answer keys are excluded. Only synthetic development checks and historical aggregate reports ship here.

## 9. Deployment

```mermaid
flowchart LR
  Browser -->|loopback| Employee[Employee container]
  Migrate[Owner migration job] --> PG[(PostgreSQL)]
  Employee -->|restricted login| PG
  Employee --> Redis
  Employee --> Qdrant
  Employee -->|host gateway| Ollama[Windows Ollama]
  Employee -. traces .-> Collector
  Prometheus -. scrapes .-> Employee
  Grafana -. queries .-> Prometheus
```

Standard profile: one worker, internal data services, loopback application. Monitoring is optional. Lightweight mode replaces PostgreSQL with SQLite and omits the replicas. No public ingress or automatic cloud fallback.
