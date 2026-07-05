from __future__ import annotations

from typing import Any

import pytest

from migration_tool.exceptions import SchemaReadError
from migration_tool.schema_reader import SchemaReader


class FakeMySQLClient:
    def __init__(self, column_rows: list[dict[str, Any]], primary_key_rows: list[dict[str, Any]]) -> None:
        self.column_rows = column_rows
        self.primary_key_rows = primary_key_rows
        self.calls: list[tuple[str, tuple[Any, ...] | None]] = []

    def execute_query(self, sql: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        self.calls.append((sql, params))
        if "information_schema.columns" in sql:
            return self.column_rows
        if "information_schema.key_column_usage" in sql:
            return self.primary_key_rows
        raise AssertionError(f"Unexpected SQL: {sql}")


def test_read_table_schema_parses_columns_and_primary_key() -> None:
    client = FakeMySQLClient(
        column_rows=[
            {
                "column_name": "id",
                "data_type": "bigint",
                "column_type": "bigint",
                "ordinal_position": 1,
                "is_nullable": "NO",
                "column_default": None,
                "character_maximum_length": None,
                "numeric_precision": 19,
                "numeric_scale": 0,
                "datetime_precision": None,
                "extra": "auto_increment",
            },
            {
                "column_name": "username",
                "data_type": "varchar",
                "column_type": "varchar(100)",
                "ordinal_position": 2,
                "is_nullable": "NO",
                "column_default": None,
                "character_maximum_length": 100,
                "numeric_precision": None,
                "numeric_scale": None,
                "datetime_precision": None,
                "extra": "",
            },
        ],
        primary_key_rows=[{"column_name": "id"}],
    )

    schema = SchemaReader(client, "migration_source").read_table_schema("users")

    assert schema.table_name == "users"
    assert schema.primary_key == ["id"]
    assert [column.name for column in schema.columns] == ["id", "username"]
    assert schema.columns[0].data_type == "bigint"
    assert schema.columns[0].is_nullable is False
    assert schema.columns[0].extra == "auto_increment"
    assert schema.columns[1].character_maximum_length == 100
    assert client.calls[0][1] == ("migration_source", "users")
    assert client.calls[1][1] == ("migration_source", "users")


def test_read_table_schema_raises_when_table_is_missing() -> None:
    client = FakeMySQLClient(column_rows=[], primary_key_rows=[])

    with pytest.raises(SchemaReadError, match="Table not found"):
        SchemaReader(client, "migration_source").read_table_schema("missing_table")


def test_read_table_schema_accepts_uppercase_information_schema_keys() -> None:
    client = FakeMySQLClient(
        column_rows=[
            {
                "COLUMN_NAME": "created_at",
                "DATA_TYPE": "datetime",
                "COLUMN_TYPE": "datetime",
                "ORDINAL_POSITION": 1,
                "IS_NULLABLE": "NO",
                "COLUMN_DEFAULT": None,
                "CHARACTER_MAXIMUM_LENGTH": None,
                "NUMERIC_PRECISION": None,
                "NUMERIC_SCALE": None,
                "DATETIME_PRECISION": 0,
                "EXTRA": "",
            },
        ],
        primary_key_rows=[{"COLUMN_NAME": "created_at"}],
    )

    schema = SchemaReader(client, "migration_source").read_table_schema("events")

    assert schema.columns[0].name == "created_at"
    assert schema.columns[0].data_type == "datetime"
    assert schema.primary_key == ["created_at"]
