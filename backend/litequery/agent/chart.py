"""Chart-type picking + chart config builder (data-driven, no extra LLM call).

Contract (consumed by the frontend chart renderer):
{
  "type": "table" | "bar" | "line" | "pie",
  "title": str,
  "columns": [{"name": str, "type": "string"|"number"}],   # raw result columns
  "axis": {
      "x": {"field": str}                 # bar/line dimension
    , "y": [{"field": str}]               # bar/line measures
    , "name": {"field": str}              # pie dimension
    , "value": {"field": str}             # pie measure
  }
}
"""
from __future__ import annotations

import re
from dataclasses import dataclass


def _is_number(v) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return True
    if isinstance(v, str):
        try:
            float(v.replace(",", ""))
            return True
        except ValueError:
            return False
    return False


def _column_is_numeric(rows: list[list], col_index: int, sample: int = 50) -> bool:
    seen = 0
    non_null = 0
    numeric = 0
    for row in rows[:sample]:
        if col_index >= len(row):
            continue
        v = row[col_index]
        if v is None:
            continue
        non_null += 1
        if _is_number(v):
            numeric += 1
        seen += 1
    if non_null == 0:
        return False
    return numeric / non_null >= 0.8


_DATE_RE = re.compile(r"(date|time|day|month|year|日期|时间|月|日|年)", re.IGNORECASE)


def _looks_temporal(name: str) -> bool:
    return bool(_DATE_RE.search(name))


def infer_column_types(columns: list[dict], rows: list[list]) -> list[dict]:
    """Annotate each column with an inferred 'type' (string|number)."""
    out = []
    for i, c in enumerate(columns):
        if c.get("type") and c["type"].lower() not in ("", "unknown"):
            t = c["type"].lower()
            is_num = any(k in t for k in ("int", "float", "double", "decimal", "number", "real", "numeric"))
        else:
            is_num = _column_is_numeric(rows, i)
        out.append({"name": c["name"], "type": "number" if is_num else "string"})
    return out


def pick_chart_type(sql: str, columns: list[dict], rows: list[list]) -> str:
    if not rows or not columns:
        return "table"
    typed = infer_column_types(columns, rows)
    numeric_idx = [i for i, c in enumerate(typed) if c["type"] == "number"]
    if not numeric_idx:
        return "table"
    if len(columns) == 1:
        return "table"

    has_group_by = bool(re.search(r"\bgroup\s+by\b", sql or "", re.IGNORECASE))
    dim_idx = 0
    dim_name = typed[0]["name"]

    # temporal dimension → line
    if _looks_temporal(dim_name):
        return "line"

    # few categories with single measure → pie
    if has_group_by and len(numeric_idx) == 1:
        distinct = {row[dim_idx] for row in rows if dim_idx < len(row)}
        if len(distinct) <= 6:
            return "pie"

    return "bar"


def build_chart_config(chart_type: str, columns: list[dict], rows: list[list],
                       question: str, sql: str = "") -> dict:
    typed = infer_column_types(columns, rows)
    col_names = [c["name"] for c in typed]
    numeric = [c["name"] for c in typed if c["type"] == "number"]
    base = {
        "type": chart_type,
        "title": (question or "").strip()[:80] or "查询结果",
        "columns": typed,
        "axis": {},
    }
    if chart_type == "table":
        return base
    dim = col_names[0] if col_names else ""
    measures = numeric if numeric else (col_names[1:] if len(col_names) > 1 else [])
    if chart_type == "pie":
        m = measures[0] if measures else ""
        base["axis"] = {"name": {"field": dim}, "value": {"field": m}}
    else:  # bar | line
        ys = [{"field": m} for m in measures] or ([{"field": col_names[-1]}] if col_names else [])
        base["axis"] = {"x": {"field": dim}, "y": ys}
    return base


def pick_chart(sql: str, columns: list[dict], rows: list[list], question: str) -> dict:
    chart_type = pick_chart_type(sql, columns, rows)
    return build_chart_config(chart_type, columns, rows, question, sql)
