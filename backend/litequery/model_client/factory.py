"""Choose the right model client from settings / AiModel table."""
from __future__ import annotations

from sqlalchemy.orm import Session

from litequery.config import get_settings
from litequery.core.security import decrypt_value
from litequery.db.models import AiModel
from litequery.model_client.base import ModelClient
from litequery.model_client.mock import MockModelClient
from litequery.model_client.openai_compat import OpenAICompatClient


def _resolve_from_db(db: Session | None, kind: str) -> OpenAICompatClient | None:
    if db is None:
        return None
    try:
        m = (
            db.query(AiModel)
            .filter(AiModel.kind == kind, AiModel.is_default.is_(True))
            .order_by(AiModel.id.desc())
            .first()
        )
    except Exception:
        return None
    if m is None or m.is_mock:
        return None
    if not m.base_url:
        return None
    return OpenAICompatClient(
        base_url=m.base_url,
        api_key=decrypt_value(m.encrypted_api_key),
        default_model=m.model_name,
    )


def get_text2sql_client(db: Session | None = None) -> ModelClient:
    s = get_settings()
    client = _resolve_from_db(db, "text2sql")
    if client is not None:
        return client
    if s.mock_model:
        return MockModelClient()
    return OpenAICompatClient(
        base_url=s.model_base_url,
        api_key=s.model_api_key,
        default_model=s.model_name,
    )


def get_embedding_client(db: Session | None = None) -> ModelClient:
    s = get_settings()
    client = _resolve_from_db(db, "embedding")
    if client is not None:
        return client
    if s.mock_model:
        return MockModelClient()
    return OpenAICompatClient(
        base_url=s.model_base_url,
        api_key=s.model_api_key,
        default_model=s.embedding_name,
    )
