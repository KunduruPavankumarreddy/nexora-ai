"""Conservative English extract checks, not a general natural-language entailment judge."""

import re
from datetime import date

from .engine import ABSTAIN, STOP

NUMBER = re.compile(r"(?<!\w)[+-]?\d+(?:[-/:.]\d+)*(?!\w)")
UNIT = re.compile(
    r"\b(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|kg|km|inr|usd|eur|gb|mb)\b|%"
)
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
MONTH = "(?:" + "|".join(MONTHS) + ")"
CALENDAR = re.compile(
    rf"\b(?:\d{{4}}[-/]\d{{1,2}}[-/]\d{{1,2}}|\d{{1,2}} {MONTH},? \d{{4}}|{MONTH} \d{{1,2}},? \d{{4}})\b"
)
TIME = re.compile(
    rf"\b(?:\d{{4}}[-/]\d{{1,2}}[-/]\d{{1,2}}|\d{{1,2}}:\d{{2}}(?:\s*(?:am|pm))?|\d{{1,2}}\s*(?:am|pm)|noon|midnight|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|{MONTH})\b"
)
PERIOD = re.compile(
    r"\b\d+(?:\.\d+)?\s+(?:business |working )?(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b"
)
MONEY = re.compile(
    r"[$€£₹]|\b(?:usd|inr|eur|gbp|dollars?|rupees?|euros?|pounds?|cents?)\b"
)
MISSING = re.compile(
    r"\b(?:unknown|unspecified|pending|tbd|unavailable|not (?:yet |currently )?(?:set|known|specified|available|provided|listed|confirmed|defined))\b"
)
FILLER = STOP | {
    "has",
    "have",
    "had",
    "were",
    "much",
    "long",
    "there",
    "its",
    "s",
    "about",
    "show",
    "according",
    "document",
    "source",
    "my",
}


DURATION = re.compile(
    r"\b(?:after|within|before|in|every)\s+\d+(?:\.\d+)?\s+(?:working |business )?(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b"
)
FORMS = {
    "opening": "open",
    "bought": "purchase",
    "buy": "purchase",
    "purchased": "purchase",
    "delivered": "deliver",
    "distributed": "distribute",
    "launched": "launch",
    "reopened": "reopen",
    "inspected": "inspect",
    "each": "per",
    "shut": "close",
    "supervised": "supervise",
    "get": "receive",
    "managed": "manage",
    "supplie": "provide",
    "supply": "provide",
    "dispatche": "ship",
    "dispatch": "ship",
    "closing": "close",
    "rental": "rent",
    "expiry": "expire",
    "expiration": "expire",
    "frequently": "often",
    "frequency": "often",
    "accommodate": "capacity",
    "maximum": "limit",
    "cap": "limit",
    "charge": "fee",
    "price": "fee",
    "cost": "fee",
    "departure": "depart",
    "arrival": "arrive",
}


REQUEST_PREFIX = re.compile(
    r"^(?:(?:can|could|would) you (?:please )?(?:tell me|let me know)|"
    r"(?:please )?let me know|according to (?:the )?(?:source|document),?)\s+"
    r"(?=(?:what|who|where|how|when|which)\b)",
    re.IGNORECASE,
)
CLOCK = re.compile(r"\b(?:\d{1,2}:\d{2}|\d{1,2}\s*(?:am|pm)|noon|midnight)\b")
RECURRENCE = re.compile(
    r"\b(?:once|twice|\d+ times?) (?:a|an|per) (?:hour|day|week|month|year)\b"
)


def normalize_request(text):
    # Strip only a leading request frame; retain scopes, actors and negation.
    core = REQUEST_PREFIX.sub("", " ".join(text.split()), count=1)
    return re.sub(r"^(what|when|where|who)['’]s\b", r"\1 is", core, flags=re.IGNORECASE)


RATE_UNITS = {
    "hourly": "hour",
    "daily": "day",
    "weekly": "week",
    "monthly": "month",
    "yearly": "year",
    "annually": "year",
}
DURATION_QUERY = re.compile(
    r"\bhow (?:long|much time|many (?:seconds|minutes|hours|days|weeks|months|years))\b"
)


