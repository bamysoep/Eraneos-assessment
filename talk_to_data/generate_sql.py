from talk_to_data import prompts
from talk_to_data.db.base import Database
from talk_to_data.llm.base import LLMClient
from talk_to_data.models import Message, SqlQuery


def generate_sql(
    llm: LLMClient,
    db: Database,
    question: str,
    previous_sql: str | None = None,
    error: str | None = None,
) -> SqlQuery:
    """Step 2: write SQL; on retry, include the failed SQL and its error."""
    system = prompts.sql_prompt(db.describe_schema(), previous_sql, error)
    return llm.complete(system, [Message(role="user", content=question)], SqlQuery)
