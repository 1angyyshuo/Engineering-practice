"""MySQL dialect (PyMySQL)."""
from __future__ import annotations

from urllib.parse import quote_plus

from sqlalchemy.engine import Engine

from litequery.dialects._common import (
    execute_sql,
    make_engine,
    reflect_table_info,
    reflect_tables,
)
from litequery.dialects.base import (
    ConnectParams,
    Dialect,
    ExecuteResult,
    TableInfo,
)


class MysqlDialect(Dialect):
    db_type = "mysql"

    def build_url(self, p: ConnectParams) -> str:
        user = quote_plus(p.username)
        pwd = quote_plus(p.password)
        auth = f"{user}:{pwd}" if p.password else user
        host = p.host or "127.0.0.1"
        port = p.port or 3306
        db = p.db_name or ""
        dbpart = f"/{db}" if db else ""
        return f"mysql+pymysql://{auth}@{host}:{port}{dbpart}?charset=utf8mb4"

    def default_schema(self) -> str | None:
        return None

    def supports_comments(self) -> bool:
        return True

    def list_schemas(self, engine: Engine) -> list[str]:
        try:
            return list(engine.dialect.get_schema_names(engine.connect()))
        except Exception:
            try:
                from sqlalchemy import text
                with engine.connect() as conn:
                    rows = conn.execute(text("SHOW DATABASES")).fetchall()
                return [r[0] for r in rows]
            except Exception:
                return []

    def list_tables(self, engine: Engine, schema: str | None) -> list[TableInfo]:
        return reflect_tables(engine, schema)

    def reflect_table(self, engine: Engine, table: str, schema: str | None) -> TableInfo:
        return reflect_table_info(engine, table, schema)

    def create_engine(self, p: ConnectParams) -> Engine:
        return make_engine(self.build_url(p), p.read_only, self.db_type)

    def test(self, p: ConnectParams) -> tuple[bool, str]:
        try:
            eng = self.create_engine(p)
            with eng.connect() as conn:
                conn.exec_driver_sql("SELECT 1")
            return True, "连接成功"
        except Exception as e:
            return False, f"连接失败: {e}"

    def execute(self, p: ConnectParams, sql: str, row_limit: int, timeout: int = 30) -> ExecuteResult:
        eng = self.create_engine(p)
        return execute_sql(eng, sql, row_limit, self.db_type, p.read_only, timeout)
