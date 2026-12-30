"""One atomic, repeatable demo import. Sign-in is disabled except for named demo accounts."""

import os
from datetime import UTC, date, datetime, timedelta
from getpass import getpass

from argon2 import PasswordHasher
from sqlalchemy import insert, select

from . import schema as s
from .db import connect

DEPARTMENTS = (
    "Engineering",
    "Finance",
    "HR",
    "IT",
    "Marketing",
    "Operations",
    "Sales",
    "Support",
)
PEOPLE = {105: "Ananya Rao", 9: "Arjun Shah", 106: "Meera Das"}

ROLES = {
    "Employee": ["self"],
    "Manager": ["approve_leave", "department"],
    "Finance": ["approve_expense"],
    "HR": ["hr_policy"],
    "IT Support": ["support"],
    "Administrator": ["admin"],
    "Auditor": ["audit"],
}
ACCOUNTS = {
    105: ("employee", None),
    106: ("peer", None),
    9: ("manager", None),
    107: ("finance", "Finance"),
    108: ("auditor", "Auditor"),
    109: ("support", "IT Support"),
    110: ("admin", "Administrator"),
    111: ("hr", "HR"),
}
POLICIES = {
    "HR-01": (
        "Paid leave",
        "Section 2: Full-time employees receive 24 paid working days per calendar year. Approved days reduce the balance; pending requests reserve days. Weekends and company holidays are excluded.",
    ),
    "FIN-01": (
        "Domestic travel",
        "Section 3: Domestic travel reimbursement is limited to INR 2500 per invoice. Claim only documented costs. Finance approval is required.",
    ),
    "IT-01": (
        "Network and VPN",
        "Check your network connection, restart the VPN client and sign in again. Contact support if the connection still fails.",
    ),
    "IT-02": (
        "Account access",
        "Use the approved password reset portal. Never share your password or one-time codes.",
    ),
    "IT-03": (
        "Device support",
        "Save your work, restart the device and report persistent problems to support.",
    ),
}
for prefix, topics in {
    "HR": [
        "Parental leave",
        "Health benefits",
        "Flexible work",
        "Onboarding",
        "Training",
        "Relocation",
        "Retirement",
        "Attendance",
        "Payroll correction",
        "Offboarding",
    ],
    "FIN": [
        "Meals",
        "Airfare",
        "Lodging",
        "Mileage",
        "Client entertainment",
        "Equipment purchase",
        "Currency conversion",
        "Travel advances",
        "Receipts",
        "Corporate cards",
    ],
    "IT": [
        "Device replacement",
        "Software access",
        "Email recovery",
        "Security incident",
        "Backup restoration",
        "Printer access",
        "Data retention",
        "Mobile access",
        "Shared drives",
        "Remote desktop",
    ],
}.items():
    for n, topic in enumerate(topics, 10):
        team = {"HR": "People Operations", "IT": "IT Support", "FIN": "Finance"}[prefix]
        POLICIES[f"{prefix}-{n}"] = (
            topic,
            f"{topic}: submit a request to {team} with your department and requested date. Allow {2 + n % 4} working days for initial review. Do not attach sensitive records.",
        )


