"""SQL workbench endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from litequery.core.auth import get_current_user
from litequery.core.sqlgate import SQLGateError
from litequery.db.base import get_db
from litequery.schemas.sql import (
    AiSqlIn,
    ExecuteIn,
    ExecuteOut,
    FormatIn,
    SavedQueryIn,
    SavedQueryOut,
    TranspileIn,
)
from litequery.services import sql as svc

router = APIRouter(prefix="/api/sql", tags=["sql"], dependencies=[Depends(get_current_user)])


@router.post("/execute")
def execute(body: ExecuteIn, db: Session = Depends(get_db)):
    try:
        res = svc.execute_sql(db, body.datasource_id, body.sql,
                              dry_run=body.dry_run, row_limit=body.row_limit)
        db.commit()
        return res
    except SQLGateError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.post("/format")
def format_(body: FormatIn):
    try:
        return {"sql": svc.do_format(body.sql, body.datasource_type)}
    except SQLGateError as e:
        raise HTTPException(400, str(e))


@router.post("/transpile")
def transpile_(body: TranspileIn):
    try:
        return {"sql": svc.do_transpile(body.sql, body.target, body.source)}
    except SQLGateError as e:
        raise HTTPException(400, str(e))


@router.post("/ai/{action}")
def ai(action: str, body: AiSqlIn, db: Session = Depends(get_db)):
    try:
        text = svc.ai_assist(db, body.datasource_id, body.sql, action, body.target)
        return {"text": text}
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/saved")
def list_saved(ds_id: int | None = Query(None), db: Session = Depends(get_db)):
    return [SavedQueryOut(id=s.id, name=s.name, sql=s.sql_text,
                          datasource_id=s.datasource_id, pinned=s.pinned)
            for s in svc.list_saved(db, ds_id)]


@router.post("/saved", response_model=SavedQueryOut)
def create_saved(body: SavedQueryIn, db: Session = Depends(get_db)):
    s = svc.save_query(db, body.name, body.sql, body.datasource_id, body.pinned)
    db.commit()
    return SavedQueryOut(id=s.id, name=s.name, sql=s.sql_text,
                         datasource_id=s.datasource_id, pinned=s.pinned)


@router.post("/saved/{sid}/pin", response_model=SavedQueryOut)
def pin_saved(sid: int, db: Session = Depends(get_db)):
    s = svc.toggle_pin(db, sid)
    if s is None:
        raise HTTPException(404, "查询不存在")
    db.commit()
    return SavedQueryOut(id=s.id, name=s.name, sql=s.sql_text,
                         datasource_id=s.datasource_id, pinned=s.pinned)


@router.delete("/saved/{sid}")
def delete_saved(sid: int, db: Session = Depends(get_db)):
    svc.delete_saved(db, sid)
    db.commit()
    return {"success": True}


@router.get("/history")
def history(ds_id: int | None = Query(None), limit: int = 100,
            db: Session = Depends(get_db)):
    out = []
    for h in svc.list_history(db, ds_id, limit):
        out.append({
            "id": h.id, "datasource_id": h.datasource_id, "sql": h.sql_text,
            "success": h.success, "row_count": h.row_count,
            "duration_ms": h.duration_ms, "error": h.error,
            "created_at": (h.created_at.isoformat() if h.created_at else ""),
        })
    return out


@router.post("/export")
def export(body: ExecuteIn, fmt: str = Query("csv", pattern="^(csv|json|xlsx)$"),
           db: Session = Depends(get_db)):
    res = svc.execute_sql(db, body.datasource_id, body.sql, row_limit=body.row_limit)
    db.commit()
    if not res.get("ok"):
        raise HTTPException(400, res.get("error", "执行失败"))
    columns = res["columns"]
    rows = res["rows"]
    if fmt == "csv":
        return StreamingResponse(
            iter([svc.export_csv(columns, rows)]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=result.csv"},
        )
    if fmt == "json":
        return StreamingResponse(
            iter([svc.export_json(columns, rows)]),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=result.json"},
        )
    data = svc.export_xlsx(columns, rows)
    return StreamingResponse(
        iter([data]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=result.xlsx"},
    )
