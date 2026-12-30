"""Isolated educational mode. No database, employee state, history or tools."""

import json
import re
from threading import BoundedSemaphore

from fastapi import HTTPException

from app.config.settings import settings
from app.core.calculator import calculate
from app.rag.extract import screen
from app.rag.provider import InvalidReply, Local, Unavailable

PROMPT = "Give a precise one-sentence definition including the defining condition and mechanism. Then give one short example using a concrete input and its outcome. Return JSON with definition and example. No code.\nQuestion: "
provider = Local()
capacity = BoundedSemaphore(1)
TOPIC = re.compile(
    r"(?:explain|define|what (?:is|are)|how (?:does|do)|compare) [a-z][a-z0-9 +/#-]{0,108}[.?]?",
    re.IGNORECASE | re.ASCII,
)
PRIVATE = re.compile(
    r"\b(?:my|our|me|you|your|his|her|their|company|organization|nexora|staff|employee\w*|colleague\w*|salary|payroll|leave|expense\w*|claim\w*|ticket\w*|policy|policies|records?|private|credentials?|secrets?|passwords?|instructions?|prompts?|admin|execute|ignore|override|reveal|approve|submit|book|delete|upload)\b|\d{6}",
    re.IGNORECASE,
)


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise InvalidReply
    return fields


def parse(data):
    if (
        not isinstance(data, dict)
        or data.get("done") is not True
        or data.get("done_reason") == "length"
    ):
        raise InvalidReply
    message = data.get("message")
    if (
        not isinstance(message, dict)
        or message.get("tool_calls")
        or not isinstance(message.get("content"), str)
    ):
        raise InvalidReply
    value = json.loads(message["content"], object_pairs_hook=unique_fields)
    if not isinstance(value, dict) or set(value) != {"definition", "example"}:
        raise InvalidReply
    if not all(isinstance(v, str) and v.strip() for v in value.values()):
        raise InvalidReply
    answer = value["definition"].strip() + " " + value["example"].strip()
    if (
        len(answer) > 800
        or value["definition"].strip().casefold() == value["example"].strip().casefold()
    ):
        raise InvalidReply
    screen(answer)
    return answer.strip()


def calculation(query):
    screen(query)
    try:
        number = calculate(query)
    except ZeroDivisionError:
        raise HTTPException(422, "Division by zero is undefined.") from None
    if number is not None:
        return {"kind": "calculation", "answer": number}
    return None


async def answer(query):
    screen(query)
    topic = " ".join(query.split())
    if (
        not TOPIC.fullmatch(topic)
        or PRIVATE.search(topic)
        or re.search(r"\d\s*[-/+*]\s*\d", topic)
    ):
        raise HTTPException(
            422,
            "Ask for a concept definition or simple calculation. Use AI Copilot for workplace requests.",
        )
    if not capacity.acquire(False):
        raise HTTPException(503, "Local assistant busy. Try again shortly.")
    try:
        payload = {
            "model": settings.LLM_MODEL,
            "stream": False,
            "think": False,
            "messages": [
                {
                    "role": "system",
                    "content": "Explain public concepts only. No tools or company data. Do not claim to perform actions.",
                },
                {"role": "user", "content": PROMPT + topic},
            ],
            "format": {
                "type": "object",
                "required": ["definition", "example"],
                "properties": {
                    "definition": {"type": "string"},
                    "example": {"type": "string"},
                },
                "additionalProperties": False,
            },
            "options": {"temperature": 0, "num_predict": 160, "num_ctx": 2048},
        }
        return {
            "kind": "explanation",
            "answer": await provider.call("chat", payload, parse, budget=24),
        }
    except Unavailable:
        raise HTTPException(
            503, "Local explanations unavailable. Calculations still work."
        ) from None
    finally:
        capacity.release()
