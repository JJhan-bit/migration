from __future__ import annotations

from typing import Any

from migration_tool.config import DatabaseConfig
from migration_tool.exceptions import DatabaseConnectionError, DatabaseQueryError


class YMatrixClient:
    def __init__(self, config: DatabaseConfig) -> None:
        self.config = config
        self._connection: Any | None = None

    def connect(self) -> None:
        try:
            import psycopg2

            self._connection = psycopg2.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.user,
                password=self.config.password,
                dbname=self.config.database,
            )
        except Exception as exc:
            raise DatabaseConnectionError(
                f"Failed to connect to YMatrix database {self.config.database} "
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
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as exc:
            raise DatabaseQueryError(f"YMatrix query failed: {sql}") from exc

    def execute_statement(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        connection = self._require_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
            connection.commit()
        except Exception as exc:
            connection.rollback()
            raise DatabaseQueryError(
                f"YMatrix statement failed: {sql}: {exc.__class__.__name__}: {exc}"
            ) from exc

    def insert_rows(self, table_name: str, columns: list[str], rows: list[tuple[Any, ...]], schema_name: str | None = None) -> None:
        if not rows:
            return

        connection = self._require_connection()
        target_table = _qualified_name(table_name, schema_name)
        column_list = ", ".join(_quote_postgres_identifier(column) for column in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        sql = f"INSERT INTO {target_table} ({column_list}) VALUES ({placeholders})"

        try:
            with connection.cursor() as cursor:
                cursor.executemany(sql, rows)
            connection.commit()
        except Exception as exc:
            connection.rollback()
            raise DatabaseQueryError(
                f"YMatrix batch insert failed for table {table_name}: {exc.__class__.__name__}: {exc}"
            ) from exc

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
        schema_name: str | None = None,
    ):
        connection = self._require_connection()
        target_table = _qualified_name(table_name, schema_name)
        column_list = ", ".join(_quote_postgres_identifier(column) for column in columns)
        order_columns = order_by or columns
        order_clause = ", ".join(_quote_postgres_identifier(column) for column in order_columns)
        sql = f"SELECT {column_list} FROM {target_table} ORDER BY {order_clause}"

        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                columns_from_cursor = [description[0] for description in cursor.description]
                while True:
                    rows = cursor.fetchmany(batch_size)
                    if not rows:
                        break
                    yield [dict(zip(columns_from_cursor, row)) for row in rows]
        except Exception as exc:
            raise DatabaseQueryError(
                f"YMatrix batch read failed for table {table_name}: {exc.__class__.__name__}: {exc}"
            ) from exc

    def test_connection(self) -> bool:
        return self.execute_scalar("SELECT 1 AS ok") == 1

    def _require_connection(self) -> Any:
        if self._connection is None:
            raise DatabaseConnectionError("YMatrix connection has not been opened.")
        return self._connection

    def __enter__(self) -> YMatrixClient:
        self.connect()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()


def _qualified_name(table_name: str, schema_name: str | None) -> str:
    if schema_name:
        return f"{_quote_postgres_identifier(schema_name)}.{_quote_postgres_identifier(table_name)}"
    return _quote_postgres_identifier(table_name)


def _quote_postgres_identifier(identifier: str) -> str:
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'
