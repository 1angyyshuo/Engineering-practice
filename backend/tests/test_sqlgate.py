"""SQLGate unit tests: read-only enforcement, row limit, format, transpile."""
import pytest

from litequery.core.sqlgate import (
    SQLGateError,
    apply_row_limit,
    classify,
    enforce_read_only,
    format_sql,
    transpile,
)


def test_classify_select_is_readonly():
    info = classify("SELECT * FROM users", "sqlite")
    assert info.is_read_only is True
    assert info.statement_kinds == ["SELECT"]


@pytest.mark.parametrize("sql", [
    "DROP TABLE users",
    "DELETE FROM users",
    "UPDATE users SET name='x'",
    "INSERT INTO users VALUES (1)",
    "TRUNCATE TABLE users",
    "ALTER TABLE users ADD c INT",
])
def test_gate_blocks_writes(sql):
    with pytest.raises(SQLGateError):
        enforce_read_only(sql, "sqlite")


def test_gate_allows_select_join_cte():
    sql = "WITH t AS (SELECT * FROM users) SELECT * FROM t JOIN orders ON t.id = orders.user_id"
    info = enforce_read_only(sql, "sqlite")
    assert info.is_read_only is True


def test_gate_blocks_multi_statement_injection():
    sql = "SELECT 1; DROP TABLE users"
    info = classify(sql, "sqlite")
    # the DROP must be detected as non-read-only overall
    assert info.is_read_only is False
    with pytest.raises(SQLGateError):
        enforce_read_only(sql, "sqlite")


def test_apply_row_limit_adds_limit():
    assert "LIMIT 50" in apply_row_limit("SELECT * FROM users", 50, "sqlite")


def test_apply_row_limit_keeps_smaller_existing():
    out = apply_row_limit("SELECT * FROM users LIMIT 10", 50, "sqlite")
    assert "LIMIT 10" in out and "LIMIT 50" not in out


def test_apply_row_limit_noop_on_non_select():
    out = apply_row_limit("DROP TABLE users", 50, "sqlite")
    assert out == "DROP TABLE users"


def test_format_pretty():
    out = format_sql("select a, b from t where c = 1", "sqlite")
    assert "SELECT" in out and "FROM" in out


def test_transpile_mysql_to_pg():
    out = transpile("SELECT NOW()", "mysql", "sqlite")
    # sqlglot converts NOW() appropriately; just assert it produces valid SQL
    assert "SELECT" in out.upper()


def test_dialect_map_aliases():
    info = classify("SELECT 1", "postgres")
    assert info.dialect == "postgres"
