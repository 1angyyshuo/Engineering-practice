"""Datasource endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from litequery.core.auth import get_current_user
from litequery.db.base import get_db
from litequery.db.models import DataSource, User
from litequery.schemas.datasource import (
    DataSourceIn,
    DataSourceOut,
    DataSourceUpdate,
    TestResult,
    TreeNodeOut,
)
from litequery.services import datasource as svc

router = APIRouter(prefix="/api/datasources", tags=["datasources"],
                   dependencies=[Depends(get_current_user)])


def _to_out(ds: DataSource) -> DataSourceOut:
    import json
    try:
        scope = json.loads(ds.scope_config) if ds.scope_config else {}
    except Exception:
        scope = {}
    return DataSourceOut(
        id=ds.id, name=ds.name, type=ds.type, host=ds.host, port=ds.port,
        db_name=ds.db_name, file_path=ds.file_path, username=ds.username,
        read_only=ds.read_only, scope_config=scope, description=ds.description or "",
    )


@router.get("")
def list_(db: Session = Depends(get_db)):
    return [_to_out(ds) for ds in svc.list_datasources(db)]


@router.post("", response_model=DataSourceOut)
def create(body: DataSourceIn, db: Session = Depends(get_db)):
    ds = svc.create_datasource(db, body)
    db.commit()
    return _to_out(ds)


@router.get("/{ds_id}", response_model=DataSourceOut)
def detail(ds_id: int, db: Session = Depends(get_db)):
    ds = svc.get_datasource(db, ds_id)
    if ds is None:
        raise HTTPException(404, "数据源不存在")
    return _to_out(ds)


@router.put("/{ds_id}", response_model=DataSourceOut)
def update(ds_id: int, body: DataSourceUpdate, db: Session = Depends(get_db)):
    ds = svc.get_datasource(db, ds_id)
    if ds is None:
        raise HTTPException(404, "数据源不存在")
    svc.update_datasource(db, ds, body)
    db.commit()
    return _to_out(ds)


@router.delete("/{ds_id}")
def delete(ds_id: int, db: Session = Depends(get_db)):
    ds = svc.get_datasource(db, ds_id)
    if ds is None:
        raise HTTPException(404, "数据源不存在")
    svc.delete_datasource(db, ds)
    db.commit()
    return {"success": True}


@router.post("/test", response_model=TestResult)
def test_new(body: DataSourceIn):
    ok, msg = svc.test_connection(body)
    return TestResult(ok=ok, message=msg)


@router.post("/{ds_id}/test", response_model=TestResult)
def test_saved(ds_id: int, db: Session = Depends(get_db)):
    ok, msg = svc.test_connection_by_id(db, ds_id)
    return TestResult(ok=ok, message=msg)


@router.get("/{ds_id}/tree")
def tree(ds_id: int, db: Session = Depends(get_db)):
    node = svc.build_tree(db, ds_id)
    return node.to_dict()


@router.get("/{ds_id}/tables/{table}/schema")
def table_schema(ds_id: int, table: str, schema: str | None = None,
                 db: Session = Depends(get_db)):
    info = svc.get_table_schema(db, ds_id, table, schema)
    return info.to_dict()
