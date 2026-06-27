"""Semantic-layer CRUD + knowledge search + RAG index."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from litequery.db.models import (
    KnowledgeScope,
    Metric,
    TableAnnotation,
    TableRelation,
    Terminology,
    parse_json_list,
)
from litequery.model_client.factory import get_embedding_client
from litequery.rag import store
from litequery.rag.indexer import index_datasource
from litequery.schemas.semantic import (
    AnnotationIn,
    KnowledgeSearchIn,
    MetricIn,
    RelationIn,
    ScopeIn,
    TerminologyIn,
)


# ---------- helpers ----------

def _term_out(t: Terminology) -> dict:
    return {
        "id": t.id, "datasource_id": t.datasource_id, "term": t.term,
        "aliases": parse_json_list(t.aliases), "mapping_sql": t.mapping_sql,
        "table_name": t.table_name, "note": t.note, "enabled": t.enabled,
    }


def _rel_out(r: TableRelation) -> dict:
    return {"id": r.id, "datasource_id": r.datasource_id,
            "from_table": r.from_table, "to_table": r.to_table,
            "join_type": r.join_type, "on_condition": r.on_condition, "note": r.note}


def _scope_out(s: KnowledgeScope) -> dict:
    return {"id": s.id, "datasource_id": s.datasource_id, "scene": s.scene,
            "included_tables": parse_json_list(s.included_tables), "description": s.description}


def _metric_out(m: Metric) -> dict:
    return {"id": m.id, "datasource_id": m.datasource_id, "name": m.name,
            "description": m.description, "formula_sql": m.formula_sql,
            "owner_table": m.owner_table, "tags": parse_json_list(m.tags)}


def _ann_out(a: TableAnnotation) -> dict:
    return {"id": a.id, "datasource_id": a.datasource_id, "table_name": a.table_name,
            "column_name": a.column_name, "comment": a.comment}


# ---------- terminology ----------

def list_terminology(db: Session, ds_id: int | None = None) -> list[dict]:
    q = db.query(Terminology)
    if ds_id is not None:
        q = q.filter(Terminology.datasource_id == ds_id)
    return [_term_out(t) for t in q.order_by(Terminology.id.desc()).all()]


def create_terminology(db: Session, data: TerminologyIn) -> dict:
    t = Terminology(
        datasource_id=data.datasource_id, term=data.term,
        aliases=json.dumps(data.aliases, ensure_ascii=False),
        mapping_sql=data.mapping_sql, table_name=data.table_name,
        note=data.note, enabled=data.enabled,
    )
    db.add(t)
    db.flush()
    return _term_out(t)


def update_terminology(db: Session, tid: int, data: TerminologyIn) -> dict | None:
    t = db.get(Terminology, tid)
    if t is None:
        return None
    t.datasource_id = data.datasource_id
    t.term = data.term
    t.aliases = json.dumps(data.aliases, ensure_ascii=False)
    t.mapping_sql = data.mapping_sql
    t.table_name = data.table_name
    t.note = data.note
    t.enabled = data.enabled
    db.flush()
    return _term_out(t)


def delete_terminology(db: Session, tid: int) -> None:
    t = db.get(Terminology, tid)
    if t:
        db.delete(t)
        db.flush()


# ---------- relations ----------

def list_relations(db: Session, ds_id: int | None = None) -> list[dict]:
    q = db.query(TableRelation)
    if ds_id is not None:
        q = q.filter(TableRelation.datasource_id == ds_id)
    return [_rel_out(r) for r in q.order_by(TableRelation.id.desc()).all()]


def create_relation(db: Session, data: RelationIn) -> dict:
    r = TableRelation(
        datasource_id=data.datasource_id, from_table=data.from_table,
        to_table=data.to_table, join_type=data.join_type,
        on_condition=data.on_condition, note=data.note,
    )
    db.add(r)
    db.flush()
    return _rel_out(r)


def update_relation(db: Session, rid: int, data: RelationIn) -> dict | None:
    r = db.get(TableRelation, rid)
    if r is None:
        return None
    r.datasource_id = data.datasource_id
    r.from_table = data.from_table
    r.to_table = data.to_table
    r.join_type = data.join_type
    r.on_condition = data.on_condition
    r.note = data.note
    db.flush()
    return _rel_out(r)


def delete_relation(db: Session, rid: int) -> None:
    r = db.get(TableRelation, rid)
    if r:
        db.delete(r)
        db.flush()


# ---------- knowledge scope ----------

def list_scopes(db: Session, ds_id: int | None = None) -> list[dict]:
    q = db.query(KnowledgeScope)
    if ds_id is not None:
        q = q.filter(KnowledgeScope.datasource_id == ds_id)
    return [_scope_out(s) for s in q.order_by(KnowledgeScope.id.desc()).all()]


def create_scope(db: Session, data: ScopeIn) -> dict:
    s = KnowledgeScope(
        datasource_id=data.datasource_id, scene=data.scene,
        included_tables=json.dumps(data.included_tables, ensure_ascii=False),
        description=data.description,
    )
    db.add(s)
    db.flush()
    return _scope_out(s)


def update_scope(db: Session, sid: int, data: ScopeIn) -> dict | None:
    s = db.get(KnowledgeScope, sid)
    if s is None:
        return None
    s.datasource_id = data.datasource_id
    s.scene = data.scene
    s.included_tables = json.dumps(data.included_tables, ensure_ascii=False)
    s.description = data.description
    db.flush()
    return _scope_out(s)


def delete_scope(db: Session, sid: int) -> None:
    s = db.get(KnowledgeScope, sid)
    if s:
        db.delete(s)
        db.flush()


# ---------- metrics ----------

def list_metrics(db: Session, ds_id: int | None = None) -> list[dict]:
    q = db.query(Metric)
    if ds_id is not None:
        q = q.filter(Metric.datasource_id == ds_id)
    return [_metric_out(m) for m in q.order_by(Metric.id.desc()).all()]


def create_metric(db: Session, data: MetricIn) -> dict:
    m = Metric(
        datasource_id=data.datasource_id, name=data.name,
        description=data.description, formula_sql=data.formula_sql,
        owner_table=data.owner_table, tags=json.dumps(data.tags, ensure_ascii=False),
    )
    db.add(m)
    db.flush()
    return _metric_out(m)


def update_metric(db: Session, mid: int, data: MetricIn) -> dict | None:
    m = db.get(Metric, mid)
    if m is None:
        return None
    m.datasource_id = data.datasource_id
    m.name = data.name
    m.description = data.description
    m.formula_sql = data.formula_sql
    m.owner_table = data.owner_table
    m.tags = json.dumps(data.tags, ensure_ascii=False)
    db.flush()
    return _metric_out(m)


def delete_metric(db: Session, mid: int) -> None:
    m = db.get(Metric, mid)
    if m:
        db.delete(m)
        db.flush()


# ---------- annotations ----------

def list_annotations(db: Session, ds_id: int | None = None,
                     table_name: str | None = None) -> list[dict]:
    q = db.query(TableAnnotation)
    if ds_id is not None:
        q = q.filter(TableAnnotation.datasource_id == ds_id)
    if table_name:
        q = q.filter(TableAnnotation.table_name == table_name)
    return [_ann_out(a) for a in q.order_by(TableAnnotation.id.desc()).all()]


def upsert_annotation(db: Session, data: AnnotationIn) -> dict:
    existing = db.query(TableAnnotation).filter(
        TableAnnotation.datasource_id == data.datasource_id,
        TableAnnotation.table_name == data.table_name,
        TableAnnotation.column_name == (data.column_name or ""),
    ).first()
    if existing:
        existing.comment = data.comment
        db.flush()
        return _ann_out(existing)
    a = TableAnnotation(
        datasource_id=data.datasource_id, table_name=data.table_name,
        column_name=data.column_name or "", comment=data.comment,
    )
    db.add(a)
    db.flush()
    return _ann_out(a)


def delete_annotation(db: Session, aid: int) -> None:
    a = db.get(TableAnnotation, aid)
    if a:
        db.delete(a)
        db.flush()


# ---------- knowledge search + index ----------

def knowledge_search(db: Session, data: KnowledgeSearchIn) -> list[dict]:
    embed = get_embedding_client(db)
    qv = embed.embed(data.question)
    hits = store.search(
        db, qv, datasource_id=data.datasource_id, top_k=data.top_k,
        min_similarity=data.min_similarity,
    )
    return [{"kind": h.kind, "key": h.key, "content": h.content,
             "similarity": round(h.similarity, 3), "meta": h.meta} for h in hits]


def reindex_datasource(db: Session, ds_id: int) -> dict:
    embed = get_embedding_client(db)
    report = index_datasource(db, ds_id, embed)
    return {"tables": report.tables, "columns": report.columns,
            "terminology": report.terminology, "few_shot": report.few_shot,
            "total": report.total}
