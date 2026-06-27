"""Auth + datasource schemas."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


class DataSourceIn(BaseModel):
    name: str
    type: str = Field(..., description="mysql | postgresql | sqlite")
    host: str = ""
    port: int = 0
    db_name: str = ""
    file_path: str = ""
    username: str = ""
    password: str = ""  # plaintext, encrypted on save
    read_only: bool = True
    scope_config: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class DataSourceUpdate(BaseModel):
    name: str | None = None
    host: str | None = None
    port: int | None = None
    db_name: str | None = None
    file_path: str | None = None
    username: str | None = None
    password: str | None = None
    read_only: bool | None = None
    scope_config: dict[str, Any] | None = None
    description: str | None = None


class DataSourceOut(BaseModel):
    id: int
    name: str
    type: str
    host: str
    port: int
    db_name: str
    file_path: str
    username: str
    read_only: bool
    scope_config: dict[str, Any] = Field(default_factory=dict)
    description: str = ""

    class Config:
        from_attributes = True


class TestResult(BaseModel):
    ok: bool
    message: str


class TreeNodeOut(BaseModel):
    id: str
    name: str
    type: str
    meta: dict[str, Any] = Field(default_factory=dict)
    children: list["TreeNodeOut"] = Field(default_factory=list)
