"""Shared SQLAlchemy helpers used by all concrete dialects."""
from __future__ import annotations

import time
from typing import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from litequery.dialects.base import (
    ColumnInfo,
    ConnectParams,
    ExecuteResult,
    TableInfo,
)

# module-level engine cache keyed by url (+ read_only) so pools are reused.
_engine_cache: dict[str, Engine] = {}


def make_engine(url: str, read_only: bool, db_type: str) -> Engine:
    cache_key = f"{url}|ro={read_only}"
    eng = _engine_cache.get(cache_key)
    if eng is not None:
        return eng
    connect_args: dict = {}
    if db_type == "sqlite":
        connect_args = {"check_same_thread": False}
    if db_type == "postgresql":
        connect_args = {"connect_timeout": 10}
    if db_type == "mysql":
        connect_args = {"connect_timeout": 10}
    eng = create_engine(
        url,
        future=True,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        connect_args=connect_args,
    )
    _engine_cache[cache_key] = eng
    return eng


def dispose_engine(url: str, read_only: bool) -> None:
    cache_key = f"{url}|ro={read_only}"
    eng = _engine_cache.pop(cache_key, None)
    if eng is not None:
        eng.dispose()


def dispose_all() -> None:
    for eng in _engine_cache.values():
        try:
            eng.dispose()
        except Exception:
            pass
    _engine_cache.clear()


def _full_name(schema: str | None, table: str) -> str:
    return f"{schema}.{table}" if schema else table


def reflect_columns(engine: Engine, table: str, schema: str | None) -> list[ColumnInfo]:
    insp = inspect(engine)
    pk_cols: set[str] = set()
    try:
        pk = insp.get_pk_constraint(table, schema=schema)
        names = (pk or {}).get("constrained_columns") or (pk or {}).get("column_names") or []
        pk_cols = {str(c).lower() for c in names if c}
    except Exception:
        pass
    cols: list[ColumnInfo] = []
    try:
        raw_cols = insp.get_columns(table, schema=schema)
    except Exception:
        return cols
    for col in raw_cols:
        name = str(col.get("name", ""))
        ctype = str(col.get("type", ""))
        comment = ""
        try:
            comment = str(col.get("comment") or "")
        except Exception:
            pass
        default = col.get("default")
        if default is not None:
            default = str(default)
        cols.append(
            ColumnInfo(
                name=name,
                type=ctype,
                nullable=bool(col.get("nullable", True)),
                primary_key=name.lower() in pk_cols,
                default=default,
                comment=comment,
            )
        )
    return cols


def reflect_table_info(
    engine: Engine, table: str, schema: str | None, kind: str = "table"
) -> TableInfo:
    cols = reflect_columns(engine, table, schema)
    comment = ""
    try:
        insp = inspect(engine)
        tc = insp.get_table_comment(table, schema=schema)
        comment = str((tc or {}).get("text") or "")
    except Exception:
        pass
    return TableInfo(
        schema=schema,
        name=table,
        full_name=_full_name(schema, table),
        kind=kind,
        comment=comment,
        columns=cols,
    )


def reflect_tables(engine: Engine, schema: str | None, kind_filter: str = "both") -> list[TableInfo]:
    insp = inspect(engine)
    out: list[TableInfo] = []
    names: list[str] = []
    if kind_filter in ("both", "table"):
        try:
            names += list(insp.get_table_names(schema=schema))
        except Exception:
            pass
    seen: set[str] = set(names)
    if kind_filter in ("both", "view"):
        try:
            for v in insp.get_view_names(schema=schema):
                if v not in seen:
                    names.append(v)
                    seen.add(v)
        except Exception:
            pass
    for n in names:
        try:
            info = reflect_table_info(engine, n, schema)
            # cheap kind detection
            out.append(info)
        except Exception:
            out.append(TableInfo(schema=schema, name=n, full_name=_full_name(schema, n)))
    return out


def execute_sql(
    engine: Engine,
    sql: str,
    row_limit: int,
    db_type: str,
    read_only: bool,
    timeout_seconds: int = 30,
) -> ExecuteResult:
    """Execute one statement; return rows (capped at row_limit) or rowcount."""
    started = time.perf_counter()
    res = ExecuteResult()
    with engine.connect() as conn:
        # Best-effort read-only transaction for PG; rely on SQLGate elsewhere.
        if read_only and db_type == "postgresql":
            try:
                conn.execute(text("BEGIN READ ONLY"))
            except Exception:
                try:
                    conn.execution_options(isolation_level="AUTOCOMMIT")
                except Exception:
                    pass
        try:
            cursor = conn.execute(text(sql))
        except Exception as e:
            res.duration_ms = int((time.perf_counter() - started) * 1000)
            res.ok = False
            res.error = str(e)
            res.message = f"执行失败: {e}"
            return res
        if cursor.returns_rows:
            keys = list(cursor.keys())
            res.columns = [{"name": k, "type": ""} for k in keys]
            try:
                fetched = cursor.fetchmany(row_limit + 1)
            except Exception as e:
                res.duration_ms = int((time.perf_counter() - started) * 1000)
                res.ok = False
                res.error = str(e)
                res.message = f"取数失败: {e}"
                return res
            if len(fetched) > row_limit:
                res.truncated = True
                fetched = fetched[:row_limit]
            res.rows = [[_coerce_cell(v) for v in row] for row in fetched]
            res.row_count = len(res.rows)
            res.message = f"返回 {res.row_count} 行" + (" (已截断)" if res.truncated else "")
        else:
            res.row_count = cursor.rowcount if cursor.rowcount is not None and cursor.rowcount >= 0 else 0
            res.message = f"影响 {res.row_count} 行"
        try:
            conn.commit()
        except Exception:
            pass
    res.duration_ms = int((time.perf_counter() - started) * 1000)
    return res


def _coerce_cell(v):
    """Make DB values JSON-serialisable."""
    if v is None:
        return None
    if isinstance(v, (str, int, float, bool)):
        return v
    # datetime/date/decimal/bytes etc.
    try:
        return str(v)
    except Exception:
        return None


def iter_rows(engine: Engine, sql: str, row_limit: int) -> Iterator[tuple]:
    """Yield rows lazily for export."""
    with engine.connect() as conn:
        cursor = conn.execution_options(stream_results=True).execute(text(sql))
        count = 0
        for row in cursor:
            if count >= row_limit:
                break
            yield tuple(_coerce_cell(v) for v in row)
            count += 1
