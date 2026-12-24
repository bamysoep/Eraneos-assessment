from datetime import datetime
from decimal import Decimal

from talk_to_data import config
from talk_to_data.explain import (
    FALLBACK,
    UNVERIFIED,
    answer_without_sql,
    explain_with_data,
    rows_for_prompt,
    to_json_value,
)
from talk_to_data.llm.fake import FakeLLMClient
from talk_to_data.models import Answer, QueryResult, QuestionAnalysis, Verdict
from tests.test_pipeline import StubDatabase

RESULT = QueryResult(columns=["avg"], rows=[[Decimal("4.0864")]])


def answer(text, grounded=("query_result",)):
    return Answer(text=text, grounded_in=list(grounded))


def test_to_json_value_converts_each_type_once():
    assert to_json_value(Decimal("58.904")) == 58.9
    assert to_json_value(4.0864) == 4.09
    assert to_json_value(datetime(2017, 10, 2, 10, 56)) == "2017-10-02T10:56:00"
    assert to_json_value(None) is None
    assert to_json_value(3) == 3
    assert to_json_value(b"x") == "b'x'"


def test_rows_for_prompt_limits_rows_and_flags_truncation():
    rows = [[i] for i in range(config.RESULT_ROWS_FOR_EXPLAIN + 5)]
    converted, truncated = rows_for_prompt(QueryResult(columns=["n"], rows=rows))
    assert len(converted) == config.RESULT_ROWS_FOR_EXPLAIN
    assert truncated


def test_explain_returns_a_grounded_answer_in_one_call():
    llm = FakeLLMClient([answer("The average review score is 4.09.")])
    result = explain_with_data(llm, "avg score?", "SELECT 1", RESULT)
    assert result.text == "The average review score is 4.09."
    assert len(llm.calls) == 1
    assert "4.09" in llm.calls[0][1][0].content  # converted rows reach the prompt


def test_explain_regenerates_once_when_numbers_are_not_in_the_rows():
    llm = FakeLLMClient([answer("The average is 4.5."), answer("The average is 4.09.")])
    result = explain_with_data(llm, "avg score?", "SELECT 1", RESULT)
    assert result.text == "The average is 4.09."
    retry_messages = llm.calls[1][1]
    assert "4.5" in retry_messages[-1].content


def test_explain_falls_back_to_the_table_if_numbers_stay_unverified():
    llm = FakeLLMClient([answer("It is 4.5."), answer("It is 4.6.")])
    result = explain_with_data(llm, "avg score?", "SELECT 1", RESULT)
    assert result.text == UNVERIFIED
    assert len(llm.calls) == 2


ANALYSIS = QuestionAnalysis(
    verdict=Verdict.ANSWERABLE_WITHOUT_SQL, standalone_question="what tables exist?"
)


def run_no_sql(reply):
    return answer_without_sql(FakeLLMClient([reply]), StubDatabase(), ANALYSIS)


def test_no_sql_answer_with_a_source_is_returned():
    reply = answer("I have an orders table.", ["schema"])
    assert run_no_sql(reply) == reply


def test_no_sql_answer_without_a_source_becomes_the_fallback():
    assert run_no_sql(answer("Hello!", [])).text == FALLBACK


def test_no_sql_answer_claiming_a_query_becomes_the_fallback():
    reply = answer("We have orders.", ["schema", "query_result"])
    assert run_no_sql(reply).text == FALLBACK


def test_no_sql_answer_with_an_invented_number_becomes_the_fallback():
    reply = answer("There are about 100,000 orders.", ["schema"])
    assert run_no_sql(reply).text == FALLBACK


def test_no_sql_answer_may_use_numbers_from_the_notes():
    reply = answer("Review scores run from 1 to 5.", ["data_notes"])
    assert run_no_sql(reply) == reply
