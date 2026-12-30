"""Local opaque sessions. Only token digests are persisted."""

import hashlib
import os
import secrets
import time
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, insert, select

from . import schema as s

hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    login: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    password: SecretStr = Field(min_length=1, max_length=256)


@dataclass(frozen=True)
class Actor:
    uid: int
    employee: int
    name: str
    department: int
    org: int
    permissions: frozenset[str]

    def require(self, permission):
        if permission not in self.permissions:
            raise HTTPException(403, "Not permitted")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def record(db, uid, event, resource=None):
    db.execute(insert(s.audit).values(user_id=uid, event=event, resource_id=resource))


def issue(db, response: Response, uid, until):
    now = int(time.time())
    db.execute(
        delete(s.sessions).where(s.sessions.c.user_id == uid, s.sessions.c.until <= now)
    )
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    db.execute(
        insert(s.sessions).values(
            user_id=uid,
            access_digest=digest(access),
            refresh_digest=digest(refresh),
            expires=min(now + 900, until),
            until=until,
        )
    )
    for key, token in [("access", access), ("refresh", refresh)]:
        response.set_cookie(
            "nx_" + key,
            token,
            max_age=until - now,
            httponly=True,
            secure=os.getenv("NEXORA_COOKIE_SECURE", "true") != "false",
            samesite="strict",
            path="/api",
        )
    record(db, uid, "session.issued")


def login(db, data, response, request):
    u = db.execute(
        select(s.users).where(
            s.users.c.login == data.login, s.users.c.enabled.is_(True)
        )
    ).first()
    try:
        hasher.verify(u.password_hash if u else dummy, data.password.get_secret_value())
    except VerificationError:
        raise HTTPException(401, "Invalid credentials") from None
    if not u:
        raise HTTPException(401, "Invalid credentials")
    revoke_presented(db, request)
    issue(db, response, u.id, int(time.time()) + 28800)


def revoke_presented(db, request):
    t = s.sessions.c
    presented = (t.access_digest == digest(request.cookies.get("nx_access", ""))) | (
        t.refresh_digest == digest(request.cookies.get("nx_refresh", ""))
    )
    for uid in db.scalars(
        delete(s.sessions).where(presented).returning(t.user_id)
    ).all():
        record(db, uid, "session.revoked")


def clear_cookies(response):
    for key in ["nx_access", "nx_refresh"]:
        response.delete_cookie(
            key,
            path="/api",
            httponly=True,
            samesite="strict",
            secure=os.getenv("NEXORA_COOKIE_SECURE", "true") != "false",
        )


def revoke_all(db, actor, response):
    # Same lock order as role management and refresh; avoid resurrecting a session.
    db.scalar(select(s.users.c.id).where(s.users.c.id == actor.uid).with_for_update())
    db.execute(delete(s.sessions).where(s.sessions.c.user_id == actor.uid))
    record(db, actor.uid, "session.revoked_all")
    clear_cookies(response)


def rotate(db, request: Request, response: Response, logout=False):
    if logout:
        revoke_presented(db, request)
        clear_cookies(response)
        return
    t = s.sessions.c
    match = t.refresh_digest == digest(request.cookies.get("nx_refresh", ""))
    uid = db.scalar(
        select(s.users.c.id)
        .select_from(s.sessions.join(s.users))
        .where(match, s.users.c.enabled.is_(True))
        .with_for_update(of=s.users)
    )
    if uid is None:
        raise HTTPException(401, "Sign in again")
    until = db.scalar(
        delete(s.sessions).where(match, t.user_id == uid).returning(t.until)
    )
    if not until or until <= time.time():
        raise HTTPException(401, "Sign in again")
    issue(db, response, uid, until)


def authenticate(db, request, *, write=False):
    t = s.sessions.c
    access = digest(request.cookies.get("nx_access", ""))
    if write and db.dialect.name == "postgresql":
        # Serialize with refresh, role changes and revocation; re-read after waiting.
        db.scalar(
            select(s.users.c.id)
            .select_from(s.sessions.join(s.users))
            .where(t.access_digest == access)
            .with_for_update(of=s.users)
        )
    now = int(time.time())
    # Materialize the actor and all live grants in one statement snapshot.
    # Outer joins distinguish an authenticated user with no grants (403)
    # from an absent or expired session (401).
    rows = db.execute(
        select(
            s.users.c.id,
            s.employees.c.id,
            s.employees.c.name,
            s.departments.c.id,
            s.departments.c.org_id,
            s.permissions.c.name,
        )
        .select_from(
            s.sessions.join(s.users)
            .join(s.employees)
            .join(s.departments)
            .outerjoin(s.user_roles, s.user_roles.c.user_id == s.users.c.id)
            .outerjoin(
                s.role_permissions,
                s.role_permissions.c.role_id == s.user_roles.c.role_id,
            )
            .outerjoin(
                s.permissions, s.permissions.c.id == s.role_permissions.c.permission_id
            )
        )
        .where(
            t.access_digest == access,
            t.expires > now,
            t.until > now,
            s.users.c.enabled.is_(True),
        )
    ).all()
    if not rows:
        raise HTTPException(401, "Sign in again")
    actor = Actor(*rows[0][:5], frozenset(r[5] for r in rows if r[5] is not None))
    actor.require("self")
    return actor
