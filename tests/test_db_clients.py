from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Any

import pytest

from migration_tool.config import DatabaseConfig
from migration_tool.exceptions import DatabaseConnectionError
from migration_tool.mysql_client import MySQLClient
from migration_tool.ymatrix_client import YMatrixClient


class FakeCursor:
    def __init__(self, rows: list[Any], description: list[tuple[str]] | None = None) -> None:
        self.rows = rows
        self.description = description or [("ok",)]
        self.executed_sql: str | None = None
        self.executed_many_sql: str | None = None
        self.executed_many_rows: list[tuple[Any, ...]] | None = None

    def __enter__(self) -> FakeCursor:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        return None

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        self.executed_sql = sql

    def fetchall(self) -> list[Any]:
        return self.rows

    def fetchmany(self, size: int) -> list[Any]:
        batch = self.rows[:size]
        self.rows = self.rows[size:]
        return batch

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        self.executed_many_sql = sql
        self.executed_many_rows = rows


class FailingCursor(FakeCursor):
    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        raise RuntimeError("ddl failed")


class FakeConnection:
    def __init__(self, cursor: FakeCursor) -> None:
        self.cursor_obj = cursor
        self.closed = False
        self.committed = False
        self.rolled_back = False

    def cursor(self) -> FakeCursor:
        return self.cursor_obj

    def close(self) -> None:
        self.closed = True

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.rolled_back = True


def test_mysql_client_connects_and_runs_select_one(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = FakeCursor([{"ok": 1}])
    connection = FakeConnection(cursor)
    calls: list[dict[str, Any]] = []

    def connect(**kwargs: Any) -> FakeConnection:
        calls.append(kwargs)
        return connection

    monkeypatch.setitem(
        sys.modules,
        "pymysql",
        SimpleNamespace(connect=connect, cursors=SimpleNamespace(DictCursor=object)),
    )

    client = MySQLClient(_database_config("mysql", port=3306))
    client.connect()

    assert client.test_connection() is True
    assert calls[0]["database"] == "migration_source"
    assert calls[0]["charset"] == "utf8mb4"

    client.close()
    assert connection.closed is True


def test_ymatrix_client_connects_and_runs_select_one(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = FakeCursor([(1,)], description=[("ok",)])
    connection = FakeConnection(cursor)
    calls: list[dict[str, Any]] = []

    def connect(**kwargs: Any) -> FakeConnection:
        calls.append(kwargs)
        return connection

    monkeypatch.setitem(sys.modules, "psycopg2", SimpleNamespace(connect=connect))

    client = YMatrixClient(_database_config("ymatrix", port=5432))
    client.connect()

    assert client.test_connection() is True
    assert calls[0]["dbname"] == "migration_source"

    client.close()
    assert connection.closed is True


def test_client_requires_open_connection() -> None:
    client = MySQLClient(_database_config("mysql", port=3306))

    with pytest.raises(DatabaseConnectionError, match="has not been opened"):
        client.execute_query("SELECT 1")


def test_mysql_connection_error_includes_original_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    def connect(**kwargs: Any) -> FakeConnection:
        raise RuntimeError("access denied for test user")

    monkeypatch.setitem(
        sys.modules,
        "pymysql",
        SimpleNamespace(connect=connect, cursors=SimpleNamespace(DictCursor=object)),
    )

    client = MySQLClient(_database_config("mysql", port=3306))

    with pytest.raises(DatabaseConnectionError, match="RuntimeError: access denied for test user"):
        client.connect()


def test_ymatrix_execute_statement_commits() -> None:
    cursor = FakeCursor([])
    connection = FakeConnection(cursor)
    client = YMatrixClient(_database_config("ymatrix", port=5432))
    client._connection = connection

    client.execute_statement("CREATE TABLE users (id BIGINT);")

    assert cursor.executed_sql == "CREATE TABLE users (id BIGINT);"
    assert connection.committed is True
    assert connection.rolled_back is False


def test_ymatrix_execute_statement_rolls_back_on_error() -> None:
    connection = FakeConnection(FailingCursor([]))
    client = YMatrixClient(_database_config("ymatrix", port=5432))
    client._connection = connection

    with pytest.raises(Exception, match="ddl failed"):
        client.execute_statement("CREATE TABLE users (id BIGINT);")

    assert connection.committed is False
    assert connection.rolled_back is True


def test_mysql_fetch_table_batches_uses_fetchmany() -> None:
    cursor = FakeCursor([{"id": 1}, {"id": 2}, {"id": 3}])
    connection = FakeConnection(cursor)
    client = MySQLClient(_database_config("mysql", port=3306))
    client._connection = connection

    batches = list(client.fetch_table_batches("users", ["id"], batch_size=2, order_by=["id"]))

    assert batches == [[{"id": 1}, {"id": 2}], [{"id": 3}]]
    assert cursor.executed_sql == "SELECT `id` FROM `users` ORDER BY `id`"


def test_ymatrix_insert_rows_uses_executemany_and_commits() -> None:
    cursor = FakeCursor([])
    connection = FakeConnection(cursor)
    client = YMatrixClient(_database_config("ymatrix", port=5432))
    client._connection = connection

    client.insert_rows("users", ["id", "username"], [(1, "alice"), (2, "bob")], schema_name="public")

    assert cursor.executed_many_sql == 'INSERT INTO "public"."users" ("id", "username") VALUES (%s, %s)'
    assert cursor.executed_many_rows == [(1, "alice"), (2, "bob")]
    assert connection.committed is True


def test_ymatrix_fetch_table_batches_returns_dict_rows() -> None:
    cursor = FakeCursor([(1, "alice"), (2, "bob"), (3, "charlie")], description=[("id",), ("username",)])
    connection = FakeConnection(cursor)
    client = YMatrixClient(_database_config("ymatrix", port=5432))
    client._connection = connection

    batches = list(client.fetch_table_batches("users", ["id", "username"], batch_size=2, order_by=["id"], schema_name="public"))

    assert batches == [
        [{"id": 1, "username": "alice"}, {"id": 2, "username": "bob"}],
        [{"id": 3, "username": "charlie"}],
    ]
    assert cursor.executed_sql == 'SELECT "id", "username" FROM "public"."users" ORDER BY "id"'


def _database_config(database_type: str, port: int) -> DatabaseConfig:
    return DatabaseConfig(
        type=database_type,
        host="127.0.0.1",
        port=port,
        user="user",
        password="password",
        database="migration_source",
    )
