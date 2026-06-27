"""Model client interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator


class ModelClient(ABC):
    """A minimal text2sql/embedding client.

    messages: [{"role": "system"|"user"|"assistant", "content": "..."}]
    """

    name: str = "base"

    @abstractmethod
    def chat(self, messages: list[dict], *, model: str | None = None,
             temperature: float = 0.0, max_tokens: int = 1024,
             stop: list[str] | None = None) -> str:
        """Return the assistant text for the given messages."""

    def stream_chat(self, messages: list[dict], *, model: str | None = None,
                    temperature: float = 0.0, max_tokens: int = 1024,
                    stop: list[str] | None = None) -> Iterator[str]:
        """Yield text chunks. Default: one chunk = full chat()."""
        yield self.chat(messages, model=model, temperature=temperature,
                        max_tokens=max_tokens, stop=stop)

    @abstractmethod
    def embed(self, text: str, *, model: str | None = None) -> list[float]:
        """Return an embedding vector for the text."""
