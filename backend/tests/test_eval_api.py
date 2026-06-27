"""Eval API tests."""
from fastapi.testclient import TestClient


def test_cases_seeded(client, auth_headers, demo_ds_id):
    r = client.get("/api/eval/cases", headers=auth_headers, params={"ds_id": demo_ds_id})
    assert r.status_code == 200
    assert len(r.json()) >= 6


def test_case_crud(client, auth_headers, demo_ds_id):
    r = client.post("/api/eval/cases", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "question": "测试问题",
        "gold_sql": "SELECT 1", "tags": ["t"]})
    assert r.status_code == 200
    cid = r.json()["id"]
    r = client.put(f"/api/eval/cases/{cid}", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "question": "测试问题2",
        "gold_sql": "SELECT 2", "tags": []})
    assert r.json()["question"] == "测试问题2"
    assert client.delete(f"/api/eval/cases/{cid}", headers=auth_headers).json()["success"]


def test_run_eval_accuracy(client, auth_headers, demo_ds_id):
    r = client.post("/api/eval/run", headers=auth_headers, json={"datasource_id": demo_ds_id})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 6
    assert body["passed"] >= 1
    assert 0.0 <= body["accuracy"] <= 1.0
    # every result entry has the required keys
    for entry in body["results"]:
        assert {"case_id", "question", "gold_sql", "pred_sql", "match"} <= entry.keys()
