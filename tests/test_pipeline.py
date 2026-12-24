from talk_to_data import config
from talk_to_data.db.base import Database, Dialect
from talk_to_data.llm.base import LLMClient
from talk_to_data.llm.fake import FakeLLMClient
from talk_to_data.models import (
    LLMError,
    QueryError,
    QueryResult,
    QuestionAnalysis,
    SqlQuery,
    Verdict,
)
from talk_to_data.pipeline import LLM_FAILED, UNEXPECTED, Pipeline


class StubDatabase(Database):
    dialect = Dialect.DUCKDB

    def describe_schema(self) -> str:
        return "orders(order_id, ...)"

    def run_select(self, sql: str, *, row_limit: int, timeout_s: float) -> QueryResult:
        return QueryResult(columns=["n"], rows=[[1]])


def test_clarification_skips_sql():
    analysis = QuestionAnalysis(
        verdict=Verdict.NEEDS_CLARIFICATION,
        standalone_question="sales last month",
        clarifying_question="Which period do you mean?",
    )
    llm = FakeLLMClient([analysis])
    result = Pipeline(llm, StubDatabase()).ask("last month sales")
    assert result.message == "Which period do you mean?"
    assert result.sql is None
    assert len(llm.calls) == 1


class FailingLLM(LLMClient):
    def __init__(self, error: Exception):
        self._error = error

    def complete(self, system, messages, schema):
        raise self._error


def test_llm_error_becomes_failed_result():
    result = Pipeline(FailingLLM(LLMError("api down")), StubDatabase()).ask("hi")
    assert result.failed
    assert result.message == LLM_FAILED


def test_unexpected_error_is_generic_and_does_not_leak():
    result = Pipeline(FailingLLM(RuntimeError("secret key abc")), StubDatabase()).ask(
        "hi"
    )
    assert result.failed
    assert result.message == UNEXPECTED


def test_sql_retries_are_bounded_then_fail_gracefully():
    class AlwaysFailing(StubDatabase):
        calls = 0

        def run_select(self, sql, *, row_limit, timeout_s):
            AlwaysFailing.calls += 1
            raise QueryError("query exceeded 10 s")

    analysis = QuestionAnalysis(
        verdict=Verdict.ANSWERABLE_WITH_SQL, standalone_question="q"
    )
    sqls = [SqlQuery(sql="SELECT 1", rationale="r")] * (config.MAX_SQL_RETRIES + 1)
    result = Pipeline(FakeLLMClient([analysis, *sqls]), AlwaysFailing()).ask("q")
    assert result.failed
    assert AlwaysFailing.calls == config.MAX_SQL_RETRIES + 1
