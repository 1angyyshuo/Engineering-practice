"""Datasource API tests."""
from fastapi.testclient import TestClient


def test_list_seeded_demo(client, auth_headers, demo_ds_id):
    r = client.get("/api/datasources", headers=auth_headers)
    assert r.status_code == 200
    names = [d["name"] for d in r.json()]
    assert "demo-sales" in names


def test_tree(client, auth_headers, demo_ds_id):
    r = client.get(f"/api/datasources/{demo_ds_id}/tree", headers=auth_headers)
    assert r.status_code == 200
    names = [c["name"] for c in r.json()["children"]]
    assert {"users", "orders", "products"} <= set(names)


def test_table_schema(client, auth_headers, demo_ds_id):
    r = client.get(f"/api/datasources/{demo_ds_id}/tables/users/schema", headers=auth_headers)
    assert r.status_code == 200
    cols = [c["name"] for c in r.json()["columns"]]
    assert "vip_level" in cols


def test_create_and_test_sqlite_datasource(clean_client, auth_headers):
    import os, tempfile
    fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
    import sqlite3
    c = sqlite3.connect(path); c.execute("CREATE TABLE t (id INT)"); c.commit(); c.close()
    body = {"name": "tmp", "type": "sqlite", "file_path": path,
            "read_only": True, "password": ""}
    r = clean_client.post("/api/datasources", headers=auth_headers, json=body)
    assert r.status_code == 200, r.text
    ds_id = r.json()["id"]
    r = clean_client.post(f"/api/datasources/{ds_id}/test", headers=auth_headers)
    assert r.json()["ok"] is True
    os.unlink(path)


def test_connection_test_bad_credentials(clean_client, auth_headers):
    body = {"name": "bad", "type": "mysql", "host": "127.0.0.1", "port": 1,
            "db_name": "x", "username": "u", "password": "p", "read_only": True}
    r = clean_client.post("/api/datasources/test", headers=auth_headers, json=body)
    assert r.json()["ok"] is False
