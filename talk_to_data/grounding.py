"""Check that numbers in an answer come from a known source (D20).

Pure functions, no LLM: the answer may only state numbers that appear in the query
rows (or in the text we gave the model), after allowing for rounding.
"""

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def numbers_in(text: str) -> list[Decimal]:
    return [_to_decimal(token) for token in NUMBER.findall(text)]


def _to_decimal(token: str) -> Decimal:
    return Decimal(token.replace(",", ""))


def allowed_numbers(values: Iterable[Any], *texts: str) -> set[Decimal]:
    """Numbers a grounded answer may use: numeric cells, digits inside any cell
    (dates, ids) and digits in the extra texts (question, SQL, schema, ...)."""
    allowed: set[Decimal] = set()
    for value in values:
        allowed.update(_numbers_from_value(value))
    for text in texts:
        allowed.update(numbers_in(text))
    return allowed


def _numbers_from_value(value: Any) -> list[Decimal]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, int | float | Decimal):
        number = Decimal(str(value))
        return [number] if number.is_finite() else []  # skip nan, inf
    return numbers_in(str(value))


def matches(number: Decimal, allowed: set[Decimal]) -> bool:
    """True if `number` equals an allowed number rounded to its own precision."""
    exponent = number.as_tuple().exponent
    places = max(0, -exponent) if isinstance(exponent, int) else 0
    unit = Decimal(1).scaleb(-places)
    return any(a.quantize(unit, rounding=ROUND_HALF_UP) == number for a in allowed)


def ungrounded_numbers(text: str, allowed: set[Decimal]) -> list[str]:
    """Numbers written in `text` that match nothing in `allowed`."""
    return [str(n) for n in numbers_in(text) if not matches(n, allowed)]
