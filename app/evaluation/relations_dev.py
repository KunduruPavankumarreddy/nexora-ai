"""New synthetic pairs measuring predicate, scope, and temporal binding."""

CASES = (
    (
        "Who approves the Coral inspection?",
        "Operations approves the Coral inspection.",
        True,
    ),
    (
        "Who approves the Coral inspection?",
        "The Coral inspection is approved by Friday.",
        False,
    ),
    (
        "Who manages the Marigold site?",
        "The Facilities team manages the Marigold site.",
        True,
    ),
    (
        "Who manages the Marigold site?",
        "The Marigold site is managed by an unknown team.",
        False,
    ),
    ("Where is the Topaz kiosk?", "The Topaz kiosk is on level 2.", True),
    ("Where is the Topaz kiosk?", "The Topaz kiosk is open on Mondays.", False),
    (
        "When does the Jasper permit expire?",
        "The Jasper permit expires on 19 October 2028.",
        True,
    ),
    (
        "When does the Jasper permit expire?",
        "The Jasper permit expires on 31 February 2028.",
        False,
    ),
    (
        "When does the Indigo course begin?",
        "The Indigo course begins on April 7, 2029.",
        True,
    ),
    (
        "When does the Indigo course begin?",
        "The Indigo course may begin after committee approval.",
        False,
    ),
    (
        "How long does the Onyx orientation last?",
        "Onyx orientation takes 45 minutes.",
        True,
    ),
    (
        "How long does the Onyx orientation last?",
        "Onyx orientation starts in 45 minutes.",
        False,
    ),
    (
        "How many days of training do Pearl interns get?",
        "Pearl interns receive 6 days of training.",
        True,
    ),
    (
        "How many days of training do Pearl interns get?",
        "Pearl interns request 6 days of training.",
        False,
    ),
    ("How long is the Elm course?", "The Elm course lasts 2 hours.", True),
    ("How long is the Elm course?", "The Elm course costs USD 200.", False),
    ("What is the Palm workshop fee?", "The Palm workshop fee is EUR 100.", True),
    (
        "What is the Palm workshop fee?",
        "The Palm workshop fee is due on 2028-04-03.",
        False,
    ),
    ("When does the Ruby service start?", "The Ruby service starts at 07:45.", True),
    ("When does the Ruby service start?", "The Ruby service starts at 27:75.", False),
)
