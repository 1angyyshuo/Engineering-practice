"""Semantic-layer API tests."""
from fastapi.testclient import TestClient


def test_terminology_crud(client, auth_headers, demo_ds_id):
    # seeded terms exist
    r = client.get("/api/terminology", headers=auth_headers, params={"ds_id": demo_ds_id})
    assert r.status_code == 200
    assert any(t["term"] == "GMV" for t in r.json())
    # create
    r = client.post("/api/terminology", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "term": "复购率",
        "aliases": ["回购率"], "note": "再次下单用户占比", "mapping_sql": "",
        "table_name": "orders", "enabled": True})
    assert r.status_code == 200
    tid = r.json()["id"]
    # update
    r = client.put(f"/api/terminology/{tid}", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "term": "复购率", "aliases": [],
        "note": "updated", "mapping_sql": "", "table_name": "orders", "enabled": True})
    assert r.status_code == 200
    assert r.json()["note"] == "updated"
    # delete
    assert client.delete(f"/api/terminology/{tid}", headers=auth_headers).json()["success"]


def test_relations_seeded(client, auth_headers, demo_ds_id):
    r = client.get("/api/relations", headers=auth_headers, params={"ds_id": demo_ds_id})
    assert r.status_code == 200
    assert len(r.json()) >= 2


def test_metrics_seeded(client, auth_headers, demo_ds_id):
    r = client.get("/api/metrics", headers=auth_headers, params={"ds_id": demo_ds_id})
    assert any(m["name"] == "GMV" for m in r.json())


def test_scope_seeded(client, auth_headers, demo_ds_id):
    r = client.get("/api/knowledge-scopes", headers=auth_headers, params={"ds_id": demo_ds_id})
    assert len(r.json()) >= 1
    assert "users" in r.json()[0]["included_tables"]


def test_annotation_upsert(client, auth_headers, demo_ds_id):
    r = client.post("/api/annotations", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "table_name": "orders",
        "column_name": "amount", "comment": "订单金额（元）"})
    assert r.status_code == 200
    aid = r.json()["id"]
    # upsert again updates
    r = client.post("/api/annotations", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "table_name": "orders",
        "column_name": "amount", "comment": "订单金额"})
    assert r.json()["id"] == aid
    assert r.json()["comment"] == "订单金额"


def test_knowledge_search(client, auth_headers, demo_ds_id):
    r = client.post("/api/knowledge/search", headers=auth_headers, json={
        "datasource_id": demo_ds_id, "question": "销售额 GMV", "top_k": 3})
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_reindex(client, auth_headers, demo_ds_id):
    r = client.post("/api/knowledge/reindex", headers=auth_headers,
                    json={"datasource_id": demo_ds_id})
    assert r.status_code == 200
    assert r.json()["total"] > 0
