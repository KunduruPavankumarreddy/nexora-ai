"""Short, bounded LangGraph. No model sees employee records or selects permissions."""

import re
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.observability.tracing import span

from . import repository as repo
from . import schema as s
from . import workflows as w


class Query(BaseModel, extra="forbid"):
    query: str = Field(min_length=2, max_length=400, pattern=r"\S")


class State(TypedDict, total=False):
    query: str
    route: str
    evidence: dict
    verified: bool
    result: dict


def route(text):
    q = text.lower()
    if re.search(
        r"\b(their|his|her|other employee|employee \d+|team member|someone|colleague)\b|['’]s (paid )?leave",
        q,
    ):
        return "unknown"
    if re.search(
        r"\b(?:predict|forecast|tomorrow.s|salary|salaries|bonus|ceo|coworker|colleague|private|bank|next year|last year|sick leave|maternity leave)\b",
        q,
    ):
        return "unknown"
    if re.search(r"\b(?:parental leave|initial review|review time)\b", q):
        return "knowledge"
    if re.search(r"analytics|department|team (summary|stats)", q):
        return "analytics"
    if re.search(r"\b(apply|book|request|take)\b", q) and "leave" in q:
        return "application"
    if re.search(r"\b(?:leave|tickets?)\b", q) and re.search(
        r"\b(?:status|history|my tickets|my leave requests)\b", q
    ):
        return "leave_history" if "leave" in q else "ticket_history"
    if re.search(r"\bleave\b|\bpto\b", q) and re.search(
        r"balance|remaining|left|available|how many", q
    ):
        return "hr"
    if re.search(r"\b(?:how much|eligible|claimable)\b", q) and "invoice" in q:
        return "unknown"
    if re.search(r"expense|claim|reimburse|invoice|travel", q):
        return "finance"
    if re.search(
        r"\b(it support|ticket|vpn|network|wifi|laptop|password|login|device)\b", q
    ):
        return "support"
    return "knowledge"


def supervisor(state):
    with span("agent", "supervisor"):
        return {"route": route(state["query"])}


def domain(state, config: RunnableConfig):
    db, actor = config["configurable"]["context"]
    agent, q = state["route"], state["query"]
    evidence = {}
    with span("agent", agent):
        if agent == "hr":
            evidence = repo.balance(db, actor, w.today().year)
        elif agent == "application":
            evidence = w.resolve_leave(db, actor, q)
        elif agent in ("leave_history", "ticket_history"):
            kind = "leave" if agent == "leave_history" else "tickets"
            t = s.leave.c if kind == "leave" else s.tickets.c
            rows = db.execute(
                repo.listing(actor, kind).with_only_columns(t.id, t.status).limit(5)
            )
            evidence = {"records": [dict(r._mapping) for r in rows], "kind": kind}
        elif agent == "analytics":
            evidence = repo.analytics(db, actor)
        elif agent == "finance":
            if re.search("status|history|my claims", q, re.IGNORECASE):
                evidence = {
                    "claims": [
                        dict(r)
                        for r in db.execute(
                            repo.listing(actor, "expenses").limit(5)
                        ).mappings()
                    ]
                }
            else:
                evidence = dict(repo.policy(db, actor, "FIN-01")._mapping)
        elif agent == "support":
            evidence = w.ticket_details(db, actor, q)
        elif agent == "knowledge":
            for row in db.execute(repo.policies(actor)):
                if row.title.lower() in q.lower() or row.code.lower() in q.lower():
                    if evidence:
                        evidence = {}
                        break
                    evidence = dict(row._mapping)
    return {"evidence": evidence}


def reviewer(state, config: RunnableConfig):
    db, actor = config["configurable"]["context"]
    agent, e = state["route"], state["evidence"]
    with span("agent", "reviewer"):
        ok = bool(e)
        if agent == "hr" and ok:
            ok = (
                e["available"] >= 0
                and e["entitlement"] == e["remaining"] + e["used"]
                and str(e["entitlement"]) + " paid working days" in e["policy"]
            )
        if "body" in e:
            ok = repo.policy(db, actor, e["code"]).body == e["body"]
        if agent == "support":
            ok = e["guidance"] == repo.policy(db, actor, e["source"].split()[0]).body
        return {"verified": ok}


