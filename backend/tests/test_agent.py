"""Agent loop + RAG tests."""
from litequery.agent.loop import build_context, run_agent
from litequery.db.base import session_scope
from litequery.db.models import DataSource
from litequery.model_client.mock import MockModelClient


def _collect(events):
    out = {}
    for ev in events:
        out[ev["event"]] = ev["data"]
    return out


def test_agent_success_path(demo_ds_id):
    with session_scope() as db:
        ds = db.get(DataSource, demo_ds_id)
        ctx = build_context(db, ds, text2sql=MockModelClient(),
                            embedding=MockModelClient(), row_limit=500, max_retry=2)
        events = list(run_agent(ctx, "各区域销售额"))
    bag = _collect(events)
    assert bag["finish"]["success"] is True
    assert "SELECT" in bag["sql"]["sql"].upper()
    assert "region" in bag["sql"]["sql"].lower()
    assert bag["data"]["row_count"] >= 1
    assert bag["chart"]["type"] in {"table", "bar", "line", "pie"}
    # step trace includes the tools used
    tools_used = [s["tool"] for s in bag["finish"]["steps"]]
    assert "generate_sql" in tools_used and "run_sql" in tools_used


def test_agent_retry_on_error(demo_ds_id):
    """Force first SQL to fail, then succeed — verify retry path."""
    from litequery.model_client.mock import register_sql, clear_rules
    import litequery.agent.tools as t
    with session_scope() as db:
        ds = db.get(DataSource, demo_ds_id)
        ctx = build_context(db, ds, text2sql=MockModelClient(),
                            embedding=MockModelClient(), row_limit=500, max_retry=2)
        # monkeypatch run_sql to fail first attempt, succeed second
        real_run = t.run_sql
        calls = {"n": 0}

        def flaky(ctx, sql):
            calls["n"] += 1
            if calls["n"] == 1:
                from litequery.dialects.base import ExecuteResult
                r = ExecuteResult()
                r.ok = False
                r.error = "simulated failure"
                r.message = "执行失败: simulated"
                return r
            return real_run(ctx, sql)
        t.run_sql = flaky
        try:
            events = list(run_agent(ctx, "用户总数"))
        finally:
            t.run_sql = real_run
    bag = _collect(events)
    assert bag["finish"]["success"] is True
    assert calls["n"] >= 2  # retried


def test_rag_search_returns_tables(demo_ds_id):
    from litequery.rag import store
    from litequery.model_client.factory import get_embedding_client
    with session_scope() as db:
        qv = get_embedding_client(db).embed("订单金额 销售额")
        hits = store.search(db, qv, datasource_id=demo_ds_id,
                            kinds=("table", "term"), top_k=5)
        assert hits
        keys = {h.key for h in hits}
        # either the orders table or the GMV term should surface
        assert any("order" in k.lower() or "gmv" in k.lower() for k in keys)
