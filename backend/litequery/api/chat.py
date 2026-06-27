"""Chat endpoints (incl. SSE streaming for agent Q&A)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from litequery.api import sse_gen
from litequery.core.auth import get_current_user
from litequery.db.base import get_db
from litequery.db.models import ChatSession
from litequery.schemas.chat import AskIn, CreateSessionIn
from litequery.services import chat as svc

router = APIRouter(prefix="/api/chat", tags=["chat"], dependencies=[Depends(get_current_user)])


@router.get("/sessions")
def list_sessions(ds_id: int | None = None, db: Session = Depends(get_db)):
    return svc.list_sessions(db, ds_id)


@router.post("/sessions")
def create_session(body: CreateSessionIn, db: Session = Depends(get_db)):
    try:
        out = svc.create_session(db, body.datasource_id, body.title)
        db.commit()
        return out
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/sessions/{sid}")
def get_session(sid: int, db: Session = Depends(get_db)):
    out = svc.get_session(db, sid)
    if out is None:
        raise HTTPException(404, "会话不存在")
    return out


@router.put("/sessions/{sid}")
def rename_session(sid: int, body: dict, db: Session = Depends(get_db)):
    out = svc.rename_session(db, sid, body.get("title", ""))
    if out is None:
        raise HTTPException(404, "会话不存在")
    db.commit()
    return out


@router.delete("/sessions/{sid}")
def delete_session(sid: int, db: Session = Depends(get_db)):
    svc.delete_session(db, sid)
    db.commit()
    return {"success": True}


@router.post("/sessions/{sid}/messages")
def send_message(sid: int, body: AskIn, db: Session = Depends(get_db)):
    """Stream agent events back via SSE."""
    if db.get(ChatSession, sid) is None:
        raise HTTPException(404, "会话不存在")
    return StreamingResponse(
        sse_gen(svc.ask(db, sid, body.question)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/recommended")
def recommended(body: dict, db: Session = Depends(get_db)):
    ds_id = int(body.get("datasource_id", 0))
    return {"questions": svc.recommend_questions(db, ds_id, int(body.get("top_k", 5)))}
