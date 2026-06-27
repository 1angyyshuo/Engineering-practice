"""Agent tools: search_knowledge / get_schema / get_relations / generate_sql /
validate_sql / run_sql / pick_chart.

The agent loop calls these in a fixed, reliable order with retry on execution
error — a "deterministic ReAct" that's easy to debug and test (the plan's
"轻量 agent" choice). Swapping to free-form LLM tool-calling later would only
replace loop.py, not these tools.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from litequery.agent import chart as chart_mod
from litequery.agent.prompts import extract_sql
from litequery.core.sqlgate import (
    SQLGateError,
    apply_row_limit,
    classify,
    enforce_read_only,
)
from litequery.dialects.base import ConnectParams, Dialect, ExecuteResult
from litequery.dialects.connect import connect_params_for
from litequery.db.models import DataSource, TableRelation, Terminology, parse_json_list
from litequery.model_client.base import ModelClient
from litequery.rag import store


@dataclass
class AgentContext:
    db: Session
    datasource: DataSource
    dialect: Dialect
    params: ConnectParams
    embed: ModelClient
    model: ModelClient
    row_limit: int = 1000
    max_retry: int = 3
    read_only: bool = True


def _dialect_label(db_type: str) -> str:
    return {"mysql": "MySQL", "postgresql": "PostgreSQL", "postgres": "PostgreSQL",
            "sqlite": "SQLite"}.get((db_type or "").lower(), "SQL")


# ---------------- search_knowledge ----------------

def search_knowledge(ctx: AgentContext, question: str, top_k: int = 6) -> dict:
    qv = ctx.embed.embed(question)
    table_hits = store.search(
        ctx.db, qv, datasource_id=ctx.datasource.id,
        kinds=("table",), top_k=top_k, min_similarity=0.0,
    )
    term_hits = store.search(
        ctx.db, qv, datasource_id=ctx.datasource.id,
        kinds=("term",), top_k=5, min_similarity=0.0,
    )
    few_hits = store.search(
        ctx.db, qv, datasource_id=ctx.datasource.id,
        kinds=("fewshot",), top_k=3, min_similarity=0.0,
    )
    return {
        "tables": [h.key for h in table_hits],
        "table_hits": [_hit_dict(h) for h in table_hits],
        "terms": [_hit_dict(h) for h in term_hits],
        "few_shots": [_hit_dict(h) for h in few_hits],
    }


def _hit_dict(h) -> dict:
    return {"key": h.key, "content": h.content, "similarity": round(h.similarity, 3),
            "kind": h.kind, "meta": h.meta}


# ---------------- get_schema ----------------

def get_schema(ctx: AgentContext, table_names: list[str] | None = None) -> str:
    """Return DDL text for the requested (or all scoped) tables."""
    engine = ctx.dialect.create_engine(ctx.params)
    schema = ctx.dialect.default_schema()
    all_tables = ctx.dialect.list_tables(engine, schema)
    wanted = [t.lower() for t in (table_names or [])]
    lines = []
    chosen: list = []
    for t in all_tables:
        name = t.name
        full = t.full_name
        short = name.lower()
        if not wanted or short in wanted or full.lower() in wanted:
            info = ctx.dialect.reflect_table(engine, name, t.schema)
            lines.append(ctx.dialect.build_ddl(info))
            chosen.append(name)
    if not chosen and all_tables:
        # fallback: first 5 tables
        for t in all_tables[:5]:
            info = ctx.dialect.reflect_table(engine, t.name, t.schema)
            lines.append(ctx.dialect.build_ddl(info))
            chosen.append(t.name)
    return "\n\n".join(lines) if lines else "-- 没有可用的表结构"


# ---------------- get_relations ----------------

def get_relations(ctx: AgentContext, table_names: list[str] | None = None) -> str:
    rels = ctx.db.query(TableRelation).filter(
        TableRelation.datasource_id == ctx.datasource.id
    ).all()
    wanted = {t.lower() for t in (table_names or [])}
    lines = []
    for r in rels:
        if wanted and r.from_table.lower() not in wanted and r.to_table.lower() not in wanted:
            continue
        join = f"{r.join_type.upper()} JOIN {r.to_table} ON {r.on_condition}"
        lines.append(f"{r.from_table} -> {join}")
    return "\n".join(lines)


def relations_as_terms(ctx: AgentContext, table_names: list[str] | None) -> str:
    t = get_relations(ctx, table_names)
    return t


# ---------------- generate_sql ----------------

def generate_sql(ctx: AgentContext, system_prompt: str, user_prompt: str,
                 extra_instruction: str = "") -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt + (f"\n\n补充要求: {extra_instruction}" if extra_instruction else "")},
    ]
    raw = ctx.model.chat(messages, temperature=0.0, max_tokens=1024)
    return extract_sql(raw)


# ---------------- validate_sql ----------------

def validate_sql(ctx: AgentContext, sql: str) -> str:
    """Return the (possibly normalized) SQL; raise SQLGateError if not allowed."""
    if ctx.read_only:
        enforce_read_only(sql, ctx.datasource.type)
    else:
        # still classify so we know kinds; but allow writes if configured
        classify(sql, ctx.datasource.type)
    return sql


# ---------------- run_sql ----------------

def run_sql(ctx: AgentContext, sql: str) -> ExecuteResult:
    # row cap + truncation handled in execute_sql via fetchmany(row_limit+1)
    return ctx.dialect.execute(ctx.params, sql, ctx.row_limit, timeout=30)


# ---------------- pick_chart ----------------

def pick_chart(ctx: AgentContext, sql: str, columns: list[dict], rows: list[list],
               question: str) -> dict:
    return chart_mod.pick_chart(sql, columns, rows, question)


# ---------------- terminology helpers ----------------

def terms_text_for(ctx: AgentContext, term_hits: list[dict]) -> str:
    if not term_hits:
        # fallback: all enabled terms
        ts = ctx.db.query(Terminology).filter(
            Terminology.datasource_id == ctx.datasource.id,
            Terminology.enabled.is_(True),
        ).limit(20).all()
        return "\n".join(f"- {t.term}: {t.note}" for t in ts if t.note)
    return "\n".join(f"- {h['content']}" for h in term_hits)


def few_shot_text_for(few_hits: list[dict]) -> str:
    return "\n\n".join(h["content"] for h in few_hits)
