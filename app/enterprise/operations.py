"""Human support and role administration. All changes are explicit and auditable."""

from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, insert, select, update

from . import schema as s
from .identity import record


class Confirmed(BaseModel, extra="forbid"):
    confirm: Literal[True]

    @field_validator("confirm", mode="before")
    @classmethod
    def explicit(cls, value):
        if value is not True:
            raise ValueError("Explicit confirmation required")
        return value


class Transition(Confirmed):
    status: Literal["escalated", "in_progress", "resolved"]


def queue(actor):
    actor.require("support")
    return (
        select(
            s.tickets.c.id,
            s.tickets.c.category,
            s.tickets.c.priority,
            s.tickets.c.summary,
            s.tickets.c.status,
        )
        .select_from(s.tickets.join(s.employees).join(s.departments))
        .where(s.departments.c.org_id == actor.org, s.tickets.c.status != "resolved")
        .order_by(s.tickets.c.id.desc())
    )


def ticket(db, actor, key, status):
    t = s.tickets.c
    statement = (
        select(t.id, t.status).where(t.employee_id == actor.employee)
        if status == "escalated"
        else queue(actor)
    )
    row = db.execute(statement.where(t.id == key).with_for_update(of=s.tickets)).first()
    if not row:
        raise HTTPException(404, "Ticket not found")
    if row.status != status:
        allowed = {
            "open": {"escalated", "in_progress", "resolved"},
            "escalated": {"in_progress", "resolved"},
            "in_progress": {"resolved"},
        }
        if status not in allowed.get(row.status, set()):
            raise HTTPException(409, "Invalid ticket transition")
        db.execute(update(s.tickets).where(t.id == key).values(status=status))
        db.execute(
            insert(s.history).values(ticket_id=key, user_id=actor.uid, status=status)
        )
        record(db, actor.uid, "ticket." + status, key)
    return {"id": key, "status": status}


class Assignment(Confirmed):
    role: Literal["Manager", "Finance", "IT Support", "HR", "Auditor"]
    granted: bool = Field(strict=True)


def accounts(actor):
    actor.require("admin")
    return (
        select(s.users.c.id, s.users.c.login, s.employees.c.name)
        .select_from(s.users.join(s.employees).join(s.departments))
        .where(
            s.departments.c.org_id == actor.org,
            s.users.c.enabled.is_(True),
            s.users.c.id != actor.uid,
        )
        .order_by(s.users.c.id)
    )


def directory(db, actor):
    rows = db.execute(accounts(actor).limit(100)).all()
    result = {
        r.id: {"id": r.id, "login": r.login, "name": r.name, "roles": []} for r in rows
    }
    for uid, name in db.execute(
        select(s.user_roles.c.user_id, s.roles.c.name)
        .join(s.roles)
        .where(s.user_roles.c.user_id.in_(result.keys()))
    ):
        result[uid]["roles"].append(name)
    return list(result.values())


def assign(db, actor, key, data):
    if not db.execute(
        accounts(actor).where(s.users.c.id == key).with_for_update(of=s.users)
    ).first():
        raise HTTPException(404, "Account unavailable")
    role = db.scalar(select(s.roles.c.id).where(s.roles.c.name == data.role))
    if not role:
        raise HTTPException(409, "Role unavailable")
    t = s.user_roles.c
    where = (t.user_id == key) & (t.role_id == role)
    exists = db.scalar(select(t.id).where(where))
    if bool(exists) != data.granted:
        if data.granted:
            db.execute(insert(s.user_roles).values(user_id=key, role_id=role))
        else:
            db.execute(delete(s.user_roles).where(where))
        db.execute(delete(s.sessions).where(s.sessions.c.user_id == key))
        record(
            db, actor.uid, ("grant." if data.granted else "revoke.") + data.role, key
        )
    return {"id": key, "status": "granted" if data.granted else "revoked"}
