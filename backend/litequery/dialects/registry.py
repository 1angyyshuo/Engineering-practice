"""Dialect registry."""
from __future__ import annotations

from litequery.dialects.base import Dialect
from litequery.dialects.mysql import MysqlDialect
from litequery.dialects.postgresql import PostgresqlDialect
from litequery.dialects.sqlite import SqliteDialect

_REGISTRY: dict[str, Dialect] = {}


def _register(d: Dialect) -> None:
    _REGISTRY[d.db_type] = d


_register(SqliteDialect())
_register(MysqlDialect())
_register(PostgresqlDialect())


def get_dialect(db_type: str) -> Dialect:
    key = (db_type or "").lower()
    # alias
    if key == "postgres":
        key = "postgresql"
    if key not in _REGISTRY:
        raise ValueError(f"不支持的数据源类型: {db_type} (支持 mysql/postgresql/sqlite)")
    return _REGISTRY[key]


def supported_types() -> list[str]:
    return sorted(_REGISTRY.keys())
