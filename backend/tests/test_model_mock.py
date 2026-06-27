"""Mock model client tests."""
import numpy as np

from litequery.model_client.factory import get_embedding_client, get_text2sql_client
from litequery.model_client.mock import MockModelClient, register_sql, clear_rules


def test_embed_dimension_and_deterministic():
    c = MockModelClient()
    v1 = c.embed("hello world")
    v2 = c.embed("hello world")
    assert len(v1) > 0
    assert v1 == v2


def test_embed_similarity_chinese():
    c = MockModelClient()
    a = np.array(c.embed("各区域销售额"))
    b = np.array(c.embed("各区域销售额对比"))
    other = np.array(c.embed("xyz random unrelated"))
    assert float(np.dot(a, b)) > float(np.dot(a, other))


def test_chat_rule_based():
    clear_rules()
    register_sql("区域", "SELECT region, SUM(amount) FROM orders GROUP BY region")
    c = MockModelClient()
    out = c.chat([
        {"role": "system", "content": "CREATE TABLE orders (region, amount)"},
        {"role": "user", "content": "请给出各区域销售额"},
    ])
    assert "GROUP BY region" in out


def test_chat_fallback_emits_select():
    clear_rules()
    c = MockModelClient()
    out = c.chat([
        {"role": "system", "content": "CREATE TABLE users (id, name)"},
        {"role": "user", "content": "随便看看"},
    ])
    assert out.upper().startswith("SELECT")


def test_stream_chat_aggregates_to_full():
    clear_rules()
    c = MockModelClient()
    chunks = list(c.stream_chat([
        {"role": "system", "content": "CREATE TABLE users (id)"},
        {"role": "user", "content": "用户总数"},
    ]))
    full = "".join(chunks)
    assert "SELECT" in full.upper()


def test_factory_returns_mock_by_default():
    assert get_text2sql_client().name == "mock"
    assert get_embedding_client().name == "mock"