def respond(state, config: RunnableConfig):
    db, actor = config["configurable"]["context"]
    agent, e = state["route"], state["evidence"]
    with span("agent", "response"):
        result = {
            "route": agent,
            "sources": [],
            "verification": "record_checked",
            "steps": ["supervisor", agent, "reviewer", "response"],
        }
        if not state["verified"]:
            result.update(
                verification="abstained",
                answer="Choose exact working dates in Leave."
                if agent == "application"
                else "I could not verify that from authorized records. Please contact the relevant team.",
            )
        elif agent == "hr":
            result.update(
                answer=f"You have {e['remaining']} paid leave days remaining for {e['year']}. {e['reserved']} reserved; {e['available']} available to request.",
                sources=[e["source"], f"Personal leave ledger · {e['year']}"],
            )
        elif agent in ("support", "application"):
            result.update(
                answer=e.get(
                    "guidance", "Review the proposed dates before submitting."
                ),
                sources=[e["source"]],
                proposal=w.proposal(
                    db, actor, "ticket" if agent == "support" else "leave", e
                ),
            )
        elif agent == "analytics":
            result.update(
                answer=f"Your department has {e['employees']} employees.",
                data=e,
                sources=["Department ledger"],
            )
        elif "records" in e:
            summary = ", ".join(f"#{r['id']}: {r['status']}" for r in e["records"])
            result.update(
                answer=f"Recent {e['kind']}: {summary or 'No records'}.",
                data=e,
                sources=[f"Personal {e['kind']} ledger"],
            )
        elif "claims" in e:
            result.update(
                answer="Latest expense claims (amounts in paise).",
                data=e,
                sources=["Personal expense ledger"],
            )
        else:
            result.update(answer=e["body"], sources=[f"{e['code']} v{e['revision']}"])
        return {"result": result}


def build():
    graph = StateGraph(State)
    graph.add_node("supervisor", supervisor)
    graph.add_edge(START, "supervisor")
    routes = [
        "hr",
        "application",
        "leave_history",
        "ticket_history",
        "finance",
        "support",
        "analytics",
        "knowledge",
        "unknown",
    ]
    for name in routes:
        graph.add_node(name, domain)
        graph.add_edge(name, "reviewer")
    graph.add_conditional_edges("supervisor", lambda state: state["route"], routes)
    graph.add_node("reviewer", reviewer)
    graph.add_node("response", respond)
    graph.add_edge("reviewer", "response")
    graph.add_edge("response", END)
    return graph.compile()


workflow = build()


def run(query, db, actor):
    """Plan at most two independent reads; never share a connection across threads."""
    config = {"configurable": {"context": (db, actor)}, "recursion_limit": 7}
    parts = re.split(r"\s*(?:;|\band(?: also)?\b)\s*", query, flags=re.IGNORECASE)
    if len(parts) == 1:
        return workflow.invoke({"query": query}, config)["result"]
    decline = {
        "route": "unknown",
        "verification": "abstained",
        "sources": [],
        "answer": "Please ask separately about each task.",
        "steps": ["supervisor", "response"],
    }
    routes = [route(part) for part in parts]
    if (
        len(parts) != 2
        or "unknown" in routes
        or route(query) == "unknown"
        or re.search(
            r"\b(?:apply|book|request|take|cancel|approve|reject|submit|open|create|escalate|delete|update)\b",
            query,
            re.IGNORECASE,
        )
    ):
        return decline
    if routes == ["support", "support"]:
        return workflow.invoke({"query": query}, config)["result"]
    if "support" in routes:
        return decline
    results = [workflow.invoke({"query": part}, config)["result"] for part in parts]
    if not all(
        r["verification"] == "record_checked" and "proposal" not in r for r in results
    ):
        return decline
    return {
        "route": "combined",
        "answer": "\n".join(r["answer"] for r in results),
        "verification": "record_checked",
        "sources": list(
            dict.fromkeys(source for r in results for source in r["sources"])
        ),
        "steps": [step for r in results for step in r["steps"]],
        "data": {"tasks": results},
    }