def seed(db, password, year=None):
    name = "Nexora Technologies"
    if db.scalar(select(s.organizations.c.id).where(s.organizations.c.name == name)):
        return False
    if len(password) < 14:
        raise ValueError("Use at least 14 characters for this synthetic installation")
    year = year or datetime.now(UTC).year

    def one(table, **values):
        return db.execute(insert(table).values(**values)).inserted_primary_key[0]

    def many(table, rows):
        return db.scalars(
            insert(table).returning(table.c.id, sort_by_parameter_order=True), rows
        ).all()

    org = one(s.organizations, name=name)
    depts = many(s.departments, [{"org_id": org, "name": d} for d in DEPARTMENTS])
    roles = {}
    for role, perms in ROLES.items():
        roles[role] = one(s.roles, name=role)
        for perm in perms:
            one(
                s.role_permissions,
                role_id=roles[role],
                permission_id=one(s.permissions, name=perm),
            )
    for code, (title, body) in POLICIES.items():
        doc = one(s.documents, org_id=org, code=code, title=title)
        ver = one(s.versions, document_id=doc, revision=1, body=body)
        one(s.grants, document_id=doc, role_id=roles["Employee"])
        if code == "HR-01":
            policy = one(s.policies, version_id=ver, year=year, days=24)
    for month, day in [(1, 1), (1, 26), (8, 15), (10, 2), (12, 25)]:
        one(s.holidays, org_id=org, day=date(year, month, day))
    ids = [None]
    for start, end in [(1, 9), (9, 105), (105, 1001)]:
        ids.extend(
            many(
                s.employees,
                [
                    {
                        "name": PEOPLE.get(i, f"Employee {i:04}"),
                        "department_id": depts[(i - 1) % 8],
                        "manager_id": None
                        if i <= 8
                        else ids[1 + (i - 1) % 8 if i <= 104 else 9 + (i - 105) % 96],
                    }
                    for i in range(start, end)
                ],
            )
        )
    hasher = PasswordHasher()
    users = many(
        s.users,
        [
            {
                "employee_id": ids[i],
                "login": ACCOUNTS.get(i, (f"synthetic-{org}-{i}", None))[0],
                "password_hash": hasher.hash(password) if i in ACCOUNTS else "!",
                "enabled": i in ACCOUNTS,
            }
            for i in range(1, 1001)
        ],
    )
    many(
        s.user_roles,
        [
            {"user_id": u, "role_id": roles[r]}
            for i, u in enumerate(users, 1)
            for r in [
                "Employee",
                "Manager" if i <= 104 else ACCOUNTS.get(i, (None, None))[1],
            ]
            if r
        ],
    )
    # Five transactions per person; approved ledger totals match balances.
    requests = []
    balances = []
    costs = []
    support = []
    invoices = many(
        s.invoices,
        [
            {"employee_id": e, "reference": f"NX-{i:04}", "amount": 50000 + i * 1200}
            for i, e in enumerate(ids[1:51])
        ],
    )
    for i, e in enumerate(ids[1:], 1):
        used = 0
        for n in range(5):
            days = 2 if i == 105 else 1 + (i + n) % 4
            start = date(year, 2 + n * 2, 3 + i % 8)
            while start.weekday() > 4:
                start += timedelta(days=1)
            end = start
            for _ in range(days - 1):
                end += timedelta(days=3 if end.weekday() == 4 else 1)
            status = "rejected" if i != 105 and (i + n) % 6 == 0 else "approved"
            if status == "approved":
                used += days
            requests.append(
                {
                    "employee_id": e,
                    "policy_id": policy,
                    "start_day": start,
                    "end_day": end,
                    "days": days,
                    "status": status,
                }
            )
            linked = i <= 50 and n == 0
            costs.append(
                {
                    "employee_id": e,
                    "invoice_id": invoices[i - 1] if linked else None,
                    "amount": 50000 + (i - 1) * 1200
                    if linked
                    else 1000 + ((i * 157 + n * 317) % 220000),
                    "status": "approved" if (i + n) % 7 else "rejected",
                }
            )
        balances.append(
            {"employee_id": e, "policy_id": policy, "used": used, "reserved": 0}
        )
        for topic in ["VPN", "Device"]:
            support.append(
                {
                    "employee_id": e,
                    "category": topic,
                    "priority": "normal",
                    "summary": f"{topic} troubleshooting",
                    "status": "open" if i % 9 == 0 else "resolved",
                }
            )
    many(s.balances, balances)
    many(s.leave, requests)
    claims = many(s.claims, costs)
    many(
        s.items,
        [
            {"claim_id": k, "category": "travel", "amount": c["amount"]}
            for k, c in zip(claims, costs)
        ],
    )
    ticket_ids = many(s.tickets, support)
    many(
        s.history,
        [
            {"ticket_id": k, "user_id": users[n // 2], "status": support[n]["status"]}
            for n, k in enumerate(ticket_ids)
        ],
    )
    return True


if __name__ == "__main__":
    engine = connect()
    with engine.begin() as db:
        if db.scalar(
            select(s.organizations.c.id).where(
                s.organizations.c.name == "Nexora Technologies"
            )
        ):
            print("Already seeded")
        else:
            seed(
                db,
                os.environ.get("NEXORA_DEMO_PASSWORD")
                or getpass("New synthetic demo password (14+ characters): "),
            )
            print("Synthetic accounts:", ", ".join(a for a, _ in ACCOUNTS.values()))
