from __future__ import annotations

from typing import Any

from migration_tool.config import DatabaseConfig
from migration_tool.exceptions import DatabaseConnectionError, DatabaseQueryError


class MySQLClient:
    def __init__(self, config: DatabaseConfig) -> None:
        self.config = config
        self._connection: Any | None = None

    def connect(self) -> None:
        try:
            import pymysql

            self._connection = pymysql.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                database=self.config.database,
                charset=self.config.charset or "utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
            )
        except Exception as exc:
            raise DatabaseConnectionError(
                f"Failed to connect to MySQL database {self.config.database} "
                f"at {self.config.host}:{self.config.port}: "
                f"{exc.__class__.__name__}: {exc}"
            ) from exc

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def execute_query(self, sql: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        connection = self._require_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                return list(cursor.fetchall())
        except Exception as exc:
            raise DatabaseQueryError(f"MySQL query failed: {sql}") from exc

    def execute_scalar(self, sql: str, params: tuple[Any, ...] | None = None) -> Any:
        rows = self.execute_query(sql, params)
        if not rows:
            return None
        first_row = rows[0]
        return next(iter(first_row.values()))

    def fetch_table_batches(
        self,
        table_name: str,
        columns: list[str],
        batch_size: int,
        order_by: list[str] | None = None,
    ):
        connection = self._require_connection()
        column_list = ", ".join(_quote_mysql_identifier(column) for column in columns)
        order_columns = order_by or columns
        order_clause = ", ".join(_quote_mysql_identifier(column) for column in order_columns)
        sql = f"SELECT {column_list} FROM {_quote_mysql_identifier(table_name)} ORDER BY {order_clause}"

        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                while True:
                    rows = list(cursor.fetchmany(batch_size))
                    if not rows:
                        break
                    yield rows
        except Exception as exc:
            raise DatabaseQueryError(
                f"MySQL batch read failed for table {table_name}: {exc.__class__.__name__}: {exc}"
            ) from exc

    def test_connection(self) -> bool:
        return self.execute_scalar("SELECT 1 AS ok") == 1

    def _require_connection(self) -> Any:
        if self._connection is None:
            raise DatabaseConnectionError("MySQL connection has not been opened.")
        return self._connection

    def __enter__(self) -> MySQLClient:
        self.connect()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()


def _quote_mysql_identifier(identifier: str) -> str:
    escaped = identifier.replace("`", "``")
    return f"`{escaped}`"
