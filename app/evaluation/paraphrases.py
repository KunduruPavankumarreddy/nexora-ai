"""Synthetic semantic contrast pairs for development; independent of the multimodal suite."""

CASES = (
    (
        "How many guests can the Linden hall accommodate?",
        "Linden hall seats 120 guests.",
        True,
    ),
    (
        "How many guests can the Linden hall accommodate?",
        "Linden hall employs 12 staff.",
        False,
    ),
    (
        "What is the Maple enrollment charge?",
        "The Maple enrollment fee is 40 dollars.",
        True,
    ),
    (
        "What is the Maple enrollment charge?",
        "The Maple renewal fee is 40 dollars.",
        False,
    ),
    ("What is the cost of a Falcon permit?", "A Falcon permit costs 60 dollars.", True),
    (
        "How much does a Falcon permit cost?",
        "A Falcon permit requires 60 days for approval.",
        False,
    ),
    (
        "What is the maximum weight of a Silver parcel?",
        "The weight limit for a Silver parcel is 3 kg.",
        True,
    ),
    (
        "What is the maximum weight of a Silver parcel?",
        "The minimum weight for a Silver parcel is 3 kg.",
        False,
    ),
    (
        "At what time does the Oak shuttle depart?",
        "The Oak shuttle leaves at 7 AM.",
        True,
    ),
    (
        "At what time does the Oak shuttle depart?",
        "The Oak shuttle arrives at 7 AM.",
        False,
    ),
    (
        "How frequently is the Beacon log reviewed?",
        "The Beacon log is reviewed every 4 weeks.",
        True,
    ),
    (
        "How frequently is the Beacon log reviewed?",
        "The Beacon log was reviewed on Tuesday.",
        False,
    ),
    ("How many desks does Olive provide?", "Olive supplies 32 desks.", True),
    ("How many desks does Olive provide?", "Olive removed 32 desks.", False),
    ("How many parcels does Violet ship?", "Violet dispatches 22 parcels.", True),
    ("How many parcels does Violet ship?", "Violet receives 22 parcels.", False),
    ("How many rooms does Linden offer?", "Linden has 14 rooms.", True),
    ("How many rooms does Linden offer?", "Linden closed 14 rooms.", False),
)
