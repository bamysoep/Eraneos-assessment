import logging

import pytest

from talk_to_data import config
from talk_to_data.llm.fake import FakeLLMClient
from talk_to_data.logging_setup import configure_logging
from talk_to_data.models import (
    Answer,
    QueryError,
    QueryResult,
    QuestionAnalysis,
    SqlQuery,
    Verdict,
)
from talk_to_data.pipeline import Pipeline
from tests.test_pipeline import StubDatabase


@pytest.fixture
def clean_logger():
    log = logging.getLogger("talk_to_data")
    yield log
    log.handlers.clear()
    log.propagate = True
    log.setLevel(logging.NOTSET)


def test_configure_logging_is_idempotent(clean_logger):
    configure_logging()
    configure_logging()
    assert len(clean_logger.handlers) == 1


class FailingOnceDatabase(StubDatabase):
    def __init__(self):
        self.calls = 0

    def run_select(self, sql: str, *, row_limit: int, timeout_s: float) -> QueryResult:
        self.calls += 1
        if self.calls == 1:
            raise QueryError("no such column")
        return QueryResult(columns=["n"], rows=[[1]])


def test_a_sql_question_logs_each_step(caplog):
    analysis = QuestionAnalysis(
        verdict=Verdict.ANSWERABLE_WITH_SQL, standalone_question="how many orders?"
    )
    llm = FakeLLMClient(
        [
            analysis,
            SqlQuery(sql="SELECT bad", rationale="r"),
            SqlQuery(sql="SELECT 1  AS n", rationale="r"),
            Answer(text="There is 1 order.", grounded_in=["query_result"]),
        ]
    )
    with caplog.at_level(logging.INFO, logger="talk_to_data"):
        Pipeline(llm, FailingOnceDatabase()).ask("how many orders?")
    text = caplog.text
    assert "question: how many orders?" in text
    assert "verdict=answerable_with_sql" in text
    assert "sql attempt 1 failed: no such column" in text
    assert "sql attempt 2: SELECT 1 AS n" in text  # whitespace collapsed
    assert "standalone=how many orders?" in text
    assert "query ok in" in text
    assert "1 rows, truncated=False" in text
    assert "answered in" in text
    assert "failed=False" in text


class AlwaysFailingDatabase(StubDatabase):
    def run_select(self, sql: str, *, row_limit: int, timeout_s: float) -> QueryResult:
        raise QueryError("boom")


def test_running_out_of_sql_retries_is_logged(caplog):
    analysis = QuestionAnalysis(
        verdict=Verdict.ANSWERABLE_WITH_SQL, standalone_question="q"
    )
    attempts = config.MAX_SQL_RETRIES + 1
    llm = FakeLLMClient(
        [analysis, *[SqlQuery(sql="SELECT 1", rationale="r")] * attempts]
    )
    with caplog.at_level(logging.INFO, logger="talk_to_data"):
        result = Pipeline(llm, AlwaysFailingDatabase()).ask("q")
    assert result.failed
    assert f"giving up on SQL after {attempts} attempts" in caplog.text
    assert "failed=True" in caplog.text
