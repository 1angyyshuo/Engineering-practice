"""Pytest fixtures: fresh metadata DB + demo-seeded FastAPI client per test."""
from __future__ import annotations

import os
import tempfile

import pytest


def _reset_env(data_dir: str, seed_demo: bool, mock: bool = True) -> None:
    os.environ["LITEQUERY_DATA_DIR"] = data_dir
    os.environ["LITEQUERY_MOCK_MODEL"] = "true" if mock else "false"
    os.environ["LITEQUERY_SEED_DEMO"] = "true" if seed_demo else "false"
    from litequery.config import reset_settings_cache
    from litequery.db.base import reset_engine
    from litequery.dialects._common import dispose_all
    reset_settings_cache()
    reset_engine()
    dispose_all()


@pytest.fixture
def app():
    """Fresh app, demo seeded."""
    data_dir = tempfile.mkdtemp(prefix="lqtest_")
    _reset_env(data_dir, seed_demo=True)
    from litequery.main import create_app
    application = create_app()
    yield application


@pytest.fixture
def clean_app():
    """Fresh app, no demo seed (empty DB)."""
    data_dir = tempfile.mkdtemp(prefix="lqclean_")
    _reset_env(data_dir, seed_demo=False)
    from litequery.main import create_app
    application = create_app()
    yield application


@pytest.fixture
def client(app):
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c


@pytest.fixture
def clean_client(clean_app):
    from fastapi.testclient import TestClient
    with TestClient(clean_app) as c:
        yield c


@pytest.fixture
def auth_headers(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def demo_ds_id(client, auth_headers):
    r = client.get("/api/datasources", headers=auth_headers)
    assert r.status_code == 200
    ds = r.json()[0]
    return ds["id"]
