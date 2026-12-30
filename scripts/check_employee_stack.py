"""Run only inside the employee container of a disposable synthetic installation."""

import os
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import func, select, text
from starlette.requests import Request

from app.enterprise import schema as s
from app.enterprise.cache import configured
from app.enterprise.db import connect
from app.enterprise.identity import authenticate


def require(value, label):
    if not value:
        raise RuntimeError(label)


def main():
    if os.getenv("NEXORA_DISPOSABLE") != "true":
        raise SystemExit("Requires a disposable stack")
    secret = os.environ["NEXORA_DEMO_PASSWORD"]
    engine = connect()
    with engine.connect() as db:
        require(
            db.scalar(
                text("""
          SELECT current_user='nexora_runtime' AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole
          AND NOT has_schema_privilege('public','CREATE')
          AND NOT has_table_privilege('audit_events','DELETE')
          AND NOT has_table_privilege('audit_events','UPDATE')
          AND NOT has_column_privilege('users','password_hash','UPDATE')
          AND NOT has_table_privilege('role_permissions','INSERT')
          FROM pg_roles WHERE rolname=current_user
        """)
            ),
            "Excessive runtime grants",
        )
    options = {
        "base_url": "http://127.0.0.1:8017/api/",
        "headers": {"X-Nexora": "1"},
        "trust_env": False,
        "timeout": 15,
    }
    with httpx.Client(**options) as user, httpx.Client(**options) as peer:
        for client, login in [(user, "employee"), (peer, "peer")]:
            client.post(
                "login", json={"login": login, "password": secret}
            ).raise_for_status()
        # Both accounts may already have legitimate hits on the canonical alias.
        # Also prove a cold peer miss using an identical, fresh exact query.
        alias = "Show health benefits"
        for client in (user, peer):
            client.post("chat", json={"query": alias}).raise_for_status()
        q = f"Show health benefits details {uuid4().hex}"
        first = user.post("chat", json={"query": q}).raise_for_status().json()
        require(
            not first["cached"] and first["verification"] == "record_checked",
            "Expected fresh policy",
        )
        # Read from a fresh process, not the server's in-memory LRU.
        cache = configured()
        with engine.connect() as db:

            def actor(client):
                cookie = ("nx_access=" + client.cookies["nx_access"]).encode()
                return authenticate(
                    db, Request({"type": "http", "headers": [(b"cookie", cookie)]})
                )

            def unexpected():
                raise RuntimeError("Redis did not serve the authorized policy")

            with patch.object(cache, "lookup", wraps=cache.lookup) as lookup:
                for client in (user, peer):
                    require(
                        cache.run(db, actor(client), alias, unexpected)["cached"],
                        "Missing warm alias",
                    )
                require(
                    len(lookup.call_args_list) == 2
                    and lookup.call_args_list[0] != lookup.call_args_list[1],
                    "Shared policy key",
                )
            fresh = configured()
            require(
                fresh.run(db, actor(user), q, unexpected)["cached"]
                and fresh.stats["redis_hits"] == 1,
                "Missing Redis hit",
            )
            require(
                not fresh.run(
                    db, actor(peer), q, lambda: {"verification": "abstained"}
                )["cached"],
                "Cross-user cache hit",
            )
        p = (
            user.post("chat", json={"query": "VPN not connecting"})
            .raise_for_status()
            .json()["proposal"]
        )
        body = {"token": p["token"], "confirm": True}
        require(
            peer.post("confirm", json=body).status_code == 404,
            "Peer confirmed another user's proposal",
        )
        count = select(func.count()).select_from(s.tickets)
        with engine.connect() as db:
            before = db.scalar(count)

        def confirm(_):
            return user.post("confirm", json=body).raise_for_status().json()["id"]

        with ThreadPoolExecutor(3) as pool:
            ids = list(pool.map(confirm, range(6)))
        with engine.connect() as db:
            require(
                len(set(ids)) == 1 and db.scalar(count) == before + 1,
                "Duplicate ticket",
            )
            require(
                db.scalar(
                    select(func.count())
                    .select_from(s.audit)
                    .where(
                        s.audit.c.event == "ticket.submitted",
                        s.audit.c.resource_id == ids[0],
                    )
                )
                == 1,
                "Unexpected audit count",
            )
        require(
            all(
                row["id"] != ids[0]
                for row in peer.get("records/tickets").raise_for_status().json()
            ),
            "Peer read ticket",
        )
        for client in [user, peer]:
            client.post("logout", json={}).raise_for_status()
    engine.dispose()
    print(
        "Runtime grants, Redis isolation, peer denial, 6 confirmations -> 1 ticket + 1 audit event: passed"
    )


if __name__ == "__main__":
    main()
