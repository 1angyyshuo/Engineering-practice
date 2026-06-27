"""Semantic-layer endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from litequery.core.auth import get_current_user
from litequery.db.base import get_db
from litequery.db.models import DataSource
from litequery.schemas.semantic import (
    AnnotationIn,
    KnowledgeSearchIn,
    MetricIn,
    RelationIn,
    ScopeIn,
    TerminologyIn,
)
from litequery.services import semantic as svc

router = APIRouter(tags=["semantic"], dependencies=[Depends(get_current_user)])


# ---- terminology ----
term = APIRouter(prefix="/api/terminology", tags=["terminology"],
                 dependencies=[Depends(get_current_user)])


@term.get("")
def term_list(ds_id: int | None = None, db: Session = Depends(get_db)):
    return svc.list_terminology(db, ds_id)


@term.post("")
def term_create(body: TerminologyIn, db: Session = Depends(get_db)):
    out = svc.create_terminology(db, body)
    db.commit()
    return out


@term.put("/{tid}")
def term_update(tid: int, body: TerminologyIn, db: Session = Depends(get_db)):
    out = svc.update_terminology(db, tid, body)
    if out is None:
        raise HTTPException(404, "术语不存在")
    db.commit()
    return out


@term.delete("/{tid}")
def term_delete(tid: int, db: Session = Depends(get_db)):
    svc.delete_terminology(db, tid)
    db.commit()
    return {"success": True}


# ---- relations ----
rel = APIRouter(prefix="/api/relations", tags=["relations"],
                dependencies=[Depends(get_current_user)])


@rel.get("")
def rel_list(ds_id: int | None = None, db: Session = Depends(get_db)):
    return svc.list_relations(db, ds_id)


@rel.post("")
def rel_create(body: RelationIn, db: Session = Depends(get_db)):
    out = svc.create_relation(db, body)
    db.commit()
    return out


@rel.put("/{rid}")
def rel_update(rid: int, body: RelationIn, db: Session = Depends(get_db)):
    out = svc.update_relation(db, rid, body)
    if out is None:
        raise HTTPException(404, "关系不存在")
    db.commit()
    return out


@rel.delete("/{rid}")
def rel_delete(rid: int, db: Session = Depends(get_db)):
    svc.delete_relation(db, rid)
    db.commit()
    return {"success": True}


# ---- knowledge scope ----
scope = APIRouter(prefix="/api/knowledge-scopes", tags=["knowledge-scope"],
                  dependencies=[Depends(get_current_user)])


@scope.get("")
def scope_list(ds_id: int | None = None, db: Session = Depends(get_db)):
    return svc.list_scopes(db, ds_id)


@scope.post("")
def scope_create(body: ScopeIn, db: Session = Depends(get_db)):
    out = svc.create_scope(db, body)
    db.commit()
    return out


@scope.put("/{sid}")
def scope_update(sid: int, body: ScopeIn, db: Session = Depends(get_db)):
    out = svc.update_scope(db, sid, body)
    if out is None:
        raise HTTPException(404, "知识范围不存在")
    db.commit()
    return out


@scope.delete("/{sid}")
def scope_delete(sid: int, db: Session = Depends(get_db)):
    svc.delete_scope(db, sid)
    db.commit()
    return {"success": True}


# ---- metrics ----
metric = APIRouter(prefix="/api/metrics", tags=["metrics"],
                   dependencies=[Depends(get_current_user)])


@metric.get("")
def metric_list(ds_id: int | None = None, db: Session = Depends(get_db)):
    return svc.list_metrics(db, ds_id)


@metric.post("")
def metric_create(body: MetricIn, db: Session = Depends(get_db)):
    out = svc.create_metric(db, body)
    db.commit()
    return out


@metric.put("/{mid}")
def metric_update(mid: int, body: MetricIn, db: Session = Depends(get_db)):
    out = svc.update_metric(db, mid, body)
    if out is None:
        raise HTTPException(404, "指标不存在")
    db.commit()
    return out


@metric.delete("/{mid}")
def metric_delete(mid: int, db: Session = Depends(get_db)):
    svc.delete_metric(db, mid)
    db.commit()
    return {"success": True}


# ---- annotations ----
ann = APIRouter(prefix="/api/annotations", tags=["annotations"],
                dependencies=[Depends(get_current_user)])


@ann.get("")
def ann_list(ds_id: int | None = None, table_name: str | None = None,
             db: Session = Depends(get_db)):
    return svc.list_annotations(db, ds_id, table_name)


@ann.post("")
def ann_upsert(body: AnnotationIn, db: Session = Depends(get_db)):
    out = svc.upsert_annotation(db, body)
    db.commit()
    return out


@ann.delete("/{aid}")
def ann_delete(aid: int, db: Session = Depends(get_db)):
    svc.delete_annotation(db, aid)
    db.commit()
    return {"success": True}


# ---- knowledge search + reindex ----
knowledge = APIRouter(prefix="/api/knowledge", tags=["knowledge"],
                      dependencies=[Depends(get_current_user)])


@knowledge.post("/search")
def knowledge_search(body: KnowledgeSearchIn, db: Session = Depends(get_db)):
    return svc.knowledge_search(db, body)


@knowledge.post("/reindex")
def knowledge_reindex(body: dict, db: Session = Depends(get_db)):
    ds_id = int(body.get("datasource_id", 0))
    if db.get(DataSource, ds_id) is None:
        raise HTTPException(404, "数据源不存在")
    out = svc.reindex_datasource(db, ds_id)
    db.commit()
    return out


router.include_router(term)
router.include_router(rel)
router.include_router(scope)
router.include_router(metric)
router.include_router(ann)
router.include_router(knowledge)
