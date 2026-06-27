"""Deterministic, fully-offline mock text2sql + embedding client.

Used when LITEQUERY_MOCK_MODEL=true (the default). No HTTP, no external deps,
fully deterministic — so tests are reproducible and the app runs out of the box.

Behaviour:
- embed(text): stable hash-based feature vector (dim = settings.embedding_dim).
- chat(messages): rule-based NL2SQL. If the last user message matches a
  question pattern registered via register_sql(), returns that SQL. Otherwise
  falls back to a best-effort generic SELECT.

The agent layer calls this exactly like the real OpenAI-compatible client, so
switching to a real model later requires no agent changes — just flip the
config flag / set a real base_url.
"""
from __future__ import annotations

import hashlib
import re
from typing import Iterator

import numpy as np

from litequery.config import get_settings
from litequery.model_client.base import ModelClient

# question-substring -> SQL. Populated by the seed step for the demo dataset,
# and overridable from tests.
_RULES: list[tuple[str, str]] = []


def register_sql(question_substring: str, sql: str) -> None:
    """Register a deterministic answer for any question containing the substring."""
    _RULES.append((question_substring.lower(), sql.strip()))


def clear_rules() -> None:
    _RULES.clear()


def _extract_question(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return m.get("content", "")
    return ""


def _tokenize_for_embed(text: str) -> list[str]:
    """Latin words + CJK character unigrams + bigrams, so similar Chinese
    questions overlap in their hashed vectors."""
    tokens: list[str] = []
    # latin / digit runs
    for m in re.findall(r"[A-Za-z0-9_]+", text):
        tokens.append(m.lower())
    # CJK characters individually + adjacent bigrams
    cjk = re.findall(r"[一-鿿]", text)
    tokens.extend(cjk)
    for a, b in zip(cjk, cjk[1:]):
        tokens.append(a + b)
    return tokens


def _extract_tables(text: str) -> list[str]:
    names = re.findall(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`"\[]?([\w]+)[`"\]]?', text, re.IGNORECASE)
    # dedupe preserve order
    seen: set[str] = set()
    out: list[str] = []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out


class MockModelClient(ModelClient):
    name = "mock"

    def chat(self, messages: list[dict], *, model: str | None = None,
             temperature: float = 0.0, max_tokens: int = 1024,
             stop: list[str] | None = None) -> str:
        question = _extract_question(messages)
        ql = question.lower()
        for sub, sql in _RULES:
            if sub and sub in ql:
                return sql
        return self._fallback_sql(question)

    def stream_chat(self, messages: list[dict], **kw) -> Iterator[str]:
        # stream token-ish chunks for UI realism
        text = self.chat(messages, **{k: v for k, v in kw.items()
                                      if k in ("model", "temperature", "max_tokens", "stop")})
        # emit word by word
        parts = text.split(" ")
        for i, p in enumerate(parts):
            yield (p + (" " if i < len(parts) - 1 else ""))

    def embed(self, text: str, *, model: str | None = None) -> list[float]:
        dim = get_settings().embedding_dim
        vec = np.zeros(dim, dtype=np.float32)
        for tok in _tokenize_for_embed(text):
            h = hashlib.md5(tok.encode("utf-8")).digest()
            idx = int.from_bytes(h[:4], "little") % dim
            sign = 1.0 if (h[4] & 1) == 0 else -1.0
            vec[idx] += sign
        n = float(np.linalg.norm(vec))
        if n > 0:
            vec = vec / n
        return vec.tolist()

    # ---- fallback NL2SQL (very small rule engine) ----

    def _fallback_sql(self, question: str) -> str:
        q = question.lower()
        tables = _extract_tables(question)
        primary = tables[0] if tables else "unknown_table"

        wants_count = any(w in q for w in ["多少", "数量", "count", "how many", "几个"])
        wants_sum = any(w in q for w in ["总额", "总和", "总计", "sum", "total", "销售额", "amount"])
        wants_group = any(w in q for w in ["各", "每个", "按", "group", "分别", "each", "by"])

        # crude join detection: mention 2+ tables
        if len(tables) >= 2 and (wants_count or wants_sum or wants_group):
            cols = ", ".join(tables[:2])
            return (
                f"SELECT {tables[0]}.*, COUNT(*) AS cnt "
                f"FROM {tables[0]} JOIN {tables[1]} ON {tables[0]}.id = {tables[1]}.id "
                f"GROUP BY {tables[0]}.id LIMIT 50"
            )
        if wants_count:
            return f"SELECT COUNT(*) AS cnt FROM {primary}"
        if wants_sum:
            return f"SELECT SUM(amount) AS total FROM {primary}"
        return f"SELECT * FROM {primary} LIMIT 50"
