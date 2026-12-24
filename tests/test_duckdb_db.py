import duckdb
import pytest

from talk_to_data.db.duckdb_db import DuckDBDatabase
from talk_to_data.models import QueryError


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.duckdb"
    con = duckdb.connect(str(path))
    con.execute(
        "CREATE TABLE orders(order_id VARCHAR, order_purchase_timestamp TIMESTAMP)"
    )
    con.execute(
        "INSERT INTO orders VALUES ('a', '2017-01-02 10:00:00'), "
        "('b', '2018-03-04 11:00:00')"
    )
    con.close()
    return DuckDBDatabase(path)


def run(db, sql, row_limit=100, timeout_s=5.0):
    return db.run_select(sql, row_limit=row_limit, timeout_s=timeout_s)


def test_returns_columns_and_rows(db):
    result = run(db, "SELECT order_id FROM orders ORDER BY order_id")
    assert result.columns == ["order_id"]
    assert result.rows == [["a"], ["b"]]
    assert not result.truncated


def test_row_limit_truncates(db):
    result = run(db, "SELECT * FROM orders", row_limit=1)
    assert len(result.rows) == 1
    assert result.truncated


@pytest.mark.parametrize(
    "sql", ["SELECT nope FROM orders", "SELECT * FROM missing", "SELEC 1"]
)
def test_sql_errors_become_query_errors(db, sql):
    with pytest.raises(QueryError):
        run(db, sql)


def test_timeout_interrupts_and_says_how_to_fix(db):
    with pytest.raises(QueryError, match="exceeded.*Simplify"):
        run(db, "SELECT count(*) FROM range(100000000000)", timeout_s=0.3)
    assert run(db, "SELECT 1").rows == [[1]]  # database still usable afterwards


def test_files_cannot_be_read_even_if_validation_misses_them(db):
    with pytest.raises(QueryError):
        run(db, "SELECT * FROM read_csv('/etc/passwd')")


def test_database_is_read_only(db):
    with pytest.raises(QueryError):
        run(db, "DROP TABLE orders")
    assert run(db, "SELECT count(*) FROM orders").rows == [[2]]


def test_settings_cannot_be_changed_by_sql(db):
    with pytest.raises(duckdb.Error):
        db._connection.execute("SET enable_external_access = true")


def test_describe_schema_lists_columns_joins_and_date_range(db):
    text = db.describe_schema()
    assert "orders(order_id VARCHAR, order_purchase_timestamp TIMESTAMP)" in text
    assert "orders.customer_id = customers.customer_id" in text
    assert "2017-01-02 and 2018-03-04" in text
