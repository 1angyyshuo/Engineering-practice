"""Dialect base types & ABC.

A Dialect knows how to: build a SQLAlchemy URL, reflect the object tree
(schemas → tables → columns), retrieve a table's structure, and execute SQL.
Reflection leans on SQLAlchemy's inspector so most logic is shared; each
dialect only customises URL building + schema/comment semantics.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.engine import Engine


@dataclass
class ConnectParams:
    db_type: str               # mysql | postgresql | sqlite
    host: str = ""
    port: int = 0
    db_name: str = ""
    file_path: str = ""        # sqlite only
    username: str = ""
    password: str = ""
    read_only: bool = True


@dataclass
class ColumnInfo:
    name: str
    type: str
    nullable: bool = True
    primary_key: bool = False
    default: str | None = None
    comment: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "nullable": self.nullable,
            "primary_key": self.primary_key,
            "default": self.default,
            "comment": self.comment,
        }


@dataclass
class TableInfo:
    schema: str | None
    name: str
    full_name: str             # schema-qualified if applicable
    kind: str = "table"        # table | view
    row_count: int | None = None
    comment: str = ""
    columns: list[ColumnInfo] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "schema": self.schema,
            "name": self.name,
            "full_name": self.full_name,
            "kind": self.kind,
            "row_count": self.row_count,
            "comment": self.comment,
            "columns": [c.to_dict() for c in self.columns],
        }


@dataclass
class ExecuteResult:
    columns: list[dict] = field(default_factory=list)  # {name, type}
    rows: list[list] = field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    duration_ms: int = 0
    message: str = ""
    ok: bool = True
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "columns": self.columns,
            "rows": self.rows,
            "row_count": self.row_count,
            "truncated": self.truncated,
            "duration_ms": self.duration_ms,
            "message": self.message,
            "ok": self.ok,
            "error": self.error,
        }


@dataclass
class TreeNode:
    id: str
    name: str
    type: str                  # datasource | schema | table | view | column
    children: list["TreeNode"] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "meta": self.meta,
            "children": [c.to_dict() for c in self.children],
        }


class Dialect(ABC):
    db_type: str = "abstract"

    @abstractmethod
    def build_url(self, p: ConnectParams) -> str: ...

    @abstractmethod
    def default_schema(self) -> str | None: ...

    @abstractmethod
    def list_schemas(self, engine: Engine) -> list[str]: ...

    @abstractmethod
    def list_tables(self, engine: Engine, schema: str | None) -> list[TableInfo]: ...

    @abstractmethod
    def reflect_table(self, engine: Engine, table: str, schema: str | None) -> TableInfo: ...

    @abstractmethod
    def supports_comments(self) -> bool: ...

    def build_ddl(self, info: TableInfo) -> str:
        """Synthesise a portable CREATE TABLE for prompt context."""
        cols = []
        for c in info.columns:
            parts = [f'"{c.name}"', c.type]
            if c.primary_key:
                parts.append("PRIMARY KEY")
            if not c.nullable:
                parts.append("NOT NULL")
            if c.default is not None:
                parts.append(f"DEFAULT {c.default}")
            if c.comment:
                parts.append(f"-- {c.comment}")
            cols.append("  " + " ".join(parts))
        body = ",\n".join(cols)
        header = f"-- {info.comment}\n" if info.comment else ""
        return f"{header}CREATE TABLE {info.full_name} (\n{body}\n);"
