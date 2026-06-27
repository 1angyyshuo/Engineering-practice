"""Semantic-layer schemas (terminology / relation / scope / metric / annotation)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class TerminologyIn(BaseModel):
    datasource_id: int
    term: str
    aliases: list[str] = Field(default_factory=list)
    mapping_sql: str = ""
    table_name: str = ""
    note: str = ""
    enabled: bool = True


class TerminologyOut(BaseModel):
    id: int
    datasource_id: int
    term: str
    aliases: list[str] = Field(default_factory=list)
    mapping_sql: str = ""
    table_name: str = ""
    note: str = ""
    enabled: bool = True


class RelationIn(BaseModel):
    datasource_id: int
    from_table: str
    to_table: str
    join_type: str = "inner"
    on_condition: str
    note: str = ""


class RelationOut(BaseModel):
    id: int
    datasource_id: int
    from_table: str
    to_table: str
    join_type: str
    on_condition: str
    note: str = ""


class ScopeIn(BaseModel):
    datasource_id: int
    scene: str = "default"
    included_tables: list[str] = Field(default_factory=list)
    description: str = ""


class ScopeOut(BaseModel):
    id: int
    datasource_id: int
    scene: str
    included_tables: list[str] = Field(default_factory=list)
    description: str = ""


class MetricIn(BaseModel):
    datasource_id: int
    name: str
    description: str = ""
    formula_sql: str
    owner_table: str = ""
    tags: list[str] = Field(default_factory=list)


class MetricOut(BaseModel):
    id: int
    datasource_id: int
    name: str
    description: str = ""
    formula_sql: str
    owner_table: str = ""
    tags: list[str] = Field(default_factory=list)


class AnnotationIn(BaseModel):
    datasource_id: int
    table_name: str
    column_name: str = ""
    comment: str = ""


class AnnotationOut(BaseModel):
    id: int
    datasource_id: int
    table_name: str
    column_name: str
    comment: str


class KnowledgeSearchIn(BaseModel):
    datasource_id: int
    question: str
    top_k: int = 6
    min_similarity: float = 0.0


class IndexIn(BaseModel):
    datasource_id: int
