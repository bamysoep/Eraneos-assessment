import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from talk_to_data.db.base import Dialect
from talk_to_data.models import QueryError

_READ_ROOTS = (exp.Select, exp.SetOperation)
_FORBIDDEN = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Copy,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Command,
    exp.Pragma,
    exp.Set,
    exp.Attach,
)


def validate_select(sql: str, dialect: Dialect) -> str:
    """Return `sql` if it is exactly one read-only query, else raise QueryError.

    Accepts SELECT (including WITH ... SELECT) and UNION/INTERSECT/EXCEPT of
    selects. Shared by every Database implementation (D9); it is the first of two
    layers, the engine's own read-only mode is the second.
    """
    try:
        statements = [s for s in sqlglot.parse(sql, read=dialect) if s is not None]
    except SqlglotError as e:
        raise QueryError(f"Syntax error: {e}") from e
    if len(statements) != 1:
        raise QueryError("Send exactly one SQL statement.")
    tree = statements[0]
    if not isinstance(tree, _READ_ROOTS) or tree.find(*_FORBIDDEN):
        raise QueryError("Only read-only SELECT queries are allowed.")
    return sql.strip().rstrip(";").strip()