def terms(text):
    stems = {
        (w.removesuffix("d") if w.endswith("ved") else w.removesuffix("s"))
        if len(w) > 3 and not w.endswith("ss")
        else w
        for w in re.findall(r"[^\W\d_]+", text.casefold())
        if w not in FILLER
    }
    normalized = {FORMS.get(w, w) for w in stems}
    for word in stems & RATE_UNITS.keys():
        normalized.update(("per", RATE_UNITS[word]))
    if re.search(r"\bholds?\s+(?:up to )?\d+\b", text):
        normalized.add("capacity")
    if re.search(r"\bseats?\s+\d+\b", text):
        normalized.add("capacity")
    if re.search(r"\bleaves?\s+(?:at|by|every)\b", text):
        normalized.add("depart")
    if RECURRENCE.search(text) or re.search(
        r"\b(?:every|daily|monthly|weekly|annually|quarterly|hourly)\b", text
    ):
        normalized.add("often")
    if re.search(
        r"\b(?:has|have|offers?)\s+\d+\s+(?:guest )?(?:rooms?|beds?|seats?|places?)\b",
        text,
    ):
        normalized.add("offer")
    return normalized


def values(text):
    units = {u.removesuffix("s") for u in UNIT.findall(text)}
    units.update(RATE_UNITS[w] for w in re.findall(r"[a-z]+", text) if w in RATE_UNITS)
    return set(NUMBER.findall(text)), units


def sentences(text):
    return re.split(r"(?<=[.!?])\s+|[\n;]", text.casefold())


