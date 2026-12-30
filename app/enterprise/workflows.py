"""Deterministic proposal and execution layer. All mutations use the caller's transaction."""

import re
import secrets
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import insert, select, update

from app.rag.extract import screen

from . import schema as s
from .identity import record
from .repository import balance, inbox, policy


class LeaveInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date
    end: date


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "rejected"]


def today():
    return datetime.now(UTC).date()


def proposal(db, actor, kind, payload):
    token = secrets.token_urlsafe()
    key = db.execute(
        insert(s.actions).values(
            user_id=actor.uid,
            token=token,
            kind=kind,
            payload=payload,
            expires=int(time.time()) + 600,
        )
    ).inserted_primary_key[0]
    record(db, actor.uid, kind + ".proposed", key)
    return {"token": token, "kind": kind, "details": payload}


def resolve_leave(db, actor, query):
    """Recognize a complete request, not fragments of an ambiguous instruction."""
    q = " ".join(query.casefold().split()).rstrip(".?!")
    prefix = r"(?:please )?(?:apply for|request|take|book) "
    iso = r"(\d{4}-\d{2}-\d{2})"
    exact = re.fullmatch(
        prefix
        + r"(?:paid )?leave (?:from |on )?"
        + iso
        + r"(?:(?: to | through )"
        + iso
        + ")?",
        q,
    )
    if exact:
        try:
            start, end = (date.fromisoformat(x or exact[1]) for x in exact.groups())
        except ValueError:
            return {}
        return leave_details(db, actor, start, end)
    match = re.fullmatch(
        prefix
        + r"(one|two|three|four|five|[1-5]) (?:working )?days? (?:of )?(?:paid )?leave next week",
        q,
    )
    if not match:
        return {}
    counts = dict(
        zip(["one", "two", "three", "four", "five"], range(1, 6), strict=True)
    )
    count = int(counts.get(match[1], match[1]))
    now = today()
    monday = now + timedelta(days=7 - now.weekday())
    holidays = set(
        db.scalars(
            select(s.holidays.c.day).where(
                s.holidays.c.org_id == actor.org,
                s.holidays.c.day.between(monday, monday + timedelta(days=4)),
            )
        )
    )
    days = [
        monday + timedelta(days=i)
        for i in range(5)
        if monday + timedelta(days=i) not in holidays
    ]
    if len(days) < count or days[0].year != days[count - 1].year:
        return {}
    return leave_details(db, actor, days[0], days[count - 1])


def leave_details(db, actor, start, end, lock=False):
    if not today() <= start <= end or start.year != end.year or (end - start).days > 60:
        raise HTTPException(
            422, "Select up to 61 calendar days in one year, starting today or later"
        )
    if not db.scalar(
        select(s.employees.c.manager_id).where(s.employees.c.id == actor.employee)
    ):
        raise HTTPException(409, "No assigned manager")
    b = balance(db, actor, start.year, lock)
    holidays = set(
        db.scalars(
            select(s.holidays.c.day).where(
                s.holidays.c.org_id == actor.org, s.holidays.c.day.between(start, end)
            )
        )
    )
    days = sum(
        d.weekday() < 5 and d not in holidays
        for d in (start + timedelta(days=i) for i in range((end - start).days + 1))
    )
    if not 0 < days <= b["available"]:
        raise HTTPException(409, "No working days or insufficient available balance")
    t = s.leave.c
    if db.scalar(
        select(t.id).where(
            t.employee_id == actor.employee,
            t.start_day <= end,
            t.end_day >= start,
            t.status.in_(["pending", "approved"]),
        )
    ):
        raise HTTPException(409, "Overlapping leave request")
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "days": days,
        "policy_id": b["policy_id"],
        "source": b["source"],
    }


def ticket_details(db, actor, query):
    screen(query)
    if re.search(r"@|\d{8,}", query):
        raise HTTPException(422, "Remove personal details")
    code, category = (
        ("IT-01", "Network")
        if re.search("vpn|network|wifi", query, re.IGNORECASE)
        else ("IT-02", "Access")
        if re.search("password|login|account", query, re.IGNORECASE)
        else ("IT-03", "Device")
    )
    doc = policy(db, actor, code)
    return {
        "category": category,
        "summary": query,
        "priority": "high"
        if re.search("outage|urgent|blocked", query, re.IGNORECASE)
        else "normal",
        "source": f"{code} v{doc.revision}",
        "guidance": doc.body,
    }


def travel(db, actor, reference, amount):
    doc = policy(db, actor, "FIN-01")
    # Do not silently apply an old cap to a new policy.
    if doc.revision != 1 or "INR 2500 per invoice" not in doc.body:
        raise HTTPException(409, "Finance policy needs review")
    if not 0 < amount <= 100000000:
        raise HTTPException(422, "Invalid invoice total")
    return {
        "reference": reference,
        "amount": amount,
        "eligible": min(amount, 250000),
        "excess": max(amount - 250000, 0),
        "currency": "INR paise",
        "source": "FIN-01 v1 §3",
        "category": "Domestic travel",
    }


