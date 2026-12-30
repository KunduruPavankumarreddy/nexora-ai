"""SQLAlchemy Core schema. Monetary amounts are integer INR paise."""

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    func,
)
from sqlalchemy import CheckConstraint as Check
from sqlalchemy import UniqueConstraint as Unique

metadata = MetaData(
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
    }
)


def table(name, *fields):
    return Table(
        name,
        metadata,
        Column("id", Integer, primary_key=True),
        Column(
            "created_at",
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        ),
        *fields,
    )


SHORT_TEXT = String(120)


def field(name, kind=SHORT_TEXT, optional=False):
    return Column(name, kind, nullable=optional)


def ref(name, target, optional=False):
    return Column(
        name, Integer, ForeignKey(target + ".id"), nullable=optional, index=True
    )


def org():
    return ref("org_id", "organizations")


def owner():
    return ref("employee_id", "employees")


def user():
    return ref("user_id", "users")


def amount():
    return field("amount", Integer)


def status():
    return field("status", String(24))


organizations = table("organizations", field("name"), Unique("name"))
departments = table("departments", org(), field("name"), Unique("org_id", "name"))
employees = table(
    "employees",
    ref("department_id", "departments"),
    ref("manager_id", "employees", True),
    field("name"),
    Check("id <> manager_id"),
)
users = table(
    "users",
    owner(),
    field("login"),
    field("password_hash", Text),
    field("enabled", Boolean),
    Unique("employee_id"),
    Unique("login"),
)
roles = table("roles", field("name"), Unique("name"))
permissions = table("permissions", field("name"), Unique("name"))
role_permissions = table(
    "role_permissions",
    ref("role_id", "roles"),
    ref("permission_id", "permissions"),
    Unique("role_id", "permission_id"),
)
user_roles = table(
    "user_roles", user(), ref("role_id", "roles"), Unique("user_id", "role_id")
)
sessions = table(
    "sessions",
    user(),
    field("access_digest"),
    field("refresh_digest"),
    field("expires", Integer),
    field("until", Integer),
    Unique("access_digest"),
    Unique("refresh_digest"),
)
documents = table(
    "documents", org(), field("code"), field("title"), Unique("org_id", "code")
)
versions = table(
    "document_versions",
    ref("document_id", "documents"),
    field("revision", Integer),
    field("body", Text),
    Unique("document_id", "revision"),
)
grants = table(
    "document_permissions",
    ref("document_id", "documents"),
    ref("role_id", "roles"),
    Unique("document_id", "role_id"),
)
policies = table(
    "leave_policies",
    ref("version_id", "document_versions"),
    field("year", Integer),
    field("days", Integer),
    Check("days>0"),
    Unique("version_id", "year"),
)
holidays = table("holidays", org(), field("day", Date), Unique("org_id", "day"))
balances = table(
    "leave_balances",
    owner(),
    ref("policy_id", "leave_policies"),
    field("used", Integer),
    field("reserved", Integer),
    Check("used>=0 AND reserved>=0"),
    Unique("employee_id", "policy_id"),
)
leave = table(
    "leave_requests",
    owner(),
    ref("policy_id", "leave_policies"),
    field("start_day", Date),
    field("end_day", Date),
    field("days", Integer),
    status(),
    Check("days>0 AND start_day<=end_day"),
    Check("status IN ('pending','approved','rejected','cancelled')"),
)
Index(
    "ix_leave_period",
    leave.c.employee_id,
    leave.c.status,
    leave.c.start_day,
    leave.c.end_day,
)
approvals = table(
    "leave_approvals",
    ref("request_id", "leave_requests"),
    user(),
    status(),
    Unique("request_id"),
    Check("status IN ('approved','rejected')"),
)
invoices = table(
    "invoices",
    owner(),
    field("reference"),
    amount(),
    Check("amount>0"),
    Unique("employee_id", "reference"),
)
claims = table(
    "expense_claims",
    owner(),
    ref("invoice_id", "invoices", True),
    amount(),
    status(),
    Check("amount>0"),
    Unique("invoice_id"),
    Check("status IN ('pending','approved','rejected','paid')"),
)
items = table(
    "expense_items",
    ref("claim_id", "expense_claims"),
    field("category"),
    amount(),
    Check("amount>0"),
)
reimbursements = table(
    "reimbursements",
    ref("claim_id", "expense_claims"),
    amount(),
    Unique("claim_id"),
    Check("amount>0"),
)
tickets = table(
    "it_tickets",
    owner(),
    field("category"),
    field("priority"),
    field("summary", Text),
    status(),
)
history = table("ticket_history", ref("ticket_id", "it_tickets"), user(), status())
actions = table(
    "human_approvals",
    user(),
    field("token"),
    field("kind"),
    field("payload", JSON),
    field("expires", Integer),
    field("result", JSON, True),
    Unique("token"),
)
conversations = table("conversations", user())
messages = table(
    "messages",
    ref("conversation_id", "conversations"),
    field("author"),
    field("body", Text),
)
agents = table(
    "agent_executions",
    user(),
    field("trace_id"),
    field("name"),
    field("duration_ms", Integer),
    status(),
)
tools = table(
    "tool_executions",
    ref("execution_id", "agent_executions"),
    field("name"),
    field("duration_ms", Integer),
    status(),
)
feedback = table(
    "user_feedback",
    user(),
    ref("message_id", "messages"),
    field("helpful", Boolean),
    Unique("user_id", "message_id"),
)
audit = table(
    "audit_events", user(), field("event"), field("resource_id", Integer, True)
)
evaluations = table("evaluation_runs", field("suite"), field("metrics", JSON))

private_sources = table(
    "private_sources",
    org(),
    user(),
    field("name_digest"),
    field("version"),
    field("ciphertext", Text),
    Unique("org_id", "user_id", "name_digest"),
    Unique("version"),
)
