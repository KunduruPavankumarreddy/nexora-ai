"""One-shot role setup for the dedicated Compose database, not an HTTP handler."""

from pathlib import Path

import psycopg
from psycopg import sql

from .db import database_url

ROLE = "nexora_runtime"
GRANTS = (
    "GRANT USAGE ON SCHEMA public TO nexora_runtime",
    "GRANT SELECT ON ALL TABLES IN SCHEMA public TO nexora_runtime",
    "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO nexora_runtime",
    "GRANT INSERT, DELETE ON sessions, user_roles, private_sources TO nexora_runtime",
    (
        "GRANT INSERT ON audit_events, leave_requests, leave_approvals, invoices, expense_claims, "
        "expense_items, reimbursements, it_tickets, ticket_history, human_approvals, "
        "conversations, messages, user_feedback TO nexora_runtime"
    ),
    "GRANT UPDATE (reserved, used) ON leave_balances TO nexora_runtime",
    "GRANT UPDATE (status) ON leave_requests TO nexora_runtime",
    "GRANT UPDATE (status) ON expense_claims TO nexora_runtime",
    "GRANT UPDATE (status) ON it_tickets TO nexora_runtime",
    "GRANT UPDATE (result) ON human_approvals TO nexora_runtime",
    "GRANT UPDATE (helpful) ON user_feedback TO nexora_runtime",
    # PostgreSQL requires UPDATE on at least one column for SELECT FOR UPDATE.
    "GRANT UPDATE (created_at) ON users TO nexora_runtime",
    "GRANT UPDATE (created_at) ON messages TO nexora_runtime",
    "GRANT UPDATE (created_at) ON leave_policies TO nexora_runtime",
)


def provision():
    url = database_url()
    password = Path("/run/secrets/runtime").read_text().strip()
    if len(password) < 32 or url.host != "postgres" or url.database != "nexora":
        raise ValueError("Dedicated Compose database and runtime secret required")
    params = {"host": url.host, "dbname": url.database, "connect_timeout": 5}
    with psycopg.connect(**params, user=url.username, password=url.password) as db:
        db.execute("SET LOCAL log_statement = 'none'")
        db.execute("SET LOCAL log_min_error_statement = 'panic'")
        existing = db.execute(
            "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls "
            "OR EXISTS (SELECT 1 FROM pg_auth_members WHERE member=pg_roles.oid) FROM pg_roles WHERE rolname=%s",
            (ROLE,),
        ).fetchone()
        if existing:
            if existing[0]:
                raise RuntimeError("Unexpected privileged runtime role")
            # Never rotate an existing installation's credentials implicitly.
            with psycopg.connect(**params, user=ROLE, password=password):
                pass
        else:
            verifier = db.pgconn.encrypt_password(
                password.encode(), ROLE.encode(), b"scram-sha-256"
            )
            db.execute(
                sql.SQL(
                    "CREATE ROLE nexora_runtime LOGIN NOINHERIT PASSWORD {}"
                ).format(sql.Literal(verifier.decode()))
            )
        for statement in GRANTS:
            db.execute(statement)


if __name__ == "__main__":
    try:
        provision()
    except (OSError, ValueError, psycopg.Error, RuntimeError):
        raise SystemExit(
            "Runtime provisioning failed; check owner, grants and mounted secrets"
        ) from None