def invoice(db, actor, text):
    screen(text)
    refs = re.findall(
        r"(?im)^\s*invoice(?:\s*(?:no\.?|number|id))?[ :#]+([a-z0-9-]{2,40})\s*$", text
    )
    totals = re.findall(
        r"(?im)^\s*(?:grand )?total[ :]+(?:INR\s*|₹\s*)(\d{1,7}(?:\.\d{1,2})?)\s*$",
        text,
    )
    if (
        len(refs) != 1
        or len(totals) != 1
        or len(re.findall(r"(?im)^\s*(?:grand )?total\b", text)) != 1
        or len(re.findall(r"(?im)^\s*category\s*:", text)) != 1
        or not re.search(r"(?im)^category:\s*domestic travel\s*$", text)
    ):
        raise HTTPException(
            422,
            "Need one invoice reference, Category: Domestic travel and one Total: INR amount",
        )
    details = travel(db, actor, refs[0].upper(), int(Decimal(totals[0]) * 100))
    return proposal(db, actor, "expense", details)


def confirm(db, actor, token):
    a = s.actions.c
    row = db.execute(
        select(s.actions)
        .where(a.user_id == actor.uid, a.token == token)
        .with_for_update()
    ).first()
    if not row:
        raise HTTPException(404, "Proposal not found")
    if row.result:
        return row.result
    if row.expires <= time.time():
        raise HTTPException(409, "Proposal expired")
    p = row.payload

    def add(table, **values):
        return db.execute(insert(table).values(**values)).inserted_primary_key[0]

    if row.kind == "leave":
        start, end = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
        if p != leave_details(db, actor, start, end, True):
            raise HTTPException(409, "Leave details changed")
        b = s.balances.c
        db.execute(
            update(s.balances)
            .where(b.employee_id == actor.employee, b.policy_id == p["policy_id"])
            .values(reserved=b.reserved + p["days"])
        )
        key = add(
            s.leave,
            employee_id=actor.employee,
            policy_id=p["policy_id"],
            start_day=start,
            end_day=end,
            days=p["days"],
            status="pending",
        )
    elif row.kind == "ticket":
        if p != ticket_details(db, actor, p["summary"]):
            raise HTTPException(409, "Guidance changed")
        key = add(
            s.tickets,
            employee_id=actor.employee,
            category=p["category"],
            summary=p["summary"],
            priority=p["priority"],
            status="open",
        )
        add(s.history, ticket_id=key, user_id=actor.uid, status="open")
    elif row.kind == "expense":
        if p != travel(db, actor, p["reference"], p["amount"]):
            raise HTTPException(409, "Policy changed")
        inv = add(
            s.invoices,
            employee_id=actor.employee,
            reference=p["reference"],
            amount=p["amount"],
        )
        key = add(
            s.claims,
            employee_id=actor.employee,
            invoice_id=inv,
            amount=p["eligible"],
            status="pending",
        )
        add(s.items, claim_id=key, category="travel", amount=p["eligible"])
    else:
        raise HTTPException(409, "Unknown proposal")
    result = {
        "kind": row.kind,
        "id": key,
        "status": "open" if row.kind == "ticket" else "pending",
    }
    db.execute(update(s.actions).where(a.id == row.id).values(result=result))
    record(db, actor.uid, row.kind + ".submitted", key)
    return result


def decide(db, actor, kind, key, status):
    table = s.leave if kind == "leave" else s.claims
    if status == "cancelled":
        stmt = select(s.leave).where(
            s.leave.c.employee_id == actor.employee, s.leave.c.status == "pending"
        )
    else:
        stmt = inbox(actor, kind)
    row = db.execute(stmt.where(table.c.id == key).with_for_update(of=table)).first()
    if not row:
        raise HTTPException(404, "Pending request not found")
    if kind == "leave":
        b = s.balances.c
        changed = db.execute(
            update(s.balances)
            .where(
                b.employee_id == row.employee_id,
                b.policy_id == row.policy_id,
                b.reserved >= row.days,
            )
            .values(
                reserved=b.reserved - row.days,
                used=b.used + (row.days if status == "approved" else 0),
            )
        )
        if changed.rowcount != 1:
            raise HTTPException(409, "Balance needs review")
        if status != "cancelled":
            db.execute(
                insert(s.approvals).values(
                    request_id=key, user_id=actor.uid, status=status
                )
            )
    elif status == "approved":
        db.execute(insert(s.reimbursements).values(claim_id=key, amount=row.amount))
    db.execute(update(table).where(table.c.id == key).values(status=status))
    record(db, actor.uid, kind + "." + status, key)
    return {"id": key, "status": status}
