"""SQLAlchemy 2.0 models for LiteQuery metadata (stored in SQLite).

Covers §6 of the plan: data_source, ai_model, terminology, table_relation,
knowledge_scope, metric, table_annotation, chat_session, chat_message,
saved_query, eval_case, user, plus embedding_doc (the embedded vector store
payload) and app_setting.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Text as JSONText,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from litequery.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------- auth ----------

class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


# ---------- data source ----------

class DataSource(Base):
    __tablename__ = "data_source"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    type: Mapped[str] = mapped_column(String(16))  # mysql | postgresql | sqlite
    host: Mapped[str] = mapped_column(String(255), default="")
    port: Mapped[int] = mapped_column(Integer, default=0)
    db_name: Mapped[str] = mapped_column(String(128), default="")
    file_path: Mapped[str] = mapped_column(String(512), default="")  # sqlite only
    username: Mapped[str] = mapped_column(String(128), default="")
    encrypted_password: Mapped[str] = mapped_column(Text, default="")
    read_only: Mapped[bool] = mapped_column(Boolean, default=True)
    scope_config: Mapped[str] = mapped_column(Text, default="{}")  # JSON
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)


# ---------- AI models ----------

class AiModel(Base):
    __tablename__ = "ai_model"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16))  # text2sql | embedding
    base_url: Mapped[str] = mapped_column(String(255))
    model_name: Mapped[str] = mapped_column(String(128))
    encrypted_api_key: Mapped[str] = mapped_column(Text, default="")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    extra_config: Mapped[str] = mapped_column(Text, default="{}")  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


# ---------- semantic governance layer ----------

class Terminology(Base):
    __tablename__ = "terminology"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    term: Mapped[str] = mapped_column(String(128), index=True)
    aliases: Mapped[str] = mapped_column(Text, default="[]")  # JSON list
    mapping_sql: Mapped[str] = mapped_column(Text, default="")
    table_name: Mapped[str] = mapped_column(String(128), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class TableRelation(Base):
    __tablename__ = "table_relation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    from_table: Mapped[str] = mapped_column(String(128))
    to_table: Mapped[str] = mapped_column(String(128))
    join_type: Mapped[str] = mapped_column(String(16), default="inner")
    on_condition: Mapped[str] = mapped_column(Text)  # e.g. "orders.user_id = users.id"
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class KnowledgeScope(Base):
    __tablename__ = "knowledge_scope"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    scene: Mapped[str] = mapped_column(String(128), default="default")
    included_tables: Mapped[str] = mapped_column(Text, default="[]")  # JSON list
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class Metric(Base):
    __tablename__ = "metric"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    formula_sql: Mapped[str] = mapped_column(Text)  # the SELECT ... expression
    owner_table: Mapped[str] = mapped_column(String(128), default="")
    tags: Mapped[str] = mapped_column(Text, default="[]")  # JSON list
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class TableAnnotation(Base):
    __tablename__ = "table_annotation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    table_name: Mapped[str] = mapped_column(String(128), index=True)
    column_name: Mapped[str] = mapped_column(String(128), default="")  # "" = table comment
    comment: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)


# ---------- chat ----------

class ChatSession(Base):
    __tablename__ = "chat_session"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), default="New chat")
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("user.id"), default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)

    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


class ChatMessage(Base):
    __tablename__ = "chat_message"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(Integer, ForeignKey("chat_session.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user | assistant | tool
    content: Mapped[str] = mapped_column(Text, default="")
    sql_text: Mapped[str] = mapped_column(Text, default="")
    result_json: Mapped[str] = mapped_column(Text, default="")   # JSON rows snapshot
    chart_config: Mapped[str] = mapped_column(Text, default="{}")  # JSON chart spec
    steps_json: Mapped[str] = mapped_column(Text, default="[]")    # agent trace
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    session: Mapped[ChatSession] = relationship(back_populates="messages")


# ---------- workbench ----------

class SavedQuery(Base):
    __tablename__ = "saved_query"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    sql_text: Mapped[str] = mapped_column(Text)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class QueryHistory(Base):
    __tablename__ = "query_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    sql_text: Mapped[str] = mapped_column(Text)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    user_id: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, index=True)


# ---------- eval ----------

class EvalCase(Base):
    __tablename__ = "eval_case"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, ForeignKey("data_source.id"), index=True)
    question: Mapped[str] = mapped_column(Text)
    gold_sql: Mapped[str] = mapped_column(Text)
    tags: Mapped[str] = mapped_column(Text, default="[]")  # JSON list
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


# ---------- embeddings (embedded vector store payload) ----------

class EmbeddingDoc(Base):
    """One embedded chunk (table/field/terminology/few-shot) + its vector.

    Vectors are stored as JSON text for portability; similarity is computed in
    Python via numpy (see litequery.rag.store). Keeps the stack dependency-free.
    """
    __tablename__ = "embedding_doc"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    datasource_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # table|column|term|fewshot|metric
    key: Mapped[str] = mapped_column(String(255), index=True)  # e.g. "users" or "users.email"
    content: Mapped[str] = mapped_column(Text)                 # text that was embedded
    vector: Mapped[str] = mapped_column(Text, default="[]")    # JSON float list
    meta: Mapped[str] = mapped_column(Text, default="{}")      # JSON
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)


# ---------- generic settings ----------

class AppSetting(Base):
    __tablename__ = "app_setting"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


# ---------- helpers ----------

def parse_json_list(raw: str) -> list:
    if not raw:
        return []
    try:
        v = json.loads(raw)
        return v if isinstance(v, list) else []
    except Exception:
        return []


def parse_json_dict(raw: str) -> dict:
    if not raw:
        return {}
    try:
        v = json.loads(raw)
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}
