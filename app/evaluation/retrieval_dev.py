"""Independent from release packets. Synthetic development contrasts only."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Trial:
    query: str
    gold: str | None
    negatives: tuple[str, ...]


# Each positive also runs with the only supporting passage removed.
PAIRS = (
    (
        "How many bicycles does Acorn rent?",
        "Acorn rents 28 bicycles.",
        "Acorn repairs 28 bicycles.",
    ),
    (
        "When was the Cobalt telescope installed?",
        "The Cobalt telescope was installed on 2022-03-14.",
        "The Cobalt telescope was ordered on 2022-03-14.",
    ),
    (
        "How many batteries can the Slate charger accommodate?",
        "The Slate charger holds 4 batteries.",
        "The Slate charger ships with 4 batteries.",
    ),
    (
        "How much does a Marlin license cost?",
        "The Marlin license fee is EUR 65.",
        "A Marlin license takes 65 days to process.",
    ),
    (
        "How long does the Osprey workshop take?",
        "The Osprey workshop lasts 80 minutes.",
        "The Osprey workshop begins in 80 minutes.",
    ),
    (
        "Which team operates the Sable lift?",
        "The Engineering team operates the Sable lift.",
        "The Engineering team inspects the Sable lift.",
    ),
    (
        "How many parcels were delivered by Redwood?",
        "Redwood delivered 75 parcels.",
        "Redwood received 75 parcels.",
    ),
    (
        "How many keys did Indigo distribute?",
        "Indigo distributed 18 keys.",
        "Indigo collected 18 keys.",
    ),
    (
        "When did Coral launch the newsletter?",
        "Coral launched the newsletter on 12 April 2021.",
        "Coral drafted the newsletter on 12 April 2021.",
    ),
    (
        "Who inspected the Quartz silo?",
        "Maintenance inspected the Quartz silo.",
        "The Quartz silo was inspected yesterday.",
    ),
    (
        "How many laptops did Garnet purchase?",
        "Garnet bought 14 laptops.",
        "Garnet returned 14 laptops.",
    ),
    (
        "How many samples does Auburn analyze per week?",
        "Auburn analyzes 42 samples weekly.",
        "Auburn analyzes 42 samples monthly.",
    ),
    (
        "How many crates does Lagoon ship each month?",
        "Lagoon ships 120 crates per month.",
        "Lagoon ships 120 crates every week.",
    ),
    (
        "How many rooms are available at Elm?",
        "Elm has 17 available rooms.",
        "Elm has 17 unavailable rooms.",
    ),
    (
        "How many minutes does Laurel training last?",
        "Laurel training takes 35 minutes.",
        "Laurel training takes 35 hours.",
    ),
    (
        "On what date did Dune reopen?",
        "Dune reopened on 2024-02-29.",
        "Dune reopened on 2023-02-29.",
    ),
)
EXTRA = (
    Trial(
        "When does Wattle depart?",
        None,
        ("Wattle departs at 6 AM.", "Wattle departs at 6 PM."),
    ),
    Trial(
        "How many places does the Bramble studio offer?",
        None,
        ("Bramble studio offers 17 places.", "Bramble studio offers 19 places."),
    ),
    Trial(
        "How many helmets did Amber purchase?",
        None,
        ("Amber purchased 31 helmets.", "Amber purchased 43 helmets."),
    ),
    Trial(
        "Who manages the Cipher exhibition?",
        None,
        (
            "Maintenance manages the Cipher exhibition.",
            "Education manages the Cipher exhibition.",
        ),
    ),
    Trial(
        "Where is the Tulip terminal?",
        None,
        ("The Tulip terminal is in Bay A.", "The Tulip terminal is in Bay C."),
    ),
    Trial(
        "What is the cost of an Atlas membership?",
        None,
        (
            "An Atlas student membership costs USD 5.",
            "An Atlas family membership costs USD 16.",
        ),
    ),
    Trial(
        "How many kits did Nimbus donate?",
        None,
        ("Nimbus donated kits. Helix donated 32 kits.",),
    ),
    Trial(
        "How many tons of rice did Oriole deliver?",
        None,
        ("Oriole delivered 9 tons of wheat.",),
    ),
)
# Deliberate lexical collisions. Some also have near-identical subject names.
DISTRACTORS = (
    "How many bicycles does Acorn repair?",
    "Acorn rental bicycles need inspection.",
    "Acorn rents electric scooters.",
    "Acorn stocks bicycle rental stands.",
    "The Slate charger accommodates tools.",
    "The Slate charger battery capacity is unknown.",
    "Redwood parcel deliveries are tracked.",
    "Indigo key distribution is pending.",
    "The Cobalt telescope installation date is pending.",
    "Cobalt telescope installation takes weeks.",
    "Garnet laptop purchase requests need approval.",
    "Garnet purchased laptop cases.",
    "Osprey workshop registration takes 12 minutes.",
    "The Osprey seminar starts at noon.",
    "Auburn test samples are archived weekly.",
    "Auburn analyzes weekly survey results.",
    "The Quartz silo inspection is pending.",
    "The Quartz office was inspected yesterday.",
    "Dune reopening plans are under review.",
    "Dune operates on Fridays.",
    "The Sable lift safety team meets weekly.",
    "Marlin license renewal costs are pending.",
    "Where does Lagoon ship its crates?",
    "Coral newsletter launch plans are confidential.",
)
TRIALS = (
    tuple(Trial(q, g, (n,)) for q, g, n in PAIRS)
    + tuple(Trial(q, None, (n,)) for q, g, n in PAIRS)
    + EXTRA
)
