"""Answer strategies: one per verdict (strategy pattern).

The pipeline picks the strategy for the analysis verdict; each strategy knows how
to turn a QuestionAnalysis into a PipelineResult.
"""

import logging
import time
from abc import ABC, abstractmethod

from talk_to_data import config
from talk_to_data.db.base import Database
from talk_to_data.explain import answer_without_sql, explain_with_data
from talk_to_data.generate_sql import generate_sql
from talk_to_data.llm.base import LLMClient
from talk_to_data.models import (
    PipelineResult,
    QueryError,
    QueryResult,
    QuestionAnalysis,
    Verdict,
)

logger = logging.getLogger(__name__)

SQL_FAILED = "I couldn't get a working query for that question. Try rephrasing it."


class AnswerStrategy(ABC):
    """Each verdict needs different handling (run SQL, ask back, refuse, answer
    directly). One class per verdict keeps them separate and lets the pipeline
    dispatch without branching. Implementations must never run SQL or state data
    facts unless their verdict allows it, and must always return a PipelineResult."""

    @abstractmethod
    def handle(self, analysis: QuestionAnalysis) -> PipelineResult: ...


class ClarifyStrategy(AnswerStrategy):
    def handle(self, analysis: QuestionAnalysis) -> PipelineResult:
        return PipelineResult(analysis.verdict, analysis.clarifying_question or "")


class RefuseStrategy(AnswerStrategy):
    def handle(self, analysis: QuestionAnalysis) -> PipelineResult:
        return PipelineResult(analysis.verdict, analysis.refusal or "")


class NoSqlStrategy(AnswerStrategy):
    def __init__(self, llm: LLMClient, db: Database):
        self._llm = llm
        self._db = db

    def handle(self, analysis: QuestionAnalysis) -> PipelineResult:
        answer = answer_without_sql(self._llm, self._db, analysis)
        return PipelineResult(analysis.verdict, answer.text, answer)


class SqlStrategy(AnswerStrategy):
    """Generate SQL, run it with bounded retries, explain the rows."""

    def __init__(self, llm: LLMClient, db: Database):
        self._llm = llm
        self._db = db

    def handle(self, analysis: QuestionAnalysis) -> PipelineResult:
        question = analysis.standalone_question
        sql, result = self._run_with_retries(question)
        if result is None:
            return PipelineResult(analysis.verdict, SQL_FAILED, sql=sql, failed=True)
        answer = explain_with_data(self._llm, question, sql, result)
        return PipelineResult(analysis.verdict, answer.text, answer, sql, result)

    def _run_with_retries(self, question: str) -> tuple[str, QueryResult | None]:
        sql, error = None, None
        for attempt in range(1, config.MAX_SQL_RETRIES + 2):
            previous = sql
            sql = generate_sql(self._llm, self._db, question, previous, error).sql
            logger.info("sql attempt %d: %s", attempt, " ".join(sql.split()))
            started = time.monotonic()
            try:
                result = self._db.run_select(
                    sql, row_limit=config.ROW_LIMIT, timeout_s=config.QUERY_TIMEOUT_S
                )
            except QueryError as e:
                logger.warning("sql attempt %d failed: %s", attempt, e)
                error = str(e)
            else:
                logger.info(
                    "query ok in %.2fs: %d rows, truncated=%s",
                    time.monotonic() - started,
                    len(result.rows),
                    result.truncated,
                )
                return sql, result
        logger.warning("giving up on SQL after %d attempts", config.MAX_SQL_RETRIES + 1)
        return sql or "", None


def default_strategies(llm: LLMClient, db: Database) -> dict[Verdict, AnswerStrategy]:
    return {
        Verdict.ANSWERABLE_WITH_SQL: SqlStrategy(llm, db),
        Verdict.ANSWERABLE_WITHOUT_SQL: NoSqlStrategy(llm, db),
        Verdict.NEEDS_CLARIFICATION: ClarifyStrategy(),
        Verdict.OUT_OF_SCOPE: RefuseStrategy(),
    }
