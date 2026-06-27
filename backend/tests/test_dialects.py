"""SQLite dialect live tests (MySQL/PG gated on env vars below)."""
import os
import sqlite3
import tempfile

import pytest

from litequery.dialects.base import ConnectParams
from litequery.dialects.registry import get_dialect, supported_types


@pytest.fixture
def biz_sqlite():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    c = sqlite3.connect(path)
    c.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, region TEXT);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, amount REAL);
        INSERT INTO users VALUES (1,'Alice','华东'),(2,'Bob','华南');
        INSERT INTO orders VALUES (1,1,100),(2,1,50),(3,2,200);
        """
    )
    c.commit()
    c.close()
    yield path
    os.unlink(path)


def test_supported_types():
    assert set(supported_types()) == {"mysql", "postgresql", "sqlite"}


def test_sqlite_test_tree_schema_execute(biz_sqlite):
    d = get_dialect("sqlite")
    p = ConnectParams(db_type="sqlite", file_path=biz_sqlite, read_only=True)
    ok, msg = d.test(p)
    assert ok, msg

    eng = d.create_engine(p)
    tables = [t.name for t in d.list_tables(eng, None)]
    assert set(tables) == {"users", "orders"}

    u = d.reflect_table(eng, "users", None)
    assert any(col.name == "id" and col.primary_key for col in u.columns)

    ddl = d.build_ddl(u)
    assert "CREATE TABLE users" in ddl

    res = d.execute(p, "SELECT region, SUM(amount) s FROM orders o JOIN users u ON o.user_id=u.id GROUP BY region", 100)
    assert res.ok
    assert res.row_count == 2


def test_sqlite_row_limit_truncation(biz_sqlite):
    d = get_dialect("sqlite")
    p = ConnectParams(db_type="sqlite", file_path=biz_sqlite, read_only=True)
    res = d.execute(p, "SELECT * FROM orders", 2)
    assert res.ok
    assert res.row_count == 2
    assert res.truncated is True


def test_sqlite_readonly_uri_rejects_write(biz_sqlite):
    d = get_dialect("sqlite")
    p = ConnectParams(db_type="sqlite", file_path=biz_sqlite, read_only=True)
    res = d.execute(p, "DELETE FROM users", 100)
    assert res.ok is False
    assert res.error


# ---- MySQL / PostgreSQL live tests (only when connection env present) ----

MYSQL_URL = os.environ.get("LITEQUERY_TEST_MYSQL_DSN")  # e.g. user:pass@host:3306/db
PG_URL = os.environ.get("LITEQUERY_TEST_PG_DSN")         # e.g. user:pass@host:5432/db


def _split_dsn(dsn: str):
    auth, host_db = dsn.split("@", 1)
    user, pw = auth.split(":", 1)
    host, db = host_db.split("/", 1)
    host, _, port = host.partition(":")
    return user, pw, host or "127.0.0.1", int(port) if port else None, db


@pytest.mark.skipif(not MYSQL_URL, reason="set LITEQUERY_TEST_MYSQL_DSN to run")
def test_mysql_live():
    from litequery.dialects.base import ConnectParams
    u, pw, host, port, db = _split_dsn(MYSQL_URL)
    d = get_dialect("mysql")
    p = ConnectParams(db_type="mysql", host=host, port=port or 3306, db_name=db,
                      username=u, password=pw, read_only=True)
    ok, msg = d.test(p)
    assert ok, msg
    eng = d.create_engine(p)
    tables = d.list_tables(eng, None)
    assert isinstance(tables, list)


@pytest.mark.skipif(not PG_URL, reason="set LITEQUERY_TEST_PG_DSN to run")
def test_pg_live():
    from litequery.dialects.base import ConnectParams
    u, pw, host, port, db = _split_dsn(PG_URL)
    d = get_dialect("postgresql")
    p = ConnectParams(db_type="postgresql", host=host, port=port or 5432, db_name=db,
                      username=u, password=pw, read_only=True)
    ok, msg = d.test(p)
    assert ok, msg
    eng = d.create_engine(p)
    schemas = d.list_schemas(eng)
    assert "public" in [s.lower() for s in schemas]
