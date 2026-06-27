"""OpenAI-compatible HTTP client (chat completions + embeddings).

Works with any server exposing /v1/chat/completions and /v1/embeddings
(vLLM, TGI, FastAPI wrapper around your text2sql model, OpenAI, DeepSeek, etc.).
"""
from __future__ import annotations

from typing import Iterator

import httpx

from litequery.config import get_settings
from litequery.model_client.base import ModelClient


class OpenAICompatClient(ModelClient):
    name = "openai-compat"

    def __init__(self, base_url: str | None = None, api_key: str | None = None,
                 default_model: str | None = None, timeout: int | None = None):
        s = get_settings()
        self.base_url = (base_url or s.model_base_url).rstrip("/")
        self.api_key = api_key or s.model_api_key
        self.default_model = default_model or s.model_name
        self.timeout = timeout or s.model_timeout_seconds

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def chat(self, messages: list[dict], *, model: str | None = None,
             temperature: float = 0.0, max_tokens: int = 1024,
             stop: list[str] | None = None) -> str:
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if stop:
            payload["stop"] = stop
        with httpx.Client(timeout=self.timeout) as client:
            r = client.post(f"{self.base_url}/chat/completions",
                            json=payload, headers=self._headers())
            r.raise_for_status()
            data = r.json()
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"模型返回格式异常: {data}") from e

    def stream_chat(self, messages: list[dict], *, model: str | None = None,
                    temperature: float = 0.0, max_tokens: int = 1024,
                    stop: list[str] | None = None) -> Iterator[str]:
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if stop:
            payload["stop"] = stop
        with httpx.Client(timeout=self.timeout) as client:
            with client.stream("POST", f"{self.base_url}/chat/completions",
                               json=payload, headers=self._headers()) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    chunk = line[len("data:"):].strip()
                    if chunk == "[DONE]":
                        break
                    try:
                        import json
                        obj = json.loads(chunk)
                        delta = obj["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except Exception:
                        continue

    def embed(self, text: str, *, model: str | None = None) -> list[float]:
        s = get_settings()
        payload = {"model": model or s.embedding_name, "input": text}
        with httpx.Client(timeout=self.timeout) as client:
            r = client.post(f"{self.base_url}/embeddings",
                            json=payload, headers=self._headers())
            r.raise_for_status()
            data = r.json()
        try:
            return data["data"][0]["embedding"]
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"embedding 返回格式异常: {data}") from e
