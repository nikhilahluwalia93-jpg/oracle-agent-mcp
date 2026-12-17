from contextlib import contextmanager
from typing import Any, Generator
import oracledb

from .config import Settings
from .guardrails import validate_read_only_sql


class OracleClient:
    """Manages an oracledb connection pool with read-only execution helpers (Oracle 12c+)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pool: oracledb.ConnectionPool | None = None

    def _ensure_pool(self) -> oracledb.ConnectionPool:
        if self._pool is None:
            if self.settings.oracle_client_lib_dir:
                oracledb.init_oracle_client(lib_dir=self.settings.oracle_client_lib_dir)
            if not (self.settings.oracle_user and self.settings.oracle_password and self.settings.oracle_dsn):
                raise RuntimeError(
                    "Missing Oracle credentials. Set ORACLE_USER, ORACLE_PASSWORD, and ORACLE_DSN."
                )
            self._pool = oracledb.create_pool(
                user=self.settings.oracle_user,
                password=self.settings.oracle_password,
                dsn=self.settings.oracle_dsn,
                min=self.settings.pool_min,
                max=self.settings.pool_max,
                increment=1,
            )
        return self._pool

    @contextmanager
    def connection(self) -> Generator[oracledb.Connection, None, None]:
        pool = self._ensure_pool()
        with pool.acquire() as conn:
            yield conn

    def execute_select(
        self,
        sql: str,
        binds: dict[str, Any] | None = None,
        max_rows: int | None = None,
    ) -> dict[str, Any]:
        safe_sql = validate_read_only_sql(sql)
        row_cap = min(max_rows or self.settings.max_rows, self.settings.max_rows)

        with self.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute(safe_sql, binds or {})
                columns = [col[0] for col in cursor.description] if cursor.description else []
                rows = cursor.fetchmany(row_cap + 1)
                truncated = len(rows) > row_cap
                rows = rows[:row_cap]
                data = [dict(zip(columns, [self._serialize_value(v) for v in row])) for row in rows]
                return {
                    "columns": columns,
                    "row_count": len(data),
                    "truncated": truncated,
                    "rows": data,
                }

    @staticmethod
    def _serialize_value(value: Any) -> Any:
        if hasattr(value, "isoformat"):
            return value.isoformat()
        if isinstance(value, oracledb.LOB):
            return value.read()
        return value
