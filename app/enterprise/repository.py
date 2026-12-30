"""Bound queries only. No caller-supplied employee, organization or SQL."""

from fastapi import HTTPException
from sqlalchemy import func, select

from . import schema as s


def policies(actor):
    d, v = s.documents.c, s.versions.c
    allowed = (
        select(s.grants.c.document_id)
        .join(s.user_roles, s.grants.c.role_id == s.user_roles.c.role_id)
        .where(s.user_roles.c.user_id == actor.uid)
    )
    latest = (
        select(func.max(v.revision))
        .where(v.document_id == d.id)
        .correlate(s.documents)
        .scalar_subquery()
    )
    return (
        select(d.code, d.title, v.id.label("version_id"), v.body, v.revision)
        .join(s.versions)
        .where(d.org_id == actor.org, d.id.in_(allowed), v.revision == latest)
    )


def policy(db, actor, code):
    result = db.execute(policies(actor).where(s.documents.c.code == code)).first()
    if not result:
        raise HTTPException(403, "Policy unavailable")
    return result


def balance(db, actor, year, lock=False):
    doc = policy(db, actor, "HR-01")
    p, b = s.policies.c, s.balances.c
    stmt = (
        select(b.id, b.policy_id, b.used, b.reserved, p.days)
        .join(s.policies)
        .where(
            b.employee_id == actor.employee,
            p.year == year,
            p.version_id == doc.version_id,
        )
    )
    row = db.execute(stmt.with_for_update() if lock else stmt).first()
    if not row:
        raise HTTPException(409, "No active leave policy for this year")
    return {
        "year": year,
        "policy_id": row.policy_id,
        "balance_id": row.id,
        "entitlement": row.days,
        "used": row.used,
        "remaining": row.days - row.used,
        "reserved": row.reserved,
        "available": row.days - row.used - row.reserved,
        "source": f"HR-01 v{doc.revision} §2",
        "policy": doc.body,
    }


def inbox(actor, kind):
    expense = kind == "expense"
    actor.require("approve_expense" if expense else "approve_leave")
    table = s.claims if expense else s.leave
    e = s.employees.c
    stmt = (
        select(table, e.name)
        .select_from(table.join(s.employees).join(s.departments))
        .where(
            s.departments.c.org_id == actor.org,
            e.id != actor.employee,
            table.c.status == "pending",
        )
    )
    if not expense:
        stmt = stmt.where(e.manager_id == actor.employee)
    return stmt


def listing(actor, kind):
    if kind == "queue":
        from .operations import queue

        return queue(actor)
    if kind == "history":
        from .activity import history

        return history(actor)
    if kind == "policies":
        return policies(actor).order_by(s.documents.c.code)
    if kind == "audit":
        actor.require("audit")
        return (
            select(
                s.audit.c.id,
                s.audit.c.created_at,
                s.audit.c.event,
                s.audit.c.resource_id,
            )
            .join(s.users)
            .join(s.employees)
            .join(s.departments)
            .where(s.departments.c.org_id == actor.org)
            .order_by(s.audit.c.id.desc())
        )
    if kind in ("leave-inbox", "expense-inbox"):
        return inbox(actor, kind.split("-")[0]).order_by(
            (s.leave if kind == "leave-inbox" else s.claims).c.id.desc()
        )
    table = {"leave": s.leave, "expenses": s.claims, "tickets": s.tickets}.get(kind)
    if table is None:
        raise HTTPException(404, "Unknown collection")
    return (
        select(table)
        .where(table.c.employee_id == actor.employee)
        .order_by(table.c.id.desc())
    )


def analytics(db, actor):
    actor.require("department")
    people = select(s.employees.c.id).where(
        s.employees.c.department_id == actor.department
    )
    count = db.scalar(select(func.count()).select_from(people.subquery()))
    if count < 5:
        raise HTTPException(403, "Group too small")

    def series(table):
        return [
            {"status": status, "count": n}
            for status, n in db.execute(
                select(table.c.status, func.count())
                .where(table.c.employee_id.in_(people))
                .group_by(table.c.status)
                .order_by(table.c.status)
            )
        ]

    return {
        "employees": count,
        "leave": series(s.leave),
        "expenses": series(s.claims),
        "tickets": series(s.tickets),
    }
