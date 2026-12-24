from datetime import datetime
from decimal import Decimal

import pytest

from talk_to_data.grounding import allowed_numbers, numbers_in, ungrounded_numbers


def test_numbers_in_handles_thousands_separators_and_decimals():
    assert numbers_in("96,478 orders, avg 4.09") == [Decimal("96478"), Decimal("4.09")]


@pytest.mark.parametrize(
    "text",
    [
        "The average score is 4.09.",
        "About 4.1 on average.",  # rounded to its own precision
        "That is 4 stars.",  # 4.09 rounds to 4
        "There were 96,478 delivered orders.",
        "In 2017 there were 43,000 orders.",  # 2017 from the question
    ],
)
def test_accepts_numbers_that_come_from_the_rows_or_question(text):
    allowed = allowed_numbers(
        [Decimal("4.0864"), 96478, 43000], "orders in 2017", "SELECT 1"
    )
    assert ungrounded_numbers(text, allowed) == []


@pytest.mark.parametrize(
    ("text", "bad"),
    [
        ("The average is 4.5.", ["4.5"]),
        ("There were 100,000 orders.", ["100000"]),
        ("96,478 orders and 12 sellers.", ["12"]),
    ],
)
def test_flags_numbers_that_appear_nowhere(text, bad):
    allowed = allowed_numbers([Decimal("4.0864"), 96478], "q")
    assert ungrounded_numbers(text, allowed) == bad


def test_digits_inside_dates_and_ids_are_allowed():
    allowed = allowed_numbers([datetime(2017, 10, 2).isoformat(), "ab12"])
    assert ungrounded_numbers("Ordered on 2017-10-02, id ab12", allowed) == []


def test_bools_none_and_nan_are_ignored():
    assert allowed_numbers([True, None, float("nan")]) == set()


def test_rounding_goes_the_right_way():
    allowed = allowed_numbers([Decimal("96.478")])
    assert ungrounded_numbers("About 96", allowed) == []
    assert ungrounded_numbers("About 97", allowed) == ["97"]
