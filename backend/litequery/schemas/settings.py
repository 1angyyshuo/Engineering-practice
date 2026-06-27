"""Settings + AI-model schemas."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class AiModelIn(BaseModel):
    name: str
    kind: str  # text2sql | embedding
    base_url: str = ""
    model_name: str = ""
    api_key: str = ""
    is_default: bool = False
    is_mock: bool = False
    extra_config: dict[str, Any] = {}


class AiModelOut(BaseModel):
    id: int
    name: str
    kind: str
    base_url: str
    model_name: str
    is_default: bool
    is_mock: bool
    extra_config: dict[str, Any] = {}


class SettingsIn(BaseModel):
    settings: dict[str, Any]
