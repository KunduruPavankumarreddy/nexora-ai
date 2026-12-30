"""Fresh development controls: distinguish event duration from a separate process."""

import pytest

from app.rag.verification import check

QUESTION = "How long does the Koru course take?"
QUOTE = "The Koru course lasts 90 minutes."


@pytest.mark.parametrize("process", ["registration", "setup", "preparation", "cleanup"])
def test_separate_process(process):
    other = f"Koru course {process} takes 20 minutes."
    assert check(QUESTION, QUOTE, [QUOTE, other]) == "evidence_checked"
    assert check(QUESTION, other, [QUOTE, other]) != "evidence_checked"


@pytest.mark.parametrize(
    "other",
    [
        "Koru course takes 20 minutes.",
        "The Koru course including setup takes 20 minutes.",
        "Koru course setup takes 20 minutes but the Koru course lasts 45 minutes.",
        "Koru course preparation takes 20 minutes and Koru course lasts 65 minutes.",
        "Koru course takes 90 hours.",
        "Koru course registration and Koru course take 20 minutes.",
        "Koru course takes 90 minutes per week.",
        "Koru course registration never takes 20 minutes.",
    ],
)
def test_uncertain_competing_scope_abstains(other):
    assert check(QUESTION, QUOTE, [QUOTE, other]) != "evidence_checked"


def test_process_itself_still_checks_conflicts():
    q = "How long does the Koru course setup take?"
    quote = "The Koru course setup takes 20 minutes."
    assert (
        check(q, quote, [quote, "Koru course setup takes 40 minutes."])
        == "conflicting_values"
    )
