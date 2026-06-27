"""SQLite dialect."""
from __future__ import annotations

from pathlib import Path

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


class SqliteDialect(Dialect):
    db_type = "sqlite"

    def build_url(self, p: ConnectParams) -> str:
        path = p.file_path or p.db_name or ":memory:"
        if p.read_only:
            # read-only sqlite via URI mode
            abs_path = str(Path(path).resolve()) if path != ":memory:" else ":memory:"
            if path == ":memory:":
                return "sqlite://"
            return f"sqlite:///file:{abs_path}?mode=ro&uri=true"
        return f"sqlite:///{path}"

    def default_schema(self) -> str | None:
        return None

    def supports_comments(self) -> bool:
        return False

    def list_schemas(self, engine: Engine) -> list[str]:
        return []

    def list_tables(self, engine: Engine, schema: str | None) -> list[TableInfo]:
        return reflect_tables(engine, None)

    def reflect_table(self, engine: Engine, table: str, schema: str | None) -> TableInfo:
        return reflect_table_info(engine, table, None)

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
