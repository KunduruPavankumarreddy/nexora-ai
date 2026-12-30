"""BM25 and reciprocal-rank fusion for small, already-authorized snapshots."""

import math
import re
from collections import Counter

from app.observability.tracing import annotate

from .engine import STOP, rank, words
from .extract import screen
from .verification import check, normalize_request


def lexical(query, rows):
    terms = words(query)
    frequencies = [
        Counter(t for t in re.findall(r"\w+", row[5].casefold()) if t not in STOP)
        for row in rows
    ]
    count = len(frequencies)
    avg = max(1, sum(f.total() for f in frequencies) / max(count, 1))
    df = Counter(term for f in frequencies for term in f if term in terms)
    result = {}
    for row, f in zip(rows, frequencies, strict=True):
        norm = 1.2 * (0.25 + 0.75 * f.total() / avg)
        result[row[1], row[4]] = sum(
            math.log(1 + (count - df[t] + 0.5) / (df[t] + 0.5))
            * f[t]
            * 2.2
            / (f[t] + norm)
            for t in sorted(terms.intersection(f))
        )
    return result


def hybrid(query, vector, rows, *, dense=None, limit=4):
    # The original subject, support and conflict gates are mandatory before fusion.
    def normalized_match(question, quote):
        # Candidate only. The live reviewer must still check the entire snapshot.
        return check(question, quote, ()) == "evidence_checked"

    query = normalize_request(query)
    eligible = rank(query, vector, rows, limit=None, normalized_match=normalized_match)
    if len(eligible) < 2:
        return eligible
    bm25 = lexical(query, rows)

    def key(c):
        return c["version"], c["part"]

    if dense is not None:
        eligible.sort(key=lambda c: dense[key(c)])
    sparse = sorted(eligible, key=lambda c: -bm25[key(c)])
    orders = [
        {key(c): i for i, c in enumerate(order, 1)} for order in (eligible, sparse)
    ]
    return sorted(
        eligible, key=lambda c: -sum(1 / (60 + order[key(c)]) for order in orders)
    )[:limit]


def reviewable(query, candidates, limit=4):
    """Discard only quotes that would fail even with no competing evidence."""
    for candidate in candidates:
        screen(candidate["source"])
        screen(candidate["quote"])
    selected = []
    rejected = Counter()
    for candidate in candidates:
        state = check(query, candidate["quote"], ())
        if state == "evidence_checked":
            selected.append(candidate)
            if len(selected) == limit:
                break
        else:
            rejected[state] += 1
    annotate(
        pool_count=len(candidates),
        reviewable_count=len(selected),
        prefilter_reasons=dict(rejected),
    )
    return selected
