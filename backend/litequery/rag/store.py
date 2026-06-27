"""Vector store backed by the embedding_doc table + numpy cosine."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Iterable

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from litequery.db.models import EmbeddingDoc


@dataclass
class Hit:
    id: int
    kind: str
    key: str
    content: str
    similarity: float
    meta: dict


def _to_vec(raw: str) -> np.ndarray:
    try:
        v = json.loads(raw) if raw else []
    except Exception:
        v = []
    return np.asarray(v, dtype=np.float32)


def _norm(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


def upsert_doc(
    db: Session,
    datasource_id: int,
    kind: str,
    key: str,
    content: str,
    vector: list[float],
    meta: dict | None = None,
) -> EmbeddingDoc:
    existing = (
        db.query(EmbeddingDoc)
        .filter(
            EmbeddingDoc.datasource_id == datasource_id,
            EmbeddingDoc.kind == kind,
            EmbeddingDoc.key == key,
        )
        .first()
    )
    payload = json.dumps(vector) if vector else "[]"
    meta_json = json.dumps(meta or {}, ensure_ascii=False)
    if existing:
        existing.content = content
        existing.vector = payload
        existing.meta = meta_json
        return existing
    doc = EmbeddingDoc(
        datasource_id=datasource_id,
        kind=kind,
        key=key,
        content=content,
        vector=payload,
        meta=meta_json,
    )
    db.add(doc)
    db.flush()
    return doc


def search(
    db: Session,
    query_vector: list[float],
    *,
    datasource_id: int | None = None,
    kinds: Iterable[str] | None = None,
    top_k: int = 5,
    min_similarity: float = 0.0,
) -> list[Hit]:
    q = select(EmbeddingDoc)
    if datasource_id is not None:
        q = q.where(EmbeddingDoc.datasource_id == datasource_id)
    if kinds:
        q = q.where(EmbeddingDoc.kind.in_(list(kinds)))
    rows = db.execute(q).scalars().all()
    if not rows:
        return []
    qv = _norm(_to_vec(json.dumps(query_vector)))
    scored: list[tuple[float, EmbeddingDoc]] = []
    for r in rows:
        rv = _to_vec(r.vector)
        if rv.size == 0 or rv.size != qv.size:
            continue
        sim = float(np.dot(_norm(rv), qv))
        if sim >= min_similarity:
            scored.append((sim, r))
    scored.sort(key=lambda t: t[0], reverse=True)
    out: list[Hit] = []
    for sim, r in scored[:top_k]:
        try:
            meta = json.loads(r.meta) if r.meta else {}
        except Exception:
            meta = {}
        out.append(Hit(id=r.id, kind=r.kind, key=r.key, content=r.content,
                       similarity=sim, meta=meta))
    return out


def delete_for_datasource(db: Session, datasource_id: int) -> int:
    rows = db.query(EmbeddingDoc).filter(EmbeddingDoc.datasource_id == datasource_id).all()
    for r in rows:
        db.delete(r)
    return len(rows)


def delete_doc(db: Session, datasource_id: int, kind: str, key: str) -> None:
    r = (
        db.query(EmbeddingDoc)
        .filter(
            EmbeddingDoc.datasource_id == datasource_id,
            EmbeddingDoc.kind == kind,
            EmbeddingDoc.key == key,
        )
        .first()
    )
    if r:
        db.delete(r)


def count(db: Session, datasource_id: int | None = None) -> int:
    q = select(EmbeddingDoc)
    if datasource_id is not None:
        q = q.where(EmbeddingDoc.datasource_id == datasource_id)
    return len(list(db.execute(q).scalars()))
