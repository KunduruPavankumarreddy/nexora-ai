"""Synthetic development controls only. No production text or frozen evaluation inputs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    group: str
    query: str
    evidence: str
    supported: bool
    alternative: str = ""
    alternative_supported: bool = False


CASES = (
    Case("subject", "How many lockers does Delta have?", "Delta has 32 lockers.", True),
    Case(
        "subject", "How many lockers does Delta have?", "Omega has 32 lockers.", False
    ),
    Case(
        "subject",
        "How many lockers does delta have?",
        "Delta has a garage. Omega has 32 lockers.",
        False,
    ),
    Case(
        "attribute",
        "What is the Orion renewal fee?",
        "The Orion renewal fee is INR 420.",
        True,
    ),
    Case(
        "attribute",
        "What is the Orion renewal fee?",
        "The Orion registration fee is INR 420.",
        False,
    ),
    Case(
        "attribute",
        "What is the Orion renewal fee?",
        "The Orion renewal fee is not specified.",
        False,
    ),
    Case(
        "date",
        "When does the Alder permit expire?",
        "The Alder permit expires on 2028-03-09.",
        True,
    ),
    Case(
        "date",
        "When does the Alder permit expire?",
        "The Alder permit expires after review.",
        False,
    ),
    Case(
        "date",
        "Does the Alder permit expire on 2028-03-09?",
        "The Alder permit expires on 2028-09-03.",
        False,
    ),
    Case(
        "unit",
        "How many hours is the Raven response window?",
        "The Raven response window is 6 hours.",
        True,
    ),
    Case(
        "unit",
        "How many hours is the Raven response window?",
        "The Raven response window is 6 days.",
        False,
    ),
    Case(
        "unit", "Is the Lantern budget USD 45?", "The Lantern budget is INR 45.", False
    ),
    Case(
        "number", "Is the Slate maximum 3.5 kg?", "The Slate maximum is 3.5 kg.", True
    ),
    Case(
        "number", "Is the Slate maximum 3.5 kg?", "The Slate maximum is 35 kg.", False
    ),
    Case(
        "missing",
        "How many permits does Harbor issue?",
        "Harbor issues permits.",
        False,
    ),
    Case(
        "missing",
        "Who approves the Frost audit?",
        "The Frost audit is approved.",
        False,
    ),
    Case(
        "conflict",
        "How many seats does Spruce have?",
        "Spruce has 12 seats.",
        False,
        "Spruce has a total of 16 seats.",
    ),
    Case(
        "conflict",
        "How many seats does Spruce have?",
        "Spruce has 12 seats.",
        True,
        "Larch has 16 seats.",
    ),
    Case(
        "conflict",
        "How long is the Indigo review period?",
        "The Indigo review period is 8 days.",
        False,
        "Indigo review period: 8 weeks.",
    ),
    Case(
        "conflict",
        "How long is the Indigo review period?",
        "The Indigo review period is 8 days.",
        True,
        "Indigo review period: 8 days.",
        alternative_supported=True,
    ),
    Case(
        "subject",
        "How many seats does Azure have?",
        "Azure has 3 desks while Birch has 8 seats.",
        False,
    ),
    Case(
        "attribute",
        "Who approves the Frost audit?",
        "The Frost audit is approved by Operations.",
        True,
    ),
    Case(
        "attribute", "Where is the Ember lab?", "The Ember lab is in Pavilion C.", True
    ),
    Case(
        "date",
        "When does the Zenith pass expire?",
        "The Zenith pass expires in August.",
        True,
    ),
)
