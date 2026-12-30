# Release architecture

[System diagrams](portfolio/ARCHITECTURE.md) · [Decisions](adr/0001-local-release.md) · [Threat model](threat-model.md)

Nexora serves React and the employee API from one origin. SQL-backed sessions determine the actor. LangGraph routes typed intents to scoped functions; reviewers check fresh evidence before returning a response or a short-lived proposal. A separate transaction verifies authority and consumes the proposal. Independent paired reads execute sequentially on their transaction's connection.

Private search filters by organization and owner before decryption. A versioned snapshot supplies normalized MiniLM embeddings and lexical evidence. Qdrant is a disposable ranking replica, not an authority. Fused eligible candidates go to a bounded local selector. Exact quote validation and a sentence-level evidence check precede a final identity and version recheck. No private answer cache. Redis holds only encrypted eligible policy responses; fresh SQL visibility and body checks are mandatory on reuse.

The legacy pilot is not distributed here. No shared API key can substitute for employee authentication.

Hybrid retrieval can credit a complete normalized relation when the exact subject and numeric anchors, raw token overlap and vector floor are already met. It cannot override the final score cutoff or conflicting numeric evidence. The single-passage test only nominates candidates; the selector and full authorized-snapshot review remain mandatory. See [decision 0002](adr/0002-evidence.md).

[General AI](adr/0003-general.md) is a separate authenticated endpoint, not an automatic fallback. Session, identity, organization and effective permissions are read in one statement snapshot. PostgreSQL mutation paths still lock the user first. Exact arithmetic returns within the authenticated read. Generation releases the connection, then verifies access again after inference.

Hybrid recall update: only when the literal overlap floor misses, an exact named or numeric anchor and dense similarity ≥0.70 allow a second singular-to-plural lexical view. Require the same 0.50 lexical floor and a successful normalized predicate check. Never pluralize the identity anchor. No change to the pilot default, citation check, snapshot conflict review or frozen scoring.

Revision 5 removes only leading conversational frames before lexical matching. It does not relax literal entity anchors or skip the authorized-snapshot review. The reviewer distinguishes clock, date, recurring interval and delay; it rejects mismatched weekdays, AM/PM, place and fee currencies. [Controlled evaluation](../README.md#evidence-and-limitations) found no top-five recall benefit to justify a larger reranker on the development set.

See the [nine current diagrams](portfolio/ARCHITECTURE.md). The paired duration study recognizes only standalone named-event registration, setup, preparation or cleanup statements as separate from the measured event. It does not select between conflicting measurements of the event itself.
