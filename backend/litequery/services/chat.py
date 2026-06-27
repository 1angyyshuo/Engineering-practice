"""Chat sessions + agent-driven Q&A (streaming) + recommended questions."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Iterator

from sqlalchemy.orm import Session

from litequery.agent.loop import build_context, run_agent
from litequery.config import get_settings
from litequery.db.models import ChatMessage, ChatSession, DataSource, EvalCase


def _sess_out(s: ChatSession) -> dict:
    return {
        "id": s.id, "title": s.title, "datasource_id": s.datasource_id,
        "created_at": s.created_at.isoformat() if s.created_at else "",
        "updated_at": (s.updated_at.isoformat() if s.updated_at else ""),
    }


def _msg_out(m: ChatMessage) -> dict:
    try:
        result = json.loads(m.result_json) if m.result_json else None
    except Exception:
        result = None
    try:
        chart = json.loads(m.chart_config) if m.chart_config else {}
    except Exception:
        chart = {}
    try:
        steps = json.loads(m.steps_json) if m.steps_json else []
    except Exception:
        steps = []
    return {
        "id": m.id, "session_id": m.session_id, "role": m.role,
        "content": m.content, "sql": m.sql_text, "result": result,
        "chart": chart, "steps": steps, "error": m.error or "",
        "created_at": (m.created_at.isoformat() if m.created_at else ""),
    }


def create_session(db: Session, datasource_id: int, title: str = "新对话",
                   user_id: int = 1) -> dict:
    if db.get(DataSource, datasource_id) is None:
        raise ValueError("数据源不存在")
    s = ChatSession(title=title or "新对话", datasource_id=datasource_id, user_id=user_id)
    db.add(s)
    db.flush()
    return _sess_out(s)


def list_sessions(db: Session, datasource_id: int | None = None) -> list[dict]:
    q = db.query(ChatSession)
    if datasource_id is not None:
        q = q.filter(ChatSession.datasource_id == datasource_id)
    return [_sess_out(s) for s in q.order_by(ChatSession.id.desc()).all()]


def get_session(db: Session, sid: int) -> dict | None:
    s = db.get(ChatSession, sid)
    if s is None:
        return None
    out = _sess_out(s)
    out["messages"] = [_msg_out(m) for m in s.messages]
    return out


def delete_session(db: Session, sid: int) -> None:
    s = db.get(ChatSession, sid)
    if s:
        db.delete(s)
        db.flush()


def rename_session(db: Session, sid: int, title: str) -> dict | None:
    s = db.get(ChatSession, sid)
    if s is None:
        return None
    s.title = title
    db.flush()
    return _sess_out(s)


def recommend_questions(db: Session, datasource_id: int, top_k: int = 5) -> list[str]:
    """Deterministic recommendations: eval-case questions for the datasource,
    falling back to terminology terms."""
    cases = (
        db.query(EvalCase)
        .filter(EvalCase.datasource_id == datasource_id)
        .order_by(EvalCase.id.asc())
        .limit(top_k)
        .all()
    )
    out = [c.question for c in cases if c.question]
    if len(out) < top_k:
        from litequery.db.models import Terminology
        terms = (
            db.query(Terminology)
            .filter(Terminology.datasource_id == datasource_id,
                    Terminology.enabled.is_(True))
            .limit(top_k - len(out))
            .all()
        )
        out += [t.term for t in terms]
    return out[:top_k]


def ask(db: Session, sid: int, question: str, user_id: int = 1) -> Iterator[dict]:
    """Run the agent for one question; yield SSE events; persist messages."""
    s = db.get(ChatSession, sid)
    if s is None:
        yield {"event": "error", "data": {"message": "会话不存在"}}
        return
    ds = db.get(DataSource, s.datasource_id)
    if ds is None:
        yield {"event": "error", "data": {"message": "数据源不存在"}}
        return

    # persist user message
    user_msg = ChatMessage(session_id=sid, role="user", content=question)
    db.add(user_msg)
    db.flush()

    settings = get_settings()
    ctx = build_context(
        db, ds,
        row_limit=settings.row_limit,
        max_retry=settings.max_retry,
    )

    final = None
    data_payload = None
    chart_payload = None
    asst = ChatMessage(session_id=sid, role="assistant", content="")
    db.add(asst)
    db.flush()

    for ev in run_agent(ctx, question):
        if ev["event"] == "finish":
            final = ev["data"]
        elif ev["event"] == "data":
            data_payload = ev["data"]
        elif ev["event"] == "chart":
            chart_payload = ev["data"]
        yield ev

    # fill + persist assistant message
    if final is not None:
        asst.sql_text = final.get("sql", "")
        asst.steps_json = json.dumps(final.get("steps", []), ensure_ascii=False)
        asst.error = final.get("error", "")
        if data_payload is not None:
            asst.result_json = json.dumps({
                "columns": data_payload.get("columns", []),
                "rows": data_payload.get("rows", []),
                "row_count": data_payload.get("row_count", 0),
                "truncated": data_payload.get("truncated", False),
            }, ensure_ascii=False, default=str)
        if chart_payload is not None:
            asst.chart_config = json.dumps(chart_payload, ensure_ascii=False, default=str)
        if final.get("success"):
            asst.content = "已生成 SQL 并执行"
        else:
            asst.content = asst.error or "未能生成结果"

    # auto title from first question
    if s.title in ("", "新对话", "New chat"):
        s.title = (question or "")[:32]

    try:
        db.commit()
    except Exception:
        db.rollback()
