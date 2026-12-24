import re

import pytest

from talk_to_data import prompts
from talk_to_data.models import Verdict

SCHEMA = "orders(order_id VARCHAR)"


def test_understand_prompt_defines_every_verdict_and_standalone_rewrite():
    text = prompts.understand_prompt(SCHEMA)
    for verdict in Verdict:
        assert f"`{verdict}`" in text
    assert "standalone_question" in text
    assert SCHEMA in text
    assert prompts.data_notes() in text


def test_understand_prompt_biases_quantities_towards_sql():
    assert "how many orders are there" in prompts.understand_prompt(SCHEMA)


def test_sql_prompt_has_rules_schema_and_notes():
    text = prompts.sql_prompt(SCHEMA)
    assert SCHEMA in text
    assert prompts.data_notes() in text
    assert "DuckDB" in text
    assert "Previous attempt" not in text


def test_sql_prompt_includes_failed_sql_and_error_on_retry():
    text = prompts.sql_prompt(SCHEMA, "SELECT bad", "Query exceeded 10 s")
    assert "SELECT bad" in text
    assert "Query exceeded 10 s" in text
    assert "timeout" in text


def test_sql_prompt_ignores_error_without_previous_sql():
    assert "Previous attempt" not in prompts.sql_prompt(SCHEMA, None, "oops")


def test_explain_input_marks_truncation():
    assert "truncated" in prompts.explain_input("q", "SELECT 1", "[[1]]", True)
    assert "truncated" not in prompts.explain_input("q", "SELECT 1", "[[1]]", False)


@pytest.mark.parametrize(
    "text",
    [prompts.explain_prompt(), prompts.no_sql_answer_prompt(SCHEMA)],
)
def test_answering_prompts_carry_the_grounding_rules_once(text):
    assert text.count(prompts.GROUNDING_RULES) == 1


def test_no_sql_prompt_is_grounded_in_schema_and_forbids_guessing_numbers():
    text = prompts.no_sql_answer_prompt(SCHEMA)
    assert SCHEMA in text
    assert "do not guess" in text


@pytest.mark.parametrize(
    "text",
    [
        prompts.understand_prompt(SCHEMA),
        prompts.sql_prompt(SCHEMA),
        prompts.no_sql_answer_prompt(SCHEMA),
    ],
)
def test_prompts_treat_the_question_as_untrusted(text):
    assert prompts.UNTRUSTED_INPUT in text


def test_no_prompt_has_unresolved_placeholders():
    texts = [
        prompts.understand_prompt(SCHEMA),
        prompts.sql_prompt(SCHEMA, "x", "y"),
        prompts.explain_prompt(),
        prompts.no_sql_answer_prompt(SCHEMA),
    ]
    for text in texts:
        assert "TODO" not in text
        assert not re.search(r"\{[a-z_]+\}", text)
