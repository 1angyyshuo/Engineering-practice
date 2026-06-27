"""The agent driver: deterministic toolflow with execution-error retry + SSE.

Yields event dicts for the API layer to stream; returns a final AgentResult.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from sqlalchemy.orm import Session

from litequery.agent import tools
from litequery.agent.prompts import build_system_prompt, build_user_prompt
from litequery.core.sqlgate import SQLGateError
from litequery.dialects.connect import connect_params_for
from litequery.dialects.registry import get_dialect
from litequery.db.models import DataSource
from litequery.model_client.base import ModelClient
from litequery.model_client.factory import get_embedding_client, get_text2sql_client


@dataclass
class AgentResult:
    success: bool = False
    sql: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    chart: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)
    error: str = ""


def _evt(event: str, **data) -> dict:
    return {"event": event, "data": data}


def build_context(
    db: Session,
    datasource: DataSource,
    *,
    text2sql: ModelClient | None = None,
    embedding: ModelClient | None = None,
    row_limit: int = 1000,
    max_retry: int = 3,
) -> tools.AgentContext:
    dialect = get_dialect(datasource.type)
    params = connect_params_for(datasource)
    return tools.AgentContext(
        db=db,
        datasource=datasource,
        dialect=dialect,
        params=params,
        embed=embedding or get_embedding_client(db),
        model=text2sql or get_text2sql_client(db),
        row_limit=row_limit,
        max_retry=max_retry,
        read_only=True if datasource.read_only is None else bool(datasource.read_only),
    )


def run_agent(
    ctx: tools.AgentContext,
    question: str,
    history: list[dict] | None = None,
) -> Iterator[dict]:
    """Run one question through the agent; yield SSE events; return via .send not used.

    The final AgentResult is also yielded as the 'finish' event's data and can be
    obtained by the caller from the last yielded 'finish' event.
    """
    result = AgentResult()
    steps = result.steps

    def step(tool: str, summary: str, **extra):
        item = {"tool": tool, "summary": summary, **extra}
        steps.append(item)
        return _evt("step", **item)

    # 1) knowledge retrieval
    yield step("search_knowledge", "检索相关表 / 术语 / 示例")
    try:
        kb = tools.search_knowledge(ctx, question)
    except Exception as e:
        kb = {"tables": [], "table_hits": [], "terms": [], "few_shots": []}
        yield step("search_knowledge", f"知识检索失败(降级): {e}", level="warn")

    table_names = kb["tables"] or None

    # 2) schema + relations
    yield step("get_schema", "取表结构 DDL")
    ddl_text = tools.get_schema(ctx, table_names)
    yield step("get_schema", "已取表结构", tables=table_names or [])
    rel_text = tools.get_relations(ctx, table_names)
    terms_text = tools.terms_text_for(ctx, kb["terms"])
    few_text = tools.few_shot_text_for(kb["few_shots"])

    # 3) build prompt
    sys_prompt = build_system_prompt(
        dialect_label=ctx.dialect.db_type,
        ddl_text=ddl_text,
        relations_text=rel_text,
        terms_text=terms_text,
        few_shot_text=few_text,
        read_only=ctx.read_only,
    )
    user_prompt = build_user_prompt(question)

    # 4) generate → validate → run, with retry on execution error
    last_error = ""
    success = False
    for attempt in range(1, ctx.max_retry + 2):  # initial + retries
        extra = "" if attempt == 1 else (
            f"上一次 SQL 执行失败，错误: {last_error}。请修正这条 SQL 重新输出。"
        )
        yield step("generate_sql", f"生成 SQL (第 {attempt} 次)", attempt=attempt)
        try:
            sql = tools.generate_sql(ctx, sys_prompt, user_prompt, extra_instruction=extra)
        except Exception as e:
            last_error = f"模型生成失败: {e}"
            yield _evt("error", message=last_error)
            if attempt > ctx.max_retry:
                break
            continue

        # validate (read-only gate)
        try:
            sql = tools.validate_sql(ctx, sql)
        except SQLGateError as e:
            last_error = f"SQL 安全校验拦截: {e}"
            yield step("validate_sql", last_error, level="warn")
            if attempt > ctx.max_retry:
                result.error = last_error
                yield _evt("error", message=last_error)
                break
            continue

        result.sql = sql
        yield _evt("sql", sql=sql)

        # run
        yield step("run_sql", "执行 SQL")
        exec_res = tools.run_sql(ctx, sql)
        if not exec_res.ok:
            last_error = exec_res.error or exec_res.message
            yield step("run_sql", f"执行失败，将重试: {last_error}", level="warn")
            if attempt > ctx.max_retry:
                result.error = last_error
                yield _evt("error", message=last_error)
                break
            continue

        # success
        result.success = True
        result.columns = exec_res.columns
        result.rows = exec_res.rows
        yield _evt("data", **exec_res.to_dict())

        # chart
        chart = tools.pick_chart(ctx, sql, exec_res.columns, exec_res.rows, question)
        result.chart = chart
        yield _evt("chart", **chart)
        success = True
        break

    if not success and not result.error:
        result.error = last_error or "Agent 未能生成可执行的 SQL"
        yield _evt("error", message=result.error)

    yield _evt("finish", success=result.success, sql=result.sql,
               steps=steps, error=result.error)
    return result
