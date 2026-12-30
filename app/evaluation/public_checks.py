"""Synthetic development fixtures and original aggregate thresholds only."""

import random

from sqlalchemy import create_engine, select

from app.enterprise.identity import Actor
from app.enterprise.vault import scope, table

from .retrieval_dev import DISTRACTORS


def visible(trial, seed):
    # Enforce the same owner and organization predicate BEFORE any embedding.
    texts = list(DISTRACTORS) + list(trial.negatives)
    if trial.gold:
        texts.append(trial.gold)
    random.Random(seed).shuffle(texts)
    actor = Actor(1, 1, "fixture", 1, 1, frozenset({"self"}))
    db = create_engine("sqlite://")
    records = [(1, 1, t) for t in texts] + [(2, 1, "peer"), (1, 2, "tenant")]
    with db.begin() as conn:
        table.create(conn)
        conn.execute(
            table.insert(),
            [
                {
                    "org_id": org,
                    "user_id": uid,
                    "version": f"{i:032x}",
                    "name_digest": str(i),
                    "ciphertext": str(i),
                }
                for i, (uid, org, _) in enumerate(records)
            ],
        )
        ids = conn.scalars(
            select(table.c.ciphertext).where(scope(actor)).order_by(table.c.id)
        ).all()
    db.dispose()
    if ids != list(map(str, range(len(texts)))):
        raise RuntimeError("Scope failure")
    return [records[int(i)][2] for i in ids]


def passes(summary):
    if "categories" in summary:
        return (
            summary["success_rate"] >= 0.95
            and summary["categories"]["concept"] >= 0.95
            and all(v == 1 for k, v in summary["categories"].items() if k != "concept")
        )
    return (
        summary["errors"] == 0
        and summary["passed"] / summary["total"] >= 0.95
        and summary["emitted"] > 0
        and summary["groundedness"] >= 0.98
        and summary["unsupported_rate"] <= 0.02
    )
