"""Data-source CRUD + connection test + object tree + schema."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from litequery.core.security import encrypt_value
from litequery.dialects.base import TreeNode
from litequery.dialects.connect import connect_params_for
from litequery.dialects.registry import get_dialect
from litequery.db.models import DataSource
from litequery.schemas.datasource import DataSourceIn, DataSourceUpdate


def list_datasources(db: Session) -> list[DataSource]:
    return db.query(DataSource).order_by(DataSource.id.desc()).all()


def get_datasource(db: Session, ds_id: int) -> DataSource | None:
    return db.get(DataSource, ds_id)


def create_datasource(db: Session, data: DataSourceIn) -> DataSource:
    ds = DataSource(
        name=data.name,
        type=data.type,
        host=data.host,
        port=data.port,
        db_name=data.db_name,
        file_path=data.file_path,
        username=data.username,
        encrypted_password=encrypt_value(data.password or ""),
        read_only=data.read_only,
        scope_config=json.dumps(data.scope_config, ensure_ascii=False),
        description=data.description,
    )
    db.add(ds)
    db.flush()
    return ds


def update_datasource(db: Session, ds: DataSource, data: DataSourceUpdate) -> DataSource:
    if data.name is not None:
        ds.name = data.name
    if data.host is not None:
        ds.host = data.host
    if data.port is not None:
        ds.port = data.port
    if data.db_name is not None:
        ds.db_name = data.db_name
    if data.file_path is not None:
        ds.file_path = data.file_path
    if data.username is not None:
        ds.username = data.username
    if data.password is not None:
        ds.encrypted_password = encrypt_value(data.password)
    if data.read_only is not None:
        ds.read_only = data.read_only
    if data.scope_config is not None:
        ds.scope_config = json.dumps(data.scope_config, ensure_ascii=False)
    if data.description is not None:
        ds.description = data.description
    db.flush()
    return ds


def delete_datasource(db: Session, ds: DataSource) -> None:
    db.delete(ds)
    db.flush()


def test_connection_by_id(db: Session, ds_id: int) -> tuple[bool, str]:
    ds = get_datasource(db, ds_id)
    if ds is None:
        return False, "数据源不存在"
    return _test(ds)


def test_connection(data: DataSourceIn) -> tuple[bool, str]:
    ds = DataSource(
        name=data.name, type=data.type, host=data.host, port=data.port,
        db_name=data.db_name, file_path=data.file_path, username=data.username,
        encrypted_password=encrypt_value(data.password or ""), read_only=data.read_only,
    )
    return _test(ds)


def _test(ds: DataSource) -> tuple[bool, str]:
    try:
        d = get_dialect(ds.type)
        p = connect_params_for(ds)
        return d.test(p)
    except Exception as e:
        return False, f"测试失败: {e}"


def _params_for(ds: DataSource):
    return connect_params_for(ds)


def build_tree(db: Session, ds_id: int) -> TreeNode:
    ds = get_datasource(db, ds_id)
    if ds is None:
        raise ValueError("数据源不存在")
    dialect = get_dialect(ds.type)
    p = _params_for(ds)
    engine = dialect.create_engine(p)

    root = TreeNode(id=f"ds:{ds_id}", name=ds.name, type="datasource",
                    meta={"type": ds.type, "read_only": ds.read_only})

    schemas = []
    try:
        schemas = dialect.list_schemas(engine) or []
    except Exception:
        schemas = []

    # filter system schemas for readability
    sys_only = {"information_schema", "mysql", "performance_schema", "sys", "pg_catalog", "pg_toast"}

    if schemas:
        user_schemas = [s for s in schemas if s not in sys_only] or schemas
        for schema in user_schemas:
            snode = TreeNode(id=f"ds:{ds_id}|schema:{schema}", name=schema, type="schema",
                             meta={"schema": schema})
            try:
                tables = dialect.list_tables(engine, schema)
            except Exception:
                tables = []
            for t in tables:
                snode.children.append(TreeNode(
                    id=f"ds:{ds_id}|schema:{schema}|table:{t.name}", name=t.name,
                    type=t.kind, meta={"schema": schema, "table": t.name, "comment": t.comment},
                ))
            root.children.append(snode)
    else:
        try:
            tables = dialect.list_tables(engine, dialect.default_schema())
        except Exception:
            tables = []
        for t in tables:
            root.children.append(TreeNode(
                id=f"ds:{ds_id}|table:{t.name}", name=t.name, type=t.kind,
                meta={"table": t.name, "comment": t.comment},
            ))
    return root


def get_table_schema(db: Session, ds_id: int, table: str, schema: str | None = None):
    ds = get_datasource(db, ds_id)
    if ds is None:
        raise ValueError("数据源不存在")
    dialect = get_dialect(ds.type)
    engine = dialect.create_engine(_params_for(ds))
    info = dialect.reflect_table(engine, table, schema or dialect.default_schema())
    return info
