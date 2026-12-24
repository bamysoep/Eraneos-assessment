from talk_to_data.db.base import Database
from talk_to_data.llm.base import LLMClient
from talk_to_data.models import Answer, QueryResult, QuestionAnalysis

FALLBACK = (
    "I can't answer that reliably from the context I have. "
    "Try asking me to query the data."
)


def explain_with_data(
    llm: LLMClient, question: str, sql: str, result: QueryResult
) -> Answer:
    """Step 3: explain real result rows (D20).

    Reject numbers that are not in the rows.
    """
    # TODO: llm call with prompts.explain_prompt(), then numbers_grounded() check.
    raise NotImplementedError


def answer_without_sql(
    llm: LLMClient, db: Database, analysis: QuestionAnalysis
) -> Answer:
    """Chit-chat and schema/definition questions (D20).

    An empty `grounded_in` means FALLBACK.
    """  # Replace with the actual method call for the LLM client
    # TODO: llm call with prompts.no_sql_answer_prompt().
    raise NotImplementedError


def numbers_grounded(answer: Answer, result: QueryResult) -> bool:
    """True if every number in the answer appears in the result rows."""
    raise NotImplementedError
