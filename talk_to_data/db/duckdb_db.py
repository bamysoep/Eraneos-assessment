from pathlib import Path

import duckdb

from talk_to_data import config
from talk_to_data.db.base import Database
from talk_to_data.models import QueryResult


class DuckDBDatabase(Database):
    """Database backed by a read-only DuckDB file (D1, D9, D10)."""

    dialect = "duckdb"

    def __init__(self, path: Path = config.DB_PATH):
        self._con = duckdb.connect(
            str(path), read_only=True, config={"enable_external_access": False}
        )

    def describe_schema(self) -> str:
        # TODO: information_schema columns + min/max order date + join keys.
        raise NotImplementedError

    def run_select(self, sql: str, *, row_limit: int, timeout_s: float) -> QueryResult:
        # TODO: validate_select, cursor per query, row limit,
        # worker thread + interrupt() for the timeout.
        raise NotImplementedError