def valid_temporal(text):
    for match in CALENDAR.finditer(text):
        parts = match[0].replace(",", "").split()
        try:
            if len(parts) == 1:
                date(*map(int, parts[0].replace("/", "-").split("-")))
            else:
                month, day = parts[:2] if parts[0] in MONTHS else parts[1::-1]
                date(int(parts[2]), MONTHS.index(month) + 1, int(day))
        except ValueError:
            return False
    for hour, minute, ampm in re.findall(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", text):
        if int(minute) > 59 or not (
            1 <= int(hour) <= 12 if ampm else 0 <= int(hour) <= 23
        ):
            return False
    return all(
        1 <= int(hour) <= 12
        for hour in re.findall(r"(?<![:\w])(\d{1,2})\s*(?:am|pm)\b", text)
    )


def named_actor(question, sentence):
    # A deadline ("by Friday") is not an approver.
    suffix = re.search(r"\b(?:by|contact|owner is)\s+([a-z][\w -]*)", sentence)
    if suffix:
        actor = suffix[1].strip()
        if TIME.search(actor) or re.search(
            r"\b(?:deadline|due date|today|tomorrow|week|month|year|then)\b", actor
        ):
            return None
        return actor if terms(actor) - terms(question) else None
    verb = re.search(
        r"\bwho (approves|approved|manages|managed|owns|reviews|reviewed|inspects|inspected|supervises|leads|handles|runs|maintains)\b",
        question,
    )
    if not verb:
        return None
    actor, found, _ = sentence.partition(" " + verb[1] + " ")
    if actor.endswith((" was", " is", " were", " are")):
        return None
    if found and terms(actor) - terms(question) and not TIME.search(actor):
        return actor
    return None


def actor_mismatch(question, sentence):
    """For past-tense transfers, do not mistake a recipient for the actor."""
    active = re.search(
        r"\bdid (?:the )?([\w-]+) (buy|purchase|deliver|distribute|launch|reopen)\b",
        question,
    )
    passive = re.search(
        r"\b(delivered|distributed|purchased|launched|reopened) by (?:the )?([\w-]+)\b",
        question,
    )
    if active:
        actor, verb = active.groups()
    elif passive:
        verb, actor = passive.groups()
    else:
        return False
    root = FORMS.get(verb, verb)
    forms = {w for w, v in FORMS.items() if v == root} | {root}
    predicate = "(?:" + "|".join(sorted(forms)) + ")"
    name = re.escape(actor)
    return not (
        re.match(rf"^(?:the )?{name}\s+{predicate}\b", sentence.strip())
        or re.search(rf"\b{predicate} by (?:the )?{name}\b", sentence)
    )


def event_process_pattern(question):
    """Recognize only a standalone measurement of a different named process."""
    match = re.fullmatch(
        r"how long does (?:the )?([a-z][a-z -]{1,80}) (?:take|last)\??", question
    )
    if not match:
        return None
    subject = match[1]
    if not re.search(
        r"\b(?:class|course|workshop|seminar|conference|training|session|event|tour)$",
        subject,
    ):
        return None
    return re.compile(
        rf"(?:the )?{re.escape(subject)} (?:registration|setup|preparation|cleanup) "
        rf"(?:takes|lasts) {PERIOD.pattern}\.?"
    )


def check(question, quote, texts):
    q = normalize_request(question).casefold()
    numbers, units = values(q)
    anchors = terms(q) - units
    # Temporal attributes need explicit clock/calendar or duration evidence,
    # not a literal occurrence of the words "time" or "deadline".
    temporal = anchors & {"time", "deadline", "date"}
    anchors -= temporal
    if "hold" in anchors and re.search(r"\bhow many\b.*\bcan\b", q):
        anchors.remove("hold")
        anchors.add("capacity")
    if not anchors or re.search(r"\b(?:why|whose)\b", q):
        return "review_required"

    # Don't join a subject in one sentence with a value in another.
    duration = DURATION_QUERY.search(q)
    noun = re.search(r"\bhow many ([a-z]+) (?:did|do|does|were|are|can)\b", q)
    counted = noun[1].removesuffix("s") if noun else None

    def supports(s):
        available = terms(s)
        if duration and re.search(r"\b(?:takes?|lasts?|duration)\b", s):
            available.update({"last", "take", "duration"})
        if "deadline" in temporal and not re.search(
            r"\b(?:deadline|due|closes?|closing|no later than|required within|must .{0,32}within|by)\b",
            s,
        ):
            return False
        return anchors <= available

    def distinct_scope(s):
        # Noun compounds may describe an accessory or a process, not the
        # requested object. Never discard a competing number/negation just
        # because a qualifier appears somewhere in its sentence.
        if counted and re.search(
            rf"\b{re.escape(counted)}s? (?:cases?|stands?|covers?|boxes?|accessories)\b",
            s,
        ):
            return True
        if (
            duration
            and re.search(
                r"\b(?:registration|setup|preparation|cleanup|waiting|travel)\s+(?:takes?|lasts?|duration)\b",
                s,
            )
            and (terms(s) - anchors)
            & {"registration", "setup", "preparation", "cleanup", "waiting", "travel"}
        ):
            return True
        if (
            "rent" in anchors
            and "rental" not in q
            and re.search(r"\brental [a-z]+s\b", s)
            and not re.search(r"\brent(?:s|ed)?\b", s)
        ):
            return True
        if (
            "fee" in anchors
            and "renewal" not in anchors
            and re.search(r"\brenewal (?:fees?|costs?|prices?|charges?)\b", s)
        ):
            return True
        # A request, plan or proposal for an event does not establish that it happened.
        return bool(
            re.search(r"\b(?:did|was|were)\b", q)
            and (terms(s) - anchors) & {"request", "plan", "proposal"}
            and re.search(r"\b(?:plans?|proposals?|requests?)\b", s)
        )

    matches = [s for s in sentences(quote) if supports(s)]
    if len(matches) != 1:
        return "subject_or_attribute"
    sentence = matches[0]
    if (
        distinct_scope(sentence)
        or actor_mismatch(q, sentence)
        or sentence.rstrip().endswith("?")
        or re.search(
            r"\b(?:not|never)\s+(?:bought|purchased|delivered|launched|reopened|distributed|inspected)\b",
            sentence,
        )
    ):
        return "review_required"
    actual, measures = values(sentence)
    if re.search(r"\bhow many\b", q) and re.search(
        r"\b(?:not|never|neither|no longer)\b", sentence
    ):
        return "review_required"
    asks_who = re.search(r"\bwho\b", q)
    actor = named_actor(q, sentence) if asks_who else None
    if asks_who and not actor:
        return "review_required"
    if re.search(r"\bwhere\b", q):
        place = re.search(r"\b(?:at|in|inside|near|on)\s+(\w+)", sentence)
        if (
            not place
            or TIME.search(place[1])
            or PERIOD.search(sentence)
            or place[1].isdecimal()
            or place[1]
            in {"request", "demand", "advance", "time", "schedule", "order", "approval"}
        ):
            return "review_required"
    if "fee" in anchors and not MONEY.search(sentence):
        return "missing_or_mismatched_value"
    if (
        "how much" in q
        and "how much time" not in q
        and PERIOD.search(sentence)
        and not MONEY.search(sentence)
    ):
        return "missing_or_mismatched_value"
    if not valid_temporal(sentence):
        return "invalid_temporal_value"
    if MISSING.search(sentence) or not numbers <= actual or not units <= measures:
        return "missing_or_mismatched_value"
    if (
        re.search(
            r"\b(?:how many|how much|how long|fee|amount|price|cost|duration|retention period)\b",
            q,
        )
        and not actual
    ):
        return "missing_quantity"
    if "time" in temporal and not (
        CLOCK.search(sentence) or ("how much time" in q and PERIOD.search(sentence))
    ):
        return "missing_clock"
    if "date" in temporal and not CALENDAR.search(sentence):
        return "missing_date"
    if (temporal or re.search(r"\bwhen\b", q)) and not (
        TIME.search(re.sub(r"\bmay\s+(?=[a-z])", "", sentence))
        or ("how much time" in q and PERIOD.search(sentence))
        or ("date" not in temporal and DURATION.search(sentence))
    ):
        return "missing_date"
    if re.search(r"\b(?:how long|how much time)\b", q) and not PERIOD.search(sentence):
        return "missing_unit"
    if ("how long" in q or "how much time" in q) and re.search(
        r"\b(?:(?:starts?|begins?|ends?|takes? place|scheduled)\s+(?:in|after|within)|postponed|delayed|rescheduled)\b",
        sentence,
    ):
        return "review_required"
    if not (terms(sentence) - terms(q) or actual or TIME.search(sentence)):
        return "missing_fact"
    # Quantities from adjacent clauses may belong to a different subject.
    # One validated calendar date is one value even when written with a month name.
    quantities = NUMBER.findall(CALENDAR.sub("0", sentence))
    if actual and (
        len(quantities) > 1 or re.search(r"\b(?:but|while|whereas)\b", sentence)
    ):
        return "review_required"
    process = event_process_pattern(q) if duration else None
    for text in texts:
        for other in sentences(text):
            if other != sentence and supports(other):
                # Only a full, single-process statement can be out of scope.
                # Mixed clauses, same-event quantities and negation still compete.
                if (
                    process
                    and process.fullmatch(other.strip())
                    and distinct_scope(other)
                ):
                    continue
                if distinct_scope(other) and not (
                    NUMBER.search(other)
                    or TIME.search(other)
                    or re.search(
                        r"\b(?:not|never|no|none|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b",
                        other,
                    )
                ):
                    continue
                if actor and named_actor(q, other) not in (None, actor):
                    return "conflicting_statements"
                # Numeric extraction alone conflates AM/PM and ignores weekdays.
                if (temporal or re.search(r"\bwhen\b", q)) and set(
                    TIME.findall(other)
                ) != set(TIME.findall(sentence)):
                    return "conflicting_values"
                if re.search(r"\bwhere\b", q) and terms(other) != terms(sentence):
                    return "conflicting_statements"
                if "fee" in anchors and set(MONEY.findall(other)) != set(
                    MONEY.findall(sentence)
                ):
                    return "conflicting_values"
                other_values = values(other)
                if (actual or other_values[0]) and (actual, measures) != other_values:
                    return "conflicting_values"
                if bool(re.search(r"\b(?:not|never|no)\b", other)) != bool(
                    re.search(r"\b(?:not|never|no)\b", sentence)
                ):
                    return "conflicting_statements"
    return "evidence_checked"


def review(question, result, rows):
    if result["status"] != "supported":
        return {**result, "verification": "no_selection"}
    state = check(question, result["answer"], (r[5] for r in rows))
    if state != "evidence_checked":
        return {
            "status": "abstained",
            "verification": state,
            "citations": [],
            "answer": ABSTAIN,
            "cached": False,
        }
    return {**result, "verification": state}
