"""Guardrail for LLM-generated SQL.

Layer 1 of 3 (the others are the read-only database role and a READ ONLY
transaction with a timeout). A query passes only if it parses as exactly one
SELECT statement that reads from the dw or bi schemas, calls no dangerous
functions and returns a bounded number of rows.
"""
from __future__ import annotations

import sqlglot
from sqlglot import exp

ALLOWED_SCHEMAS = {"dw", "bi"}
MAX_ROWS = 500
BLOCKED_FUNCTIONS = {
    "pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file", "lo_import",
    "lo_export", "dblink", "dblink_exec", "set_config", "pg_terminate_backend", "pg_cancel_backend",
    "pg_reload_conf", "current_setting", "query_to_xml", "pg_execute_server_program",
}
BLOCKED_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter, exp.Command,
    exp.Copy, exp.Grant, exp.TruncateTable, exp.Into, exp.Set, exp.Transaction, exp.Commit, exp.Rollback,
)


class SQLGuardError(ValueError):
    """Raised when a query is not allowed. The message is shown to the LLM so it can fix the query."""


def validate(sql: str, max_rows: int = MAX_ROWS) -> str:
    sql = (sql or "").strip().rstrip(";").strip()
    if not sql:
        raise SQLGuardError("Empty query.")
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise SQLGuardError(f"Could not parse the SQL: {str(e).splitlines()[0]}") from e
    if len(statements) != 1:
        raise SQLGuardError("Send exactly one SQL statement.")
    tree = statements[0]

    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise SQLGuardError("Only SELECT queries are allowed (WITH ... SELECT is fine).")
    for node in tree.walk():
        if isinstance(node, BLOCKED_NODES):
            raise SQLGuardError(f"{type(node).__name__} is not allowed; the assistant is read-only.")
        if isinstance(node, (exp.Anonymous, exp.Func)):
            name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if name in BLOCKED_FUNCTIONS:
                raise SQLGuardError(f"Function {name}() is not allowed.")
        if isinstance(node, exp.Lock):
            raise SQLGuardError("Row locks (FOR UPDATE / FOR SHARE) are not allowed.")

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        schema = (table.db or "").lower()
        if not schema and name in cte_names:
            continue
        if schema not in ALLOWED_SCHEMAS:
            shown = f"{schema}.{name}" if schema else name
            raise SQLGuardError(
                f"Table {shown} is not allowed. Use schema-qualified tables from dw or bi, e.g. bi.v_hospital_scorecard."
            )

    # Descending sorts put NULLs last. In PostgreSQL NULLs sort first in DESC order, so a model that
    # forgets NULLS LAST reports a hospital or state with no data as the "highest". Applied to every
    # DESC sort (the parser cannot tell an explicit NULLS FIRST from the default).
    for ordered in tree.find_all(exp.Ordered):
        if ordered.args.get("desc"):
            ordered.set("nulls_first", False)

    # Bound the result size: add a LIMIT, or lower one that is too high.
    limit = tree.args.get("limit")
    if limit is None:
        tree = tree.limit(max_rows)
    else:
        try:
            if int(limit.expression.name) > max_rows:
                tree = tree.limit(max_rows)
        except (AttributeError, ValueError):
            tree = tree.limit(max_rows)
    return tree.sql(dialect="postgres")
