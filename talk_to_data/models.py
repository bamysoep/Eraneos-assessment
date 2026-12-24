"""Pydantic contracts for the LLM steps, plus plain data types shared across modules."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Verdict(StrEnum):
    ANSWERABLE_WITH_SQL = "answerable_with_sql"
    ANSWERABLE_WITHOUT_SQL = "answerable_without_sql"
    NEEDS_CLARIFICATION = "needs_clarification"
    OUT_OF_SCOPE = "out_of_scope"


Source = Literal["schema", "data_notes", "app_capabilities", "query_result"]


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class QuestionAnalysis(BaseModel):
    """Step 1 output."""

    verdict: Verdict
    standalone_question: str = Field(
        description="Question rewritten without chat history"
    )
    clarifying_question: str | None = None
    refusal: str | None = Field(
        default=None, description="Shown to the user when out of scope"
    )
    assumptions: list[str] = []


class SqlQuery(BaseModel):
    """Step 2 output."""

    sql: str
    rationale: str


class Answer(BaseModel):
    """Step 3 output (also used for answers without SQL)."""

    text: str
    assumptions: list[str] = []
    caveats: list[str] = []
    grounded_in: list[Source] = Field(description="Where the claims come from")


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool = False


class QueryError(Exception):
    """Failed query. The message is safe to feed back to the LLM for a retry."""


class LLMError(Exception):
    """The model call failed or returned unusable output (API error, invalid schema).

    Raised by LLMClient implementations so the pipeline never sees SDK exceptions.
    """


class Hit(BaseModel):
    id: str
    score: float


@dataclass
class PipelineResult:
    verdict: Verdict
    message: str
    answer: Answer | None = None
    sql: str | None = None
    result: QueryResult | None = None
    failed: bool = False
