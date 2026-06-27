"""Index schema / annotations / terminology / few-shot into the vector store."""
from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy.orm import Session

from litequery.dialects.connect import connect_params_for
from litequery.dialects.registry import get_dialect
from litequery.db.models import (
    DataSource,
    EvalCase,
    TableAnnotation,
    Terminology,
)
from litequery.model_client.base import ModelClient
from litequery.rag import store


@dataclass
class IndexReport:
    tables: int = 0
    columns: int = 0
    terminology: int = 0
    few_shot: int = 0
    total: int = 0


def _annotations_index(db: Session, datasource_id: int) -> dict[str, str]:
    """Map 'table' or 'table.col' -> comment."""
    idx: dict[str, str] = {}
    for ann in db.query(TableAnnotation).filter(TableAnnotation.datasource_id == datasource_id).all():
        key = ann.table_name if not ann.column_name else f"{ann.table_name}.{ann.column_name}"
        idx[key] = ann.comment or ""
    return idx


def _scope_tables(db: Session, datasource_id: int) -> list[str] | None:
    """Return the knowledge-scope table whitelist for the datasource, or None."""
    from litequery.db.models import KnowledgeScope, parse_json_list
    scope = (
        db.query(KnowledgeScope)
        .filter(KnowledgeScope.datasource_id == datasource_id)
        .order_by(KnowledgeScope.id)
        .first()
    )
    if not scope:
        return None
    tables = parse_json_list(scope.included_tables)
    return tables or None


def index_datasource(db: Session, datasource_id: int, embed: ModelClient) -> IndexReport:
    ds = db.get(DataSource, datasource_id)
    if ds is None:
        raise ValueError("数据源不存在")
    report = IndexReport()

    dialect = get_dialect(ds.type)
    params = connect_params_for(ds)
    engine = dialect.create_engine(params)

    allowed = _scope_tables(db, datasource_id)
    annotations = _annotations_index(db, datasource_id)

    tables = dialect.list_tables(engine, dialect.default_schema())
    for t in tables:
        if allowed is not None and t.name not in allowed:
            continue
        info = dialect.reflect_table(engine, t.name, t.schema)
        # table-level doc
        table_comment = annotations.get(info.name) or info.comment
        col_lines = []
        for c in info.columns:
            ann = annotations.get(f"{info.name}.{c.name}", "")
            desc = ann or c.comment
            col_lines.append(f"- {c.name} ({c.type}){' ' + desc if desc else ''}")
        content = f"表 {info.full_name}: {table_comment}\n字段:\n" + "\n".join(col_lines)
        store.upsert_doc(
            db, datasource_id, "table", info.full_name, content,
            embed.embed(content),
            meta={"table": info.name, "schema": info.schema or ""},
        )
        report.tables += 1

        # column-level docs
        for c in info.columns:
            ann = annotations.get(f"{info.name}.{c.name}", "")
            desc = ann or c.comment
            ccontent = f"{info.full_name}.{c.name} 类型:{c.type}" + (f" 含义:{desc}" if desc else "")
            store.upsert_doc(
                db, datasource_id, "column", f"{info.full_name}.{c.name}", ccontent,
                embed.embed(ccontent),
                meta={"table": info.name, "column": c.name},
            )
            report.columns += 1

    # terminology docs
    for term in db.query(Terminology).filter(
        Terminology.datasource_id == datasource_id, Terminology.enabled.is_(True)
    ).all():
        aliases = json.loads(term.aliases) if term.aliases else []
        tcontent = f"术语 {term.term}" + (f" 别名:{','.join(aliases)}" if aliases else "")
        tcontent += f": {term.note}" if term.note else ""
        if term.mapping_sql:
            tcontent += f" 映射:{term.mapping_sql}"
        store.upsert_doc(
            db, datasource_id, "term", term.term, tcontent,
            embed.embed(tcontent),
            meta={"term": term.term, "table": term.table_name},
        )
        report.terminology += 1

    # few-shot from eval cases (gold SQL as positive examples)
    for case in db.query(EvalCase).filter(EvalCase.datasource_id == datasource_id).all():
        fcontent = f"问题: {case.question}\nSQL: {case.gold_sql}"
        store.upsert_doc(
            db, datasource_id, "fewshot", f"eval:{case.id}", fcontent,
            embed.embed(fcontent),
            meta={"question": case.question},
        )
        report.few_shot += 1

    report.total = report.tables + report.columns + report.terminology + report.few_shot
    return report
