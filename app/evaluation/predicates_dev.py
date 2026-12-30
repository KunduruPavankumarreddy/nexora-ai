"""Development only. Compare the same subjects across different predicates."""

CASES = (
    (
        "How many seats are available in Juniper hall?",
        "Juniper hall has 80 available seats.",
        True,
    ),
    (
        "How many seats are available in Juniper hall?",
        "Juniper hall has 80 reserved seats.",
        False,
    ),
    (
        "What is the fee for Basil registration?",
        "Basil registration costs GBP 55.",
        True,
    ),
    (
        "What is the fee for Basil registration?",
        "Basil registration costs are not yet known.",
        False,
    ),
    ("When does the Lotus desk close?", "The Lotus desk shuts at 18:30.", True),
    ("When does the Lotus desk close?", "The Lotus desk opens at 18:30.", False),
    (
        "Who supervises the Tulip program?",
        "Personnel supervises the Tulip program.",
        True,
    ),
    (
        "Who supervises the Tulip program?",
        "The Tulip program is supervised by next Monday.",
        False,
    ),
    (
        "How long is the Violet briefing?",
        "The Violet briefing runs for 90 minutes.",
        True,
    ),
    (
        "How long is the Violet briefing?",
        "The Violet briefing was postponed for 90 minutes.",
        False,
    ),
    (
        "When is the Ash application deadline?",
        "Ash applications are due on November 3, 2029.",
        True,
    ),
    (
        "When is the Ash application deadline?",
        "Ash applications open on November 3, 2029.",
        False,
    ),
    (
        "How many visitors can the Larch room hold?",
        "The Larch room accommodates 25 visitors.",
        True,
    ),
    (
        "How many visitors can the Larch room hold?",
        "The Larch room recorded 25 visitors.",
        False,
    ),
    (
        "Where is the Opal help desk?",
        "The Opal help desk is located inside Hall B.",
        True,
    ),
    (
        "Where is the Opal help desk?",
        "The Opal help desk is available on request.",
        False,
    ),
)
