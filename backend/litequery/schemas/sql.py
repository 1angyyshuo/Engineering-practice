"""SQL workbench schemas."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ExecuteIn(BaseModel):
    datasource_id: int
    sql: str
    dry_run: bool = False
    row_limit: int | None = None


class FormatIn(BaseModel):
    sql: str
    datasource_type: str | None = None


class TranspileIn(BaseModel):
    sql: str
    target: str
    source: str | None = None


class AiSqlIn(BaseModel):
    datasource_id: int
    sql: str
    action: str = Field(..., description="explain | optimize | convert")
    target: str | None = None


class ExecuteOut(BaseModel):
    columns: list[dict] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    duration_ms: int = 0
    message: str = ""
    ok: bool = True
    error: str = ""


class SavedQueryIn(BaseModel):
    name: str
    sql: str
    datasource_id: int
    pinned: bool = False


class SavedQueryOut(BaseModel):
    id: int
    name: str
    sql: str
    datasource_id: int
    pinned: bool

    class Config:
        from_attributes = True


class HistoryOut(BaseModel):
    id: int
    datasource_id: int
    sql: str
    success: bool
    row_count: int
    duration_ms: int
    error: str = ""
    created_at: str = ""

    class Config:
        from_attributes = True
