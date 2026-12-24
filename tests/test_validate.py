import pytest
import sqlglot

from talk_to_data.db.base import Dialect
from talk_to_data.db.validate import validate_select
from talk_to_data.models import QueryError


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "SELECT 1;",
        "WITH a AS (SELECT 1 AS x) SELECT * FROM a",
        "SELECT 1 UNION SELECT 2",
        # Allowed here; the engine blocks file access (see test_duckdb_db).
        "SELECT * FROM read_csv('x.csv')",
    ],
)
def test_accepts_read_queries(sql):
    assert validate_select(sql, Dialect.DUCKDB)


@pytest.mark.parametrize(
    "sql",
    [
        "",
        " ; ",
        "DROP TABLE orders",
        "DELETE FROM orders",
        "INSERT INTO orders VALUES (1)",
        "COPY orders TO 'out.csv'",
        "ATTACH 'other.db'",
        "PRAGMA version",
        "SET enable_external_access = true",
        "SELECT 1; DROP TABLE orders",
        "SELECT 1; SELECT 2",
        "SELEC 1",
    ],
)
def test_rejects_everything_else(sql):
    with pytest.raises(QueryError):
        validate_select(sql, Dialect.DUCKDB)


def test_strips_trailing_semicolon():
    assert validate_select("SELECT 1;  ", Dialect.DUCKDB) == "SELECT 1"


def test_every_dialect_is_known_to_sqlglot():
    assert {d.value for d in Dialect} <= set(sqlglot.Dialect.classes)
