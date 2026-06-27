"""SQLGate: read-only enforcement, dangerous-statement blocking, dialect parsing.

Built on sqlglot so it understands MySQL / PostgreSQL / SQLite uniformly and can
also format / transpile SQL between dialects.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

# Map LiteQuery datasource type -> sqlglot dialect name.
DIALECT_MAP = {
    "mysql": "mysql",
    "postgresql": "postgres",
    "postgres": "postgres",
    "sqlite": "sqlite",
}

# Statements considered read-only-safe.
_READONLY_ROOTS = (
    exp.Select,
    exp.Subquery,
    exp.Union, exp.Intersect, exp.Except,
    exp.Values,
    exp.Describe, exp.Show,
    exp.With,
)

# Roots that mutate data / structure — blocked when read_only=True.
_WRITE_ROOTS = (
    exp.Insert, exp.Update, exp.Delete,
    exp.Drop, exp.Alter, exp.Create, exp.TruncateTable,
    exp.Command,  # raw fallback (e.g. PRAGMA, SET, etc.)
)


class SQLGateError(Exception):
    pass


@dataclass
class SqlClassification:
    raw: str
    statements: list[str]            # pretty-printed per statement
    statement_kinds: list[str]       # SELECT | INSERT | DDL | UNKNOWN ...
    is_read_only: bool               # every statement is a read root
    has_multiple: bool               # more than one statement
    dialect: str


def _dialect(ds_type: str | None) -> str:
    if not ds_type:
        return "sqlite"
    return DIALECT_MAP.get(ds_type.lower(), "sqlite")


def classify(sql: str, ds_type: str | None = None) -> SqlClassification:
    """Parse + classify. Raises SQLGateError on syntax error."""
    dialect = _dialect(ds_type)
    try:
        parsed = sqlglot.parse(sql, read=dialect, error_level=sqlglot.ErrorLevel.IGNORE)
    except Exception as e:  # sqlglot raises on hard syntax errors
        raise SQLGateError(f"SQL 解析失败: {e}") from e

    parsed = [p for p in parsed if p is not None]
    if not parsed:
        raise SQLGateError("空 SQL")

    statements: list[str] = []
    kinds: list[str] = []
    all_read = True
    for tree in parsed:
        statements.append(tree.sql(dialect=dialect, pretty=False))
        root = tree
        # Unwrap WITH/CTE wrapper to find the real root kind.
        if isinstance(root, exp.With):
            root = root.this
        kind = _root_kind(root)
        kinds.append(kind)
        if kind != "SELECT":
            all_read = False

    return SqlClassification(
        raw=sql,
        statements=statements,
        statement_kinds=kinds,
        is_read_only=all_read,
        has_multiple=len(parsed) > 1,
        dialect=dialect,
    )


def _root_kind(root: exp.Expression) -> str:
    if root is None:
        return "UNKNOWN"
    if isinstance(root, (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery, exp.Values)):
        return "SELECT"
    if isinstance(root, exp.With):
        return "SELECT"
    if isinstance(root, (exp.Describe, exp.Show)):
        return "READ_META"
    if isinstance(root, exp.Insert):
        return "INSERT"
    if isinstance(root, exp.Update):
        return "UPDATE"
    if isinstance(root, exp.Delete):
        return "DELETE"
    if isinstance(root, (exp.Drop, exp.Alter, exp.Create, exp.TruncateTable)):
        return "DDL"
    if isinstance(root, exp.Command):
        cmd = str(getattr(root, "this", "")).upper()
        # Allow safe meta commands, block the rest under read-only.
        if cmd in {"SHOW", "EXPLAIN", "DESC", "DESCRIBE"}:
            return "READ_META"
        return "COMMAND"
    return "UNKNOWN"


def enforce_read_only(sql: str, ds_type: str | None = None) -> SqlClassification:
    """Classify and raise SQLGateError if any statement is not read-only."""
    info = classify(sql, ds_type)
    for kind in info.statement_kinds:
        if kind in {"SELECT", "READ_META"}:
            continue
        raise SQLGateError(
            f"只读模式下禁止该语句类型 ({kind})。如需写操作请在数据源设置中关闭只读。"
        )
    if info.has_multiple:
        # multi-statement allowed only if all read; but to be safe keep allowed.
        pass
    return info


def apply_row_limit(sql: str, row_limit: int, ds_type: str | None = None) -> str:
    """Wrap/enforce a row limit on a SELECT for the given dialect."""
    if row_limit <= 0:
        return sql
    dialect = _dialect(ds_type)
    try:
        tree = sqlglot.parse_one(sql, read=dialect)
    except Exception:
        return sql
    if not isinstance(tree, exp.Select) and not isinstance(tree, (exp.Union, exp.Intersect, exp.Except)):
        # only SELECT-family gets a limit
        return sql
    existing = tree.args.get("limit")
    if existing is not None:
        # don't grow an existing smaller limit
        try:
            if int(existing.expression.name) <= row_limit:
                return tree.sql(dialect=dialect)
        except Exception:
            pass
    tree.set("limit", exp.Limit(expression=exp.Literal.number(row_limit)))
    return tree.sql(dialect=dialect)


def format_sql(sql: str, ds_type: str | None = None) -> str:
    dialect = _dialect(ds_type)
    try:
        parsed = sqlglot.parse(sql, read=dialect, error_level=sqlglot.ErrorLevel.IGNORE)
    except Exception as e:
        raise SQLGateError(f"格式化失败(语法错误): {e}") from e
    out = []
    for tree in parsed:
        if tree is None:
            continue
        out.append(tree.sql(dialect=dialect, pretty=True))
    return ";\n".join(out)


def transpile(sql: str, target_type: str, source_type: str | None = None) -> str:
    """Convert SQL from source dialect to target dialect."""
    src = _dialect(source_type)
    dst = _dialect(target_type)
    parsed = sqlglot.parse(sql, read=src)
    return ";\n".join(t.sql(dialect=dst) for t in parsed if t)


def strip_trailing_semicolon(sql: str) -> str:
    s = sql.strip()
    return s[:-1] if s.endswith(";") else s


_FORBIDDEN_HINT_RE = re.compile(r"--|/\*", re.IGNORECASE)


def looks_like_single_select(sql: str, ds_type: str | None = None) -> bool:
    try:
        info = classify(sql, ds_type)
    except SQLGateError:
        return False
    return info.is_read_only and not info.has_multiple
