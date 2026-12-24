import threading
from pathlib import Path

import duckdb

from talk_to_data import config
from talk_to_data.db.base import Database, Dialect
from talk_to_data.db.validate import validate_select
from talk_to_data.models import QueryError, QueryResult

JOIN_HINTS = """\
Join keys:
- orders.customer_id = customers.customer_id
- order_items.order_id = orders.order_id
- order_payments.order_id = orders.order_id
- order_reviews.order_id = orders.order_id
- order_items.product_id = products.product_id
- order_items.seller_id = sellers.seller_id
- products.product_category_name =
  product_category_name_translation.product_category_name"""


class DuckDBDatabase(Database):
    """Database backed by a read-only DuckDB file (D1, D9, D10)."""

    dialect = Dialect.DUCKDB

    def __init__(self, path: Path = config.DB_PATH):
        self._connection = duckdb.connect(
            str(path), read_only=True, config={"enable_external_access": False}
        )
        # Second safety layer (after sqlglot): settings cannot be changed by SQL.
        self._connection.execute("SET lock_configuration = true")

    def describe_schema(self) -> str:
        tables = self._connection.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'main' ORDER BY table_name, ordinal_position"
        ).fetchall()
        lines: dict[str, list[str]] = {}
        for table, column, dtype in tables:
            lines.setdefault(table, []).append(f"{column} {dtype}")
        text = "\n".join(f"{t}({', '.join(cols)})" for t, cols in lines.items())
        return "\n\n".join(filter(None, [text, JOIN_HINTS, self._date_range()]))

    def run_select(self, sql: str, *, row_limit: int, timeout_s: float) -> QueryResult:
        sql = validate_select(sql, self.dialect)
        cursor = (
            self._connection.cursor()
        )  # one cursor per query: connections are not thread-safe
        timer = threading.Timer(timeout_s, cursor.interrupt)
        timer.start()
        try:
            cursor.execute(sql)
            rows = cursor.fetchmany(row_limit + 1)
            columns = [d[0] for d in cursor.description]
        except duckdb.InterruptException as e:
            raise QueryError(
                f"Query exceeded {timeout_s:g} s. Simplify it: add filters, "
                "avoid cross joins, aggregate earlier."
            ) from e
        except duckdb.Error as e:
            raise QueryError(str(e)) from e
        finally:
            timer.cancel()
            cursor.close()
        return QueryResult(
            columns=columns,
            rows=[list(r) for r in rows[:row_limit]],
            truncated=len(rows) > row_limit,
        )

    def _date_range(self) -> str:
        try:
            row = self._connection.execute(
                "SELECT min(order_purchase_timestamp), max(order_purchase_timestamp) "
                "FROM orders"
            ).fetchone()
        except duckdb.Error:
            return ""
        if row is None or row[0] is None:
            return ""
        return f"Orders were placed between {row[0]:%Y-%m-%d} and {row[1]:%Y-%m-%d}."
