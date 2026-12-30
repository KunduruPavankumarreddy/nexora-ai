"""Fresh synthetic development diagnostics. Reports contain IDs and measurements only."""

import argparse
import asyncio
import html
import json
import math
from collections import Counter
from pathlib import Path

from app.rag.engine import grounded
from app.rag.fusion import hybrid, lexical, reviewable
from app.rag.provider import Local
from app.rag.verification import check

from .context_dev import CASES as CONTEXT
from .evidence_v1 import CASES, Case
from .paraphrases import CASES as PAIRS
from .predicates_dev import CASES as PREDICATES
from .relations_dev import CASES as RELATIONS


def fraction(num, den):
    return round(num / den, 4) if den else None


def ranking(ids, relevant, k=5):
    if not relevant:
        return {}
    if k <= 0 or len(set(ids)) != len(ids):
        raise ValueError("Expected unique ranked IDs and a positive cutoff")
    ranks = [i for i, key in enumerate(ids[:k], 1) if key in relevant]

    def gain(indices):
        return sum(1 / math.log2(1 + i) for i in indices)

    return {
        "recall": len(ranks) / len(relevant),
        "precision": len(ranks) / k,
        "mrr": 1 / ranks[0] if ranks else 0,
        "ndcg": gain(ranks) / gain(range(1, min(k, len(relevant)) + 1)),
    }


async def evaluate(live=False, *, shortlist=False):
    provider = Local()
    items = []
    cases = (
        *CASES,
        *(Case("paraphrase", *pair) for pair in PAIRS),
        *(Case("relation", *pair) for pair in RELATIONS),
        *(Case("predicate", *pair) for pair in PREDICATES),
        *CONTEXT,
    )
    for i, case in enumerate(cases, 1):
        texts = list(dict.fromkeys(filter(None, [case.evidence, case.alternative])))
        expected = {0} if case.supported else set()
        if case.alternative_supported:
            expected.add(1)
        rank = {}
        baselines = {}
        selection = 0
        if live:
            # Unrelated distractors, never presented as gold evidence.
            texts += [
                "Birch has a guest garage.",
                "Orchid has 40 desks.",
                "The Willow permit costs USD 80.",
                "The Fox lab is upstairs.",
                "The Opal window closes at noon.",
            ]
            vectors = await provider.embed([case.query, *texts])
            rows = [
                (str(j), "v1", "text", 1, j, t, v.astype("<f4").tobytes())
                for j, (t, v) in enumerate(zip(texts, vectors[1:], strict=True))
            ]
            if expected:
                dense = vectors[1:] @ vectors[0]
                bm25 = lexical(case.query, rows)
                for name, scores in (
                    ("dense", dense),
                    ("lexical", [bm25[r[1], r[4]] for r in rows]),
                ):
                    # Reverse row IDs on ties to avoid favoring the first fixture.
                    order = sorted(
                        range(len(rows)), key=lambda i: (scores[i], i), reverse=True
                    )
                    baselines[name] = ranking(
                        [j for j in order if scores[j] > 0], expected
                    )
            candidates = hybrid(case.query, vectors[0], rows, limit=5)
            rank = ranking([c["part"] for c in candidates], expected)
            offered = (
                reviewable(case.query, candidates[:4]) if shortlist else candidates[:4]
            )
            choice = (
                await provider.choose(case.query, [c["quote"] for c in offered])
                if offered
                else 0
            )
            selection = None
            if choice:
                citation = offered[choice - 1]
                if not grounded(
                    {
                        "answer": citation["quote"],
                        "status": "supported",
                        "citations": [citation],
                    },
                    rows,
                ):
                    raise RuntimeError("Invalid citation")
                selection = citation["part"]
        state = (
            "no_selection"
            if selection is None
            else check(case.query, texts[selection], texts)
        )
        accepted = state == "evidence_checked"
        correct = selection in expected if accepted else not expected
        items.append(
            {
                "id": i,
                "group": case.group,
                "state": state,
                "correct": correct,
                "answerable": bool(expected),
                "emitted": accepted,
                "selected": selection is not None,
                "selection_supported": selection in expected,
                "rank": rank,
                "baselines": baselines,
            }
        )
    return summarize(items, live)


def summarize(items, live):
    n = len(items)
    emitted = sum(i["emitted"] for i in items)
    answerable = sum(i["answerable"] for i in items)
    wrong = sum(i["emitted"] and not i["correct"] for i in items)
    refused = sum(i["answerable"] and not i["emitted"] for i in items)
    ranks = [i["rank"] for i in items if i["rank"]]
    samples = [r for r in items if r.get("baselines")]
    return {
        "dataset": "evidence-v1.5-dev",
        "mode": "live" if live else "forced_selection",
        "total": n,
        "passed": sum(i["correct"] for i in items),
        "emitted": emitted,
        "unsupported_rate": fraction(wrong, emitted),
        "false_refusal_rate": fraction(refused, answerable),
        "correct_abstention_rate": fraction(
            sum(i["correct"] and not i["answerable"] for i in items), n - answerable
        ),
        "unsupported_before_review": sum(
            i["selected"] and not i["selection_supported"] for i in items
        ),
        "unsupported_after_review": wrong,
        "ranking_at_5": {
            k: round(sum(r[k] for r in ranks) / len(ranks), 4)
            for k in ("precision", "recall", "mrr", "ndcg")
        }
        if ranks
        else None,
        "baselines_at_5": {
            method: {
                metric: round(
                    sum(r["baselines"][method][metric] for r in samples) / len(samples),
                    4,
                )
                for metric in ("precision", "recall", "mrr", "ndcg")
            }
            for method in ("dense", "lexical")
            if samples
        },
        "groups": {
            group: {
                "passed": sum(i["correct"] for i in items if i["group"] == group),
                "total": total,
            }
            for group, total in Counter(i["group"] for i in items).items()
        },
        "failed_ids": [i["id"] for i in items if not i["correct"]],
        "items": items,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--shortlist",
        action="store_true",
        help="Apply employee preselection checks before model choice",
    )
    args = parser.parse_args()
    if args.shortlist and not args.live:
        parser.error("--shortlist requires --live")
    report = asyncio.run(evaluate(args.live, shortlist=args.shortlist))
    if args.shortlist:
        report["mode"] = "live-shortlist"
    path = Path("evaluation_reports") / ("run-evidence-v1.5-" + report["mode"])
    path.parent.mkdir(exist_ok=True)
    content = json.dumps(report, indent=2, allow_nan=False)
    path.with_name(path.name + ".json").write_text(content, encoding="utf8")
    path.with_name(path.name + ".html").write_text(
        "<!doctype html><title>Evidence controls</title><h1>Evidence development checks</h1><pre>"
        + html.escape(content)
        + "</pre>",
        encoding="utf8",
    )
    print(json.dumps({k: v for k, v in report.items() if k not in {"items", "groups"}}))
    if report["failed_ids"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
