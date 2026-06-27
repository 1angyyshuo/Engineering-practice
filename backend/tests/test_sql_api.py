"""SQL workbench API tests: execute, gate, format, export, saved, history."""
from fastapi.testclient import TestClient


def test_execute_select(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/execute", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT COUNT(*) AS c FROM users"})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["rows"][0][0] == 5


def test_execute_dry_run(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/execute", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT 1", "dry_run": True})
    assert r.status_code == 200
    assert r.json()["dry_run"] is True


def test_execute_blocks_write(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/execute", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "DELETE FROM users"})
    assert r.status_code == 403


def test_row_limit_truncates(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/execute", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT * FROM orders", "row_limit": 2})
    assert r.status_code == 200
    assert r.json()["row_count"] == 2
    assert r.json()["truncated"] is True


def test_format(client, auth_headers):
    r = client.post("/api/sql/format", headers=auth_headers, json={"sql": "select 1 from t"})
    assert r.status_code == 200
    assert "SELECT" in r.json()["sql"]


def test_transpile(client, auth_headers):
    r = client.post("/api/sql/transpile", headers=auth_headers,
                    json={"sql": "SELECT * FROM t", "target": "mysql"})
    assert r.status_code == 200


def test_ai_explain(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/ai/explain", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT * FROM users", "action": "explain"})
    assert r.status_code == 200
    assert r.json()["text"]


def test_saved_crud(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/saved", headers=auth_headers, json={
        "name": "myq", "sql": "SELECT 1", "datasource_id": demo_ds_id, "pinned": True})
    assert r.status_code == 200
    sid = r.json()["id"]
    r = client.get("/api/sql/saved", headers=auth_headers)
    assert any(s["id"] == sid for s in r.json())
    r = client.post(f"/api/sql/saved/{sid}/pin", headers=auth_headers)
    assert r.json()["pinned"] is False
    r = client.delete(f"/api/sql/saved/{sid}", headers=auth_headers)
    assert r.json()["success"] is True


def test_history_recorded(client, auth_headers, demo_ds_id):
    client.post("/api/sql/execute", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT 1"})
    r = client.get("/api/sql/history", headers=auth_headers)
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_export_csv(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/export?fmt=csv", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT name FROM users"})
    assert r.status_code == 200
    assert "name" in r.text


def test_export_xlsx(client, auth_headers, demo_ds_id):
    r = client.post("/api/sql/export?fmt=xlsx", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "sql": "SELECT name FROM users"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument")
