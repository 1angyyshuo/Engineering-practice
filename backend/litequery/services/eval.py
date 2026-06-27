"""Evaluation: case CRUD + run accuracy (execution-match + SQL-normalized match)."""
from __future__ import annotations

import json
import re

from sqlalchemy.orm import Session

from litequery.core.sqlgate import apply_row_limit, classify
from litequery.dialects.connect import connect_params_for
from litequery.dialects.registry import get_dialect
from litequery.db.models import DataSource, EvalCase, parse_json_list
from litequery.model_client.factory import get_embedding_client, get_text2sql_client
from litequery.agent.loop import build_context
from litequery.agent import tools as agent_tools


def _case_out(c: EvalCase) -> dict:
    return {"id": c.id, "datasource_id": c.datasource_id, "question": c.question,
            "gold_sql": c.gold_sql, "tags": parse_json_list(c.tags)}


def list_cases(db: Session, ds_id: int | None = None) -> list[dict]:
    q = db.query(EvalCase)
    if ds_id is not None:
        q = q.filter(EvalCase.datasource_id == ds_id)
    return [_case_out(c) for c in q.order_by(EvalCase.id.asc()).all()]


def create_case(db: Session, *, datasource_id: int, question: str, gold_sql: str,
                tags: list[str] | None = None) -> dict:
    c = EvalCase(datasource_id=datasource_id, question=question, gold_sql=gold_sql,
                 tags=json.dumps(tags or [], ensure_ascii=False))
    db.add(c)
    db.flush()
    return _case_out(c)


def update_case(db: Session, cid: int, *, question: str | None = None,
                gold_sql: str | None = None, tags: list[str] | None = None) -> dict | None:
    c = db.get(EvalCase, cid)
    if c is None:
        return None
    if question is not None:
        c.question = question
    if gold_sql is not None:
        c.gold_sql = gold_sql
    if tags is not None:
        c.tags = json.dumps(tags, ensure_ascii=False)
    db.flush()
    return _case_out(c)


def delete_case(db: Session, cid: int) -> None:
    c = db.get(EvalCase, cid)
    if c:
        db.delete(c)
        db.flush()


def _normalise_sql(sql: str) -> str:
    s = (sql or "").lower()
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"[;]+$", "", s)
    return s


def _exec_rows(ds: DataSource, sql: str, limit: int = 200) -> tuple[bool, list[tuple] | str]:
    try:
        dialect = get_dialect(ds.type)
        params = connect_params_for(ds)
        limited = apply_row_limit(sql, limit, ds.type)
        res = dialect.execute(params, limited, limit, timeout=30)
        if not res.ok:
            return False, res.error or res.message
        rows = [tuple(r) for r in res.rows]
        return True, sorted(rows)
    except Exception as e:
        return False, str(e)


def run_eval(db: Session, ds_id: int | None = None) -> dict:
    """For each eval case: ask the agent (mock/real model) and compare to gold.

    Match criteria: execution-result equality first (order-insensitive); fall
    back to normalised-SQL equality.
    """
    q = db.query(EvalCase)
    if ds_id is not None:
        q = q.filter(EvalCase.datasource_id == ds_id)
    cases = q.order_by(EvalCase.id.asc()).all()

    settings_rows = 0
    results = []
    pass_count = 0
    by_ds: dict[int, dict] = {}

    for c in cases:
        ds = db.get(DataSource, c.datasource_id)
        entry = {"case_id": c.id, "datasource_id": c.datasource_id,
                 "question": c.question, "gold_sql": c.gold_sql,
                 "pred_sql": "", "match": False, "reason": ""}
        if ds is None:
            entry["reason"] = "数据源缺失"
            results.append(entry)
            continue

        # run the agent once to produce a predicted SQL
        try:
            ctx = build_context(
                db, ds, row_limit=200, max_retry=1,
                text2sql=get_text2sql_client(db),
                embedding=get_embedding_client(db),
            )
            pred_sql = ""
            for ev in run_agent_silent(ctx, c.question):
                if ev["event"] == "sql":
                    pred_sql = ev["data"]["sql"]
                elif ev["event"] == "error":
                    entry["reason"] = ev["data"]["message"][:200]
            entry["pred_sql"] = pred_sql
        except Exception as e:
            entry["reason"] = f"agent 失败: {e}"
            results.append(entry)
            continue

        # gold execution
        gold_ok, gold_rows = _exec_rows(ds, c.gold_sql, 200)
        if not gold_ok:
            entry["reason"] = f"gold 执行失败: {str(gold_rows)[:120]}"
            results.append(entry)
            continue

        pred_ok, pred_rows = _exec_rows(ds, pred_sql or "SELECT 1 WHERE 0", 200)
        if pred_ok and pred_rows == gold_rows:
            entry["match"] = True
            entry["reason"] = "执行结果一致"
        elif _normalise_sql(pred_sql) == _normalise_sql(c.gold_sql):
            entry["match"] = True
            entry["reason"] = "SQL 归一化一致"
        else:
            entry["reason"] = "结果/SQL 不一致" if not pred_ok else "结果不一致"

        results.append(entry)
        d = by_ds.setdefault(c.datasource_id, {"total": 0, "pass": 0})
        d["total"] += 1
        if entry["match"]:
            d["pass"] += 1
            pass_count += 1

    total = len(results)
    accuracy = (pass_count / total) if total else 0.0
    per_ds = {str(k): {"total": v["total"], "pass": v["pass"],
                       "accuracy": round(v["pass"] / v["total"], 4) if v["total"] else 0.0}
              for k, v in by_ds.items()}
    return {
        "total": total, "passed": pass_count, "accuracy": round(accuracy, 4),
        "per_datasource": per_ds, "results": results,
    }


def run_agent_silent(ctx: agent_tools.AgentContext, question: str):
    """Run agent but suppress streaming noise for eval (still yields sql/data/finish)."""
    from litequery.agent.loop import run_agent
    for ev in run_agent(ctx, question):
        yield ev
