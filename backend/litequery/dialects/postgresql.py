"""PostgreSQL dialect (psycopg2)."""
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


class PostgresqlDialect(Dialect):
    db_type = "postgresql"

    def build_url(self, p: ConnectParams) -> str:
        user = quote_plus(p.username)
        pwd = quote_plus(p.password)
        auth = f"{user}:{pwd}" if p.password else user
        host = p.host or "127.0.0.1"
        port = p.port or 5432
        db = p.db_name or "postgres"
        return f"postgresql+psycopg2://{auth}@{host}:{port}/{db}"

    def default_schema(self) -> str | None:
        return "public"

    def supports_comments(self) -> bool:
        return True

    def list_schemas(self, engine: Engine) -> list[str]:
        try:
            from sqlalchemy import inspect
            insp = inspect(engine)
            return [s for s in insp.get_schema_names()]
        except Exception:
            return []

    def list_tables(self, engine: Engine, schema: str | None) -> list[TableInfo]:
        return reflect_tables(engine, schema or "public")

    def reflect_table(self, engine: Engine, table: str, schema: str | None) -> TableInfo:
        return reflect_table_info(engine, table, schema or "public")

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
