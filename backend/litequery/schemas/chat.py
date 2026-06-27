"""Chat + eval schemas."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CreateSessionIn(BaseModel):
    datasource_id: int
    title: str = "新对话"


class SessionOut(BaseModel):
    id: int
    title: str
    datasource_id: int
    created_at: str = ""
    updated_at: str = ""


class MessageOut(BaseModel):
    id: int
    session_id: int
    role: str
    content: str = ""
    sql: str = ""
    result: Any | None = None
    chart: dict[str, Any] = Field(default_factory=dict)
    steps: list[dict] = Field(default_factory=list)
    error: str = ""
    created_at: str = ""


class AskIn(BaseModel):
    question: str


class RecommendedIn(BaseModel):
    datasource_id: int
    top_k: int = 5


class EvalCaseIn(BaseModel):
    datasource_id: int
    question: str
    gold_sql: str
    tags: list[str] = Field(default_factory=list)


class EvalCaseOut(BaseModel):
    id: int
    datasource_id: int
    question: str
    gold_sql: str
    tags: list[str] = Field(default_factory=list)


class EvalRunIn(BaseModel):
    datasource_id: int | None = None
