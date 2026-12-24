def validate_select(sql: str, dialect: str) -> str:
    """Return `sql` if it is exactly one SELECT (or WITH ... SELECT).

    Otherwise raise QueryError.

    Shared by every Database implementation (D9).
    """
    # TODO: sqlglot.parse(sql, read=dialect); reject multiple statements
    # and non-SELECT roots.
    raise NotImplementedError
