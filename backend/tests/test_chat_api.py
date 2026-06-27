"""Chat API tests (incl. SSE streaming)."""
from fastapi.testclient import TestClient


def _parse_sse(text: str) -> list[tuple[str, dict]]:
    import json
    out = []
    for block in text.split("\n\n"):
        if not block.strip():
            continue
        ev = ""
        data = ""
        for line in block.split("\n"):
            if line.startswith("event: "):
                ev = line[len("event: "):]
            elif line.startswith("data: "):
                data = line[len("data: "):]
        if ev and data:
            out.append((ev, json.loads(data)))
    return out


def test_create_and_list_session(client, auth_headers, demo_ds_id):
    r = client.post("/api/chat/sessions", headers=auth_headers,
                    json={"datasource_id": demo_ds_id, "title": "my chat"})
    assert r.status_code == 200
    sid = r.json()["id"]
    r = client.get("/api/chat/sessions", headers=auth_headers)
    assert any(s["id"] == sid for s in r.json())


def test_ask_streams_full_pipeline(client, auth_headers, demo_ds_id):
    r = client.post("/api/chat/sessions", headers=auth_headers,
                    json={"datasource_id": demo_ds_id, "title": "t"})
    sid = r.json()["id"]
    resp = client.post(f"/api/chat/sessions/{sid}/messages", headers=auth_headers,
                       json={"question": "各区域销售额"})
    assert resp.status_code == 200
    events = _parse_sse(resp.text)
    kinds = [e for e, _ in events]
    assert "step" in kinds
    assert "sql" in kinds
    assert "data" in kinds
    assert "chart" in kinds
    assert "finish" in kinds
    finish = [d for e, d in events if e == "finish"][0]
    assert finish["success"] is True


def test_session_history_persisted(client, auth_headers, demo_ds_id):
    r = client.post("/api/chat/sessions", headers=auth_headers,
                    json={"datasource_id": demo_ds_id, "title": "t"})
    sid = r.json()["id"]
    client.post(f"/api/chat/sessions/{sid}/messages", headers=auth_headers,
                json={"question": "用户总数"})
    r = client.get(f"/api/chat/sessions/{sid}", headers=auth_headers)
    msgs = r.json()["messages"]
    roles = [m["role"] for m in msgs]
    assert "user" in roles and "assistant" in roles
    asst = [m for m in msgs if m["role"] == "assistant"][0]
    assert asst["sql"].upper().startswith("SELECT")


def test_recommended(client, auth_headers, demo_ds_id):
    r = client.post("/api/chat/recommended", headers=auth_headers,
                    json={"datasource_id": demo_ds_id, "top_k": 5})
    assert r.status_code == 200
    assert len(r.json()["questions"]) >= 1
