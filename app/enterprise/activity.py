"""Privacy-preserving history: store route receipts, never prompts or answer text."""

from fastapi import HTTPException
from sqlalchemy import func, insert, select

from . import schema as s
from .identity import record


def receipt(db, actor, result):
    conversation = db.execute(
        insert(s.conversations).values(user_id=actor.uid)
    ).inserted_primary_key[0]
    return db.execute(
        insert(s.messages).values(
            conversation_id=conversation,
            author="copilot",
            body=result["route"] + " · " + result["verification"],
        )
    ).inserted_primary_key[0]


def history(actor):
    m = s.messages.c
    return (
        select(m.id, m.created_at, m.body.label("outcome"), s.feedback.c.helpful)
        .select_from(
            s.messages.join(s.conversations).outerjoin(
                s.feedback,
                (s.feedback.c.message_id == m.id) & (s.feedback.c.user_id == actor.uid),
            )
        )
        .where(s.conversations.c.user_id == actor.uid)
        .order_by(m.id.desc())
    )


def feedback(db, actor, key, helpful):
    message = db.execute(
        history(actor).where(s.messages.c.id == key).with_for_update(of=s.messages)
    ).first()
    if not message:
        raise HTTPException(404, "Response not found")
    if message.helpful is None:
        db.execute(
            insert(s.feedback).values(
                user_id=actor.uid, message_id=key, helpful=helpful
            )
        )
        record(db, actor.uid, "feedback.created", key)
    elif message.helpful != helpful:
        db.execute(
            s.feedback.update()
            .where(s.feedback.c.message_id == key, s.feedback.c.user_id == actor.uid)
            .values(helpful=helpful)
        )
        record(db, actor.uid, "feedback.updated", key)
    return {"helpful": helpful}


def ratings(db, actor):
    actor.require("admin")
    table = s.feedback.join(s.users).join(s.employees).join(s.departments)
    counts = dict(
        db.execute(
            select(s.feedback.c.helpful, func.count())
            .select_from(table)
            .where(s.departments.c.org_id == actor.org)
            .group_by(s.feedback.c.helpful)
        ).all()
    )
    return {"helpful": counts.get(True, 0), "unhelpful": counts.get(False, 0)}
