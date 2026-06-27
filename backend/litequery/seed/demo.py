"""Seed a demo business SQLite DB + a fully-configured datasource
(semantic layer, eval cases, mock-model answers, RAG index).

Idempotent: safe to run repeatedly. Run via:
    python -m litequery.seed.demo
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from litequery.config import get_settings
from litequery.core.security import encrypt_value
from litequery.db.base import session_scope
from litequery.db.models import (
    DataSource,
    EvalCase,
    KnowledgeScope,
    Metric,
    TableAnnotation,
    TableRelation,
    Terminology,
)
from litequery.model_client.mock import register_sql
from litequery.rag.indexer import index_datasource
from litequery.model_client.factory import get_embedding_client


def _business_db_path() -> str:
    s = get_settings()
    return str(Path(s.data_dir) / "demo_business.db")


def build_demo_business_db() -> str:
    path = _business_db_path()
    conn = sqlite3.connect(path)
    c = conn.cursor()
    c.executescript(
        """
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS products;
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            region TEXT,
            vip_level INTEGER DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT,
            price REAL
        );
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            product_id INTEGER,
            amount REAL,
            quantity INTEGER,
            order_date TEXT,
            channel TEXT
        );
        """
    )
    users = [
        (1, "Alice", "华东", 1, "2024-01-05"),
        (2, "Bob", "华南", 0, "2024-02-14"),
        (3, "Carol", "华东", 2, "2024-03-20"),
        (4, "Dave", "华北", 0, "2024-04-02"),
        (5, "Eve", "华南", 1, "2024-05-11"),
    ]
    products = [
        (1, "笔记本电脑", "数码", 7000),
        (2, "鼠标", "配件", 80),
        (3, "键盘", "配件", 200),
        (4, "显示器", "数码", 1500),
        (5, "耳机", "配件", 400),
    ]
    orders = [
        (1, 1, 1, 7000, 1, "2024-04-01", "官网"),
        (2, 1, 2, 160, 2, "2024-04-03", "淘宝"),
        (3, 2, 3, 200, 1, "2024-04-09", "京东"),
        (4, 3, 4, 3000, 2, "2024-04-15", "官网"),
        (5, 3, 5, 400, 1, "2024-04-20", "官网"),
        (6, 4, 2, 240, 3, "2024-05-02", "淘宝"),
        (7, 5, 1, 7000, 1, "2024-05-10", "京东"),
        (8, 5, 5, 800, 2, "2024-05-12", "京东"),
        (9, 2, 4, 1500, 1, "2024-05-18", "官网"),
        (10, 1, 3, 200, 1, "2024-06-01", "淘宝"),
    ]
    c.executemany("INSERT INTO users VALUES (?,?,?,?,?)", users)
    c.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
    c.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", orders)
    conn.commit()
    conn.close()
    return path


# (question_substring_for_mock, gold_sql)
DEMO_CASES = [
    ("各区域销售额",
     "SELECT u.region AS region, SUM(o.amount) AS total FROM orders o JOIN users u ON o.user_id = u.id GROUP BY u.region ORDER BY total DESC"),
    ("每个用户的订单数",
     "SELECT u.name AS name, COUNT(o.id) AS order_count FROM users u LEFT JOIN orders o ON o.user_id = u.id GROUP BY u.name"),
    ("销售额最高的产品",
     "SELECT p.name AS name, SUM(o.amount) AS total FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.name ORDER BY total DESC LIMIT 1"),
    ("各渠道订单量",
     "SELECT o.channel AS channel, COUNT(*) AS cnt FROM orders o GROUP BY o.channel"),
    ("VIP用户总消费",
     "SELECT SUM(o.amount) AS total FROM orders o JOIN users u ON o.user_id = u.id WHERE u.vip_level > 0"),
    ("用户总数",
     "SELECT COUNT(*) AS user_count FROM users"),
]


def seed_demo(force: bool = False) -> dict:
    """Create the demo datasource + semantic layer + eval + index. Idempotent."""
    path = build_demo_business_db()

    with session_scope() as db:
        existing = db.query(DataSource).filter(DataSource.name == "demo-sales").first()
        if existing and not force:
            # still (re)register mock answers + ensure indexed
            _register_mock_answers()
            try:
                index_datasource(db, existing.id, get_embedding_client(db))
            except Exception:
                pass
            return {"datasource_id": existing.id, "business_db": path, "note": "already seeded"}

        if existing and force:
            db.delete(existing)
            db.flush()

        ds = DataSource(
            name="demo-sales", type="sqlite", file_path=path,
            read_only=True, encrypted_password="", description="演示数据：用户/商品/订单（销售）",
        )
        db.add(ds)
        db.flush()
        ds_id = ds.id

        # terminology
        db.add(Terminology(
            datasource_id=ds_id, term="活跃用户", aliases=json.dumps(["下单用户"], ensure_ascii=False),
            mapping_sql="DISTINCT user_id", table_name="orders",
            note="至少下过一单的用户", enabled=True))
        db.add(Terminology(
            datasource_id=ds_id, term="GMV", aliases=json.dumps(["销售额", "成交额"], ensure_ascii=False),
            mapping_sql="SUM(orders.amount)", table_name="orders",
            note="订单总金额", enabled=True))
        db.add(Terminology(
            datasource_id=ds_id, term="VIP用户", aliases=json.dumps([], ensure_ascii=False),
            mapping_sql="users.vip_level > 0", table_name="users",
            note="会员等级大于 0 的用户", enabled=True))

        # relations
        db.add(TableRelation(
            datasource_id=ds_id, from_table="orders", to_table="users", join_type="inner",
            on_condition="orders.user_id = users.id", note="订单归属用户"))
        db.add(TableRelation(
            datasource_id=ds_id, from_table="orders", to_table="products", join_type="inner",
            on_condition="orders.product_id = products.id", note="订单对应商品"))

        # knowledge scope (all tables)
        db.add(KnowledgeScope(
            datasource_id=ds_id, scene="default",
            included_tables=json.dumps(["users", "products", "orders"], ensure_ascii=False),
            description="默认场景：全部表"))

        # metrics
        db.add(Metric(
            datasource_id=ds_id, name="GMV", description="成交总额",
            formula_sql="SELECT SUM(amount) AS gmv FROM orders", owner_table="orders",
            tags=json.dumps(["销售"], ensure_ascii=False)))

        # annotations (Chinese descriptions for RAG / prompt)
        for ann in [
            ("users", "id", "用户主键"),
            ("users", "name", "用户姓名"),
            ("users", "region", "所在区域：华东/华南/华北"),
            ("users", "vip_level", "会员等级，0 为普通用户，>0 为 VIP"),
            ("products", "name", "商品名称"),
            ("products", "category", "商品类目：数码/配件"),
            ("products", "price", "商品单价"),
            ("orders", "amount", "订单金额"),
            ("orders", "quantity", "购买数量"),
            ("orders", "channel", "下单渠道：官网/淘宝/京东"),
            ("orders", "order_date", "下单日期"),
        ]:
            db.add(TableAnnotation(
                datasource_id=ds_id, table_name=ann[0], column_name=ann[1], comment=ann[2]))

        # eval cases
        for q, sql in DEMO_CASES:
            db.add(EvalCase(
                datasource_id=ds_id, question=q, gold_sql=sql,
                tags=json.dumps(["demo"], ensure_ascii=False)))

        db.flush()
        _register_mock_answers()

        try:
            index_datasource(db, ds_id, get_embedding_client(db))
        except Exception:
            pass

        return {"datasource_id": ds_id, "business_db": path, "tables": ["users", "products", "orders"]}


def _register_mock_answers() -> None:
    """Teach the deterministic mock model the demo answers."""
    for q, sql in DEMO_CASES:
        # register by a distinctive keyword so the mock matches deterministically
        register_sql(q, sql)


if __name__ == "__main__":
    out = seed_demo()
    print(out)
