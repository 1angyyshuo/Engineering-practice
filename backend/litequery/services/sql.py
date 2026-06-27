"""SQL workbench: execute / dry-run / format / transpile / AI / saved / history / export."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime

from openpyxl import Workbook
from sqlalchemy.orm import Session

from litequery.core.sqlgate import (
    SQLGateError,
    apply_row_limit,
    classify,
    enforce_read_only,
    format_sql,
    transpile,
)
from litequery.config import get_settings
from litequery.dialects.connect import connect_params_for
from litequery.dialects.registry import get_dialect
from litequery.db.models import DataSource, QueryHistory, SavedQuery
from litequery.model_client.factory import get_text2sql_client


# ---------- execute ----------

def execute_sql(db: Session, ds_id: int, sql: str, *, dry_run: bool = False,
                row_limit: int | None = None, user_id: int = 1):
    ds = db.get(DataSource, ds_id)
    if ds is None:
        raise ValueError("数据源不存在")
    settings = get_settings()
    limit = row_limit or settings.row_limit
    read_only = True if ds.read_only is None else bool(ds.read_only)

    # 1) classify + gate
    try:
        if read_only:
            enforce_read_only(sql, ds.type)
        else:
            classify(sql, ds.type)
    except SQLGateError as e:
        _record_history(db, ds_id, user_id, sql, success=False, error=str(e))
        raise

    if dry_run:
        return {
            "ok": True, "dry_run": True, "message": "SQL 校验通过（只解析未执行）",
            "columns": [], "rows": [], "row_count": 0, "truncated": False,
            "duration_ms": 0, "error": "",
        }

    # 2) execute — row cap + truncation handled in execute_sql via fetchmany(limit+1)
    dialect = get_dialect(ds.type)
    params = connect_params_for(ds)
    res = dialect.execute(params, sql, limit, timeout=settings.query_timeout_seconds)
    _record_history(db, ds_id, user_id, sql, success=res.ok,
                    row_count=res.row_count, duration_ms=res.duration_ms,
                    error=res.error)
    return res.to_dict()


def _record_history(db, ds_id, user_id, sql, *, success, row_count=0,
                    duration_ms=0, error=""):
    try:
        db.add(QueryHistory(
            datasource_id=ds_id, sql_text=sql, success=success, row_count=row_count,
            duration_ms=duration_ms, error=error or "", user_id=user_id,
        ))
        db.flush()
    except Exception:
        pass


# ---------- format / transpile ----------

def do_format(sql: str, ds_type: str | None = None) -> str:
    return format_sql(sql, ds_type)


def do_transpile(sql: str, target: str, source: str | None = None) -> str:
    return transpile(sql, target, source)


# ---------- AI ----------

def ai_assist(db: Session, ds_id: int, sql: str, action: str,
              target: str | None = None) -> str:
    if action == "convert":
        ds = db.get(DataSource, ds_id)
        src = ds.type if ds else None
        return transpile(sql, target or "sqlite", src)
    ds = db.get(DataSource, ds_id)
    dialect_label = {"mysql": "MySQL", "postgresql": "PostgreSQL", "sqlite": "SQLite"}.get(
        (ds.type if ds else "sqlite"), "SQL")
    if action == "explain":
        sysp = f"你是一名 {dialect_label} SQL 专家。用简洁的中文逐句解释下面 SQL 的作用与关键逻辑。"
        usr = f"SQL:\n{sql}"
    elif action == "optimize":
        sysp = f"你是一名 {dialect_label} SQL 性能优化专家。给出可执行的优化建议（索引、改写、执行计划层面）。"
        usr = f"SQL:\n{sql}"
    else:
        raise ValueError(f"不支持的 AI 动作: {action}")
    model = get_text2sql_client(db)
    return model.chat([
        {"role": "system", "content": sysp},
        {"role": "user", "content": usr},
    ], temperature=0.2, max_tokens=800)


# ---------- saved queries ----------

def list_saved(db: Session, ds_id: int | None = None) -> list[SavedQuery]:
    q = db.query(SavedQuery)
    if ds_id is not None:
        q = q.filter(SavedQuery.datasource_id == ds_id)
    return q.order_by(SavedQuery.pinned.desc(), SavedQuery.id.desc()).all()


def save_query(db: Session, name: str, sql: str, ds_id: int, pinned: bool = False,
               user_id: int = 1) -> SavedQuery:
    sq = SavedQuery(name=name, sql_text=sql, datasource_id=ds_id, pinned=pinned, user_id=user_id)
    db.add(sq)
    db.flush()
    return sq


def toggle_pin(db: Session, sq_id: int) -> SavedQuery | None:
    sq = db.get(SavedQuery, sq_id)
    if sq:
        sq.pinned = not sq.pinned
        db.flush()
    return sq


def delete_saved(db: Session, sq_id: int) -> None:
    sq = db.get(SavedQuery, sq_id)
    if sq:
        db.delete(sq)
        db.flush()


# ---------- history ----------

def list_history(db: Session, ds_id: int | None = None, limit: int = 100) -> list[QueryHistory]:
    q = db.query(QueryHistory)
    if ds_id is not None:
        q = q.filter(QueryHistory.datasource_id == ds_id)
    return q.order_by(QueryHistory.id.desc()).limit(limit).all()


# ---------- export ----------

def export_csv(columns: list[dict], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([c["name"] for c in columns])
    w.writerows(rows)
    return buf.getvalue()


def export_json(columns: list[dict], rows: list[list]) -> str:
    names = [c["name"] for c in columns]
    return json.dumps([dict(zip(names, r)) for r in rows], ensure_ascii=False, default=str)


def export_xlsx(columns: list[dict], rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "result"
    ws.append([c["name"] for c in columns])
    for r in rows:
        ws.append(list(r))
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()
