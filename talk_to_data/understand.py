from talk_to_data import prompts
from talk_to_data.db.base import Database
from talk_to_data.llm.base import LLMClient
from talk_to_data.models import Message, QuestionAnalysis


def understand(
    llm: LLMClient, db: Database, question: str, history: list[Message]
) -> QuestionAnalysis:
    """Step 1: route the question and rewrite it as a standalone question."""
    system = prompts.understand_prompt(db.describe_schema())
    messages = [*history, Message(role="user", content=question)]
    return llm.complete(system, messages, QuestionAnalysis)
