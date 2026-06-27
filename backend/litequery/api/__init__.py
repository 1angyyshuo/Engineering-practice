"""API layer (FastAPI routers)."""
from __future__ import annotations

import json
from typing import Any


def sse(event: str, data: Any) -> str:
    """Format one SSE message."""
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def sse_gen(events):
    for ev in events:
        yield sse(ev["event"], ev["data"])
