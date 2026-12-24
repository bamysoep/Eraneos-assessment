import json
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from talk_to_data import config, prompts
from talk_to_data.db.base import Database
from talk_to_data.grounding import allowed_numbers, ungrounded_numbers
from talk_to_data.llm.base import LLMClient
from talk_to_data.models import Answer, Message, QueryResult, QuestionAnalysis

logger = logging.getLogger(__name__)

FALLBACK = (
    "I can't answer that reliably from the context I have. "
    "Try asking me to query the data."
)
UNVERIFIED = (
    "I couldn't verify the figures in my summary against the query result, "
    "so please check the table below."
)


def to_json_value(value: Any) -> Any:
    """The single place result values are formatted for an LLM or a check (D23)."""
    if isinstance(value, Decimal | float):
        return round(float(value), 2)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if value is None or isinstance(value, bool | int | str):
        return value
    return str(value)


def rows_for_prompt(result: QueryResult) -> tuple[list[list[Any]], bool]:
    """Converted rows, limited to what the explain step needs, and a truncated flag."""
    limit = config.RESULT_ROWS_FOR_EXPLAIN
    rows = [[to_json_value(v) for v in row] for row in result.rows[:limit]]
    return rows, result.truncated or len(result.rows) > limit


def explain_with_data(
    llm: LLMClient, question: str, sql: str, result: QueryResult
) -> Answer:
    """Step 3: explain real result rows; figures must come from the rows (D20).

    An answer with unverifiable numbers is regenerated once, then replaced by a
    message pointing at the table.
    """
    rows, truncated = rows_for_prompt(result)
    payload = json.dumps({"columns": result.columns, "rows": rows}, default=str)
    message = prompts.explain_input(question, sql, payload, truncated)
    allowed = allowed_numbers(
        [v for row in rows for v in row], question, sql, str(len(result.rows))
    )
    messages = [Message(role="user", content=message)]
    for attempt in range(1, 3):
        answer = llm.complete(prompts.explain_prompt(), messages, Answer)
        bad = ungrounded_numbers(answer.text, allowed)
        if not bad:
            return answer
        logger.warning("explain attempt %d: numbers not in the data: %s", attempt, bad)
        messages = [*messages, *_correction(answer, bad)]
    logger.warning("explain gave up; showing the unverified-figures message")
    return Answer(text=UNVERIFIED, grounded_in=["query_result"])


def _correction(answer: Answer, bad: list[str]) -> list[Message]:
    return [
        Message(role="assistant", content=answer.text),
        Message(role="user", content=prompts.explain_correction(bad)),
    ]


def answer_without_sql(
    llm: LLMClient, db: Database, analysis: QuestionAnalysis
) -> Answer:
    """Chit-chat and schema/definition questions (D20).

    The answer must cite its source, must not claim to come from a query, and may
    only use numbers that appear in the context we gave the model.
    """
    schema = db.describe_schema()
    system = prompts.no_sql_answer_prompt(schema)
    question = analysis.standalone_question
    answer = llm.complete(system, [Message(role="user", content=question)], Answer)
    context = [schema, prompts.data_notes(), prompts.APP_CAPABILITIES, question]
    if not _grounded_without_sql(answer, allowed_numbers([], *context)):
        logger.warning("no-SQL answer was not grounded; using the fallback")
        return Answer(text=FALLBACK, grounded_in=["app_capabilities"])
    return answer


def _grounded_without_sql(answer: Answer, allowed: set[Decimal]) -> bool:
    if not answer.grounded_in or "query_result" in answer.grounded_in:
        return False
    return not ungrounded_numbers(answer.text, allowed)
