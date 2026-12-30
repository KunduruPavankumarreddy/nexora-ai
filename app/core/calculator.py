"""Exact, bounded arithmetic for explicit requests. Never evaluates user code."""
import re
from fractions import Fraction
from statistics import median

NUMBER = r"[+-]?[0-9]{1,12}(?:\.[0-9]{1,8})?"
LIST = rf"{NUMBER}(?:(?:,\s*(?:and\s+)?|\s+and\s+){NUMBER}){{1,63}}"


def calculate(query):
    text = " ".join(query.lower().split())
    if len(text) > 1500 or re.search(r"[0-9],[0-9]{3}(?![0-9])", text):
        return None
    text = re.sub(r"\. print only the result in python\.?$", "", text)
    text = re.sub(r"^(?:please )?(?:calculate|compute|what is) ", "", text)
    text = text.removesuffix("?").removesuffix(".")
    match = re.fullmatch(rf"(?:the )?(average|mean|median|sum) of ({LIST})", text)
    if match:
        op, values = match.groups()
        xs = [Fraction(v) for v in re.findall(NUMBER, values)]
        if op == "median":
            result = median(xs)
        elif op == "sum":
            result = sum(xs)
        else:
            result = sum(xs) / len(xs)
    else:
        match = re.fullmatch(rf"({NUMBER}) *(times|multiplied by|divided by|plus|minus|% of|[+*/-]) *({NUMBER})", text)
        if not match:
            return None
        left, op, right = match.groups()
        a, b = Fraction(left), Fraction(right)
        if op in ("divided by", "/"):
            if not b:
                raise ZeroDivisionError("Division by zero")
            result = a / b
        elif op in ("plus", "+"):
            result = a + b
        elif op in ("minus", "-"):
            result = a - b
        else:
            result = a * b / (100 if op == "% of" else 1)
    # Preserve the exact result for non-terminating decimals.
    from decimal import Decimal, localcontext
    with localcontext() as ctx:
        ctx.prec = 60
        number = Decimal(result.numerator) / Decimal(result.denominator)
        return format(number, "f") if Fraction(number) == result else str(result)
