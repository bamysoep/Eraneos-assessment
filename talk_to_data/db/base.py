from abc import ABC, abstractmethod
from enum import StrEnum

from talk_to_data.models import QueryResult


class Dialect(StrEnum):
    """SQL dialects we support. Each value must be a sqlglot dialect name, so a
    typo is caught by a test instead of at the first query."""

    DUCKDB = "duckdb"


class Database(ABC):
    """SQL engines differ in dialect, safety controls and timeout mechanisms. This
    interface lets the pipeline run model-written SQL on any engine through config.
    Implementations must be read-only, enforce the row limit and timeout themselves,
    and report every failure as QueryError with a message safe to show the LLM."""

    dialect: Dialect
    """Subclasses set it as a class attribute, e.g. `dialect = Dialect.DUCKDB`."""

    @abstractmethod
    def describe_schema(self) -> str:
        """Tables, columns, types, join hints and date range, as prompt text."""

    @abstractmethod
    def run_select(self, sql: str, *, row_limit: int, timeout_s: float) -> QueryResult:
        """Run one read-only query. Raise QueryError on syntax error or timeout."""
