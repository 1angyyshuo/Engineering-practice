"""Eval endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from litequery.core.auth import get_current_user
from litequery.db.base import get_db
from litequery.schemas.chat import EvalCaseIn
from litequery.services import eval as svc

router = APIRouter(prefix="/api/eval", tags=["eval"], dependencies=[Depends(get_current_user)])


@router.get("/cases")
def list_cases(ds_id: int | None = None, db: Session = Depends(get_db)):
    return svc.list_cases(db, ds_id)


@router.post("/cases")
def create_case(body: EvalCaseIn, db: Session = Depends(get_db)):
    out = svc.create_case(db, datasource_id=body.datasource_id, question=body.question,
                          gold_sql=body.gold_sql, tags=body.tags)
    db.commit()
    return out


@router.put("/cases/{cid}")
def update_case(cid: int, body: EvalCaseIn, db: Session = Depends(get_db)):
    out = svc.update_case(db, cid, question=body.question, gold_sql=body.gold_sql, tags=body.tags)
    if out is None:
        raise HTTPException(404, "用例不存在")
    db.commit()
    return out


@router.delete("/cases/{cid}")
def delete_case(cid: int, db: Session = Depends(get_db)):
    svc.delete_case(db, cid)
    db.commit()
    return {"success": True}


@router.post("/run")
def run(body: dict, db: Session = Depends(get_db)):
    ds_id = body.get("datasource_id")
    out = svc.run_eval(db, int(ds_id) if ds_id else None)
    db.commit()
    return out
