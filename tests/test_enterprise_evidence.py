import pytest

from app.evaluation.context_dev import CASES as CONTEXT
from app.evaluation.evidence_v1 import CASES
from app.evaluation.paraphrases import CASES as PAIRS
from app.evaluation.predicates_dev import CASES as PREDICATES
from app.evaluation.relations_dev import CASES as RELATIONS
from app.rag.verification import check, review


@pytest.mark.parametrize("case", CASES, ids=[str(i) for i in range(len(CASES))])
def test_evidence(case):
    state = check(case.query, case.evidence, [case.evidence, case.alternative])
    assert (state == "evidence_checked") == case.supported


def test_rejected_selection_never_retains_quote():
    result = review(
        "How many crates does Finch have?",
        {"status": "supported", "answer": "Oak has 9 crates.", "citations": [{}]},
        [],
    )
    assert result["status"] == "abstained" and not result["citations"]
    assert "Oak" not in result["answer"]


def test_ranking_controls():
    from app.evaluation.evidence import ranking

    assert ranking([3], set()) == {}
    assert ranking([], {4}) == {"precision": 0, "recall": 0, "mrr": 0, "ndcg": 0}
    metrics = ranking([2, 3, 1], {3, 1}, 2)
    assert metrics["precision"] == metrics["recall"] == metrics["mrr"] == 0.5
    assert metrics["ndcg"] == pytest.approx(0.3868528)
    with pytest.raises(ValueError):
        ranking([2, 2], {2})


def test_reports_respect_denominators():
    from app.evaluation.evidence import summarize

    item = {
        "id": 1,
        "group": "test",
        "correct": False,
        "answerable": True,
        "emitted": False,
        "selected": False,
        "selection_supported": False,
        "rank": {},
    }
    report = summarize([item], True)
    assert (
        report["unsupported_rate"] is None and report["correct_abstention_rate"] is None
    )
    assert report["false_refusal_rate"] == 1 and report["failed_ids"] == [1]


@pytest.mark.parametrize(
    ("question", "quote", "ok"),
    [
        ("When do the leases expire?", "The leases expire after 12 months.", True),
        (
            "What date do the leases expire?",
            "The leases expire after 12 months.",
            False,
        ),
        (
            "What is the submission deadline?",
            "Submission is required within 2 working days.",
            True,
        ),
        ("What is the departure time?", "Departure costs 6 dollars.", False),
        (
            "What is the opening time for the library?",
            "The library opens at 7 AM.",
            True,
        ),
    ],
)
def test_temporal_constraints(question, quote, ok):
    assert (check(question, quote, [quote]) == "evidence_checked") == ok


def test_quality_gates_do_not_confuse_provenance_with_support():
    from app.evaluation.public_checks import passes

    report = {
        "errors": 0,
        "passed": 98,
        "total": 100,
        "emitted": 50,
        "groundedness": 0.98,
        "unsupported_rate": 0.02,
    }
    assert passes(report)
    for change in [
        {"errors": 1},
        {"passed": 94},
        {"emitted": 0},
        {"unsupported_rate": 0.021},
        {"groundedness": 0.979},
    ]:
        assert not passes({**report, **change})
    assert not passes(
        {"success_rate": 0.96, "categories": {"concept": 0.92, "math": 1}}
    )


@pytest.mark.parametrize(
    ("question", "quote", "expected"), PAIRS, ids=[str(i) for i in range(len(PAIRS))]
)
def test_paraphrase_contrasts(question, quote, expected):
    assert (check(question, quote, [quote]) == "evidence_checked") == expected


@pytest.mark.parametrize(
    ("question", "quote", "expected"),
    RELATIONS + PREDICATES,
    ids=[str(i) for i in range(len(RELATIONS + PREDICATES))],
)
def test_relation_binding(question, quote, expected):
    assert (check(question, quote, [quote]) == "evidence_checked") == expected


@pytest.mark.parametrize(
    "value", ["0 AM", "26 PM", "11:80 pm", "2029/02/29", "may reopen"]
)
def test_bad_time(value):
    quote = f"The Birch office opens at {value}."
    assert (
        check("When does the Birch office open?", quote, [quote]) != "evidence_checked"
    )


def test_actor_conflict_and_deadline():
    question = "Who approves the Cedar audit?"
    quote = "Operations approves the Cedar audit."
    assert (
        check(question, quote, [quote, "Finance approves the Cedar audit."])
        == "conflicting_statements"
    )
    deadline = "The Cedar audit is approved by the deadline."
    assert check(question, deadline, [deadline]) == "review_required"


def test_normalized_candidate_preserves_raw_gates_and_pilot():
    import numpy as np

    from app.rag.engine import rank
    from app.rag.fusion import hybrid

    query = "How long does the Poppy training last?"
    vector = np.array([1, 0], dtype="<f4")

    def rows(text, similarity=0.72):
        value = np.array([similarity, (1 - similarity**2) ** 0.5], dtype="<f4")
        return [("course", "v1", "text", 1, 0, text, value.tobytes())]

    good = "Poppy training takes 10 hours."
    assert not rank(query, vector, rows(good))
    assert hybrid(query, vector, rows(good))[0]["quote"] == good
    assert not hybrid(query, vector, rows(good, 0.56))
    assert not hybrid(query, vector, rows("Poppy training starts in 10 hours."))
    assert not hybrid(query, vector, rows("Other training lasts 10 hours."))
    assert not hybrid(
        query, vector, rows(good) + rows("Poppy training takes 20 hours.")
    )


@pytest.mark.parametrize("verb", ["starts in", "takes place in", "begins after"])
def test_time_until_start_is_not_a_duration(verb):
    quote = f"The Copper course {verb} 2 hours."
    assert check("How long is the Copper course?", quote, [quote]) != "evidence_checked"


def test_plural_retrieval_requires_subject_and_predicate():
    import numpy as np

    from app.rag.fusion import hybrid

    def find(quote):
        vector = np.array([1, 0], dtype="<f4")
        return hybrid(
            "When is the Fern permit deadline?",
            vector,
            [("forms", "v", "text", 1, 0, quote, vector.tobytes())],
        )

    assert find("Fern permits are due on Monday.")
    assert not find("Fern permits open on Monday.")
    assert not find("Ferns permits are due on Monday.")


@pytest.mark.parametrize("case", CONTEXT, ids=[str(i) for i in range(len(CONTEXT))])
def test_context_binding(case):
    state = check(case.query, case.evidence, [case.evidence, case.alternative])
    assert (state == "evidence_checked") == case.supported


def test_polite_frame_never_removes_subject():
    from app.rag.verification import normalize_request

    assert (
        normalize_request("Could you tell me who leads Cloud North?")
        == "who leads Cloud North?"
    )
    assert normalize_request("Could you tell me not to change it?").startswith("Could")


def test_clock_conflicts_with_minutes_and_duration():
    first = "Birch closes at 7:30 am."
    assert (
        check("When does Birch close?", first, [first, "Birch closes at 7:30 pm."])
        == "conflicting_values"
    )
    duration = "The Birch tour takes 30 minutes."
    assert (
        check("How much time does the Birch tour take?", duration, [duration])
        == "evidence_checked"
    )


def test_duration_must_not_accept_clock_alone():
    quote = "The Fern tour is at 8 am."
    assert (
        check("How much time is the Fern tour?", quote, [quote]) != "evidence_checked"
    )
