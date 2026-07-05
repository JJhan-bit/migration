from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from migration_tool.exceptions import SchemaReadError


@dataclass(frozen=True)
class ColumnSchema:
    name: str
    data_type: str
    column_type: str
    ordinal_position: int
    is_nullable: bool
    default: Any
    character_maximum_length: int | None
    numeric_precision: int | None
    numeric_scale: int | None
    datetime_precision: int | None
    extra: str


@dataclass(frozen=True)
class TableSchema:
    table_name: str
    columns: list[ColumnSchema]
    primary_key: list[str]


class SchemaReader:
    def __init__(self, mysql_client: Any, database: str) -> None:
        self.mysql_client = mysql_client
        self.database = database

    def read_table_schema(self, table_name: str) -> TableSchema:
        column_rows = self.mysql_client.execute_query(
            """
            SELECT
                COLUMN_NAME AS column_name,
                DATA_TYPE AS data_type,
                COLUMN_TYPE AS column_type,
                ORDINAL_POSITION AS ordinal_position,
                IS_NULLABLE AS is_nullable,
                COLUMN_DEFAULT AS column_default,
                CHARACTER_MAXIMUM_LENGTH AS character_maximum_length,
                NUMERIC_PRECISION AS numeric_precision,
                NUMERIC_SCALE AS numeric_scale,
                DATETIME_PRECISION AS datetime_precision,
                EXTRA AS extra
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = %s
            ORDER BY ordinal_position
            """,
            (self.database, table_name),
        )

        if not column_rows:
            raise SchemaReadError(f"Table not found or has no columns: {self.database}.{table_name}")

        primary_key_rows = self.mysql_client.execute_query(
            """
            SELECT COLUMN_NAME AS column_name
            FROM information_schema.key_column_usage
            WHERE table_schema = %s
              AND table_name = %s
              AND constraint_name = 'PRIMARY'
            ORDER BY ordinal_position
            """,
            (self.database, table_name),
        )

        return TableSchema(
            table_name=table_name,
            columns=[self._parse_column(row) for row in column_rows],
            primary_key=[str(_get(row, "column_name")) for row in primary_key_rows],
        )

    def read_tables(self, table_names: list[str]) -> list[TableSchema]:
        return [self.read_table_schema(table_name) for table_name in table_names]

    def _parse_column(self, row: dict[str, Any]) -> ColumnSchema:
        return ColumnSchema(
            name=str(_get(row, "column_name")),
            data_type=str(_get(row, "data_type")).lower(),
            column_type=str(_get(row, "column_type")).lower(),
            ordinal_position=int(_get(row, "ordinal_position")),
            is_nullable=str(_get(row, "is_nullable")).upper() == "YES",
            default=_get(row, "column_default", default=None),
            character_maximum_length=_optional_int(_get(row, "character_maximum_length", default=None)),
            numeric_precision=_optional_int(_get(row, "numeric_precision", default=None)),
            numeric_scale=_optional_int(_get(row, "numeric_scale", default=None)),
            datetime_precision=_optional_int(_get(row, "datetime_precision", default=None)),
            extra=str(_get(row, "extra", default="") or ""),
        )


def _get(row: dict[str, Any], key: str, default: Any = ...):
    if key in row:
        return row[key]
    upper_key = key.upper()
    if upper_key in row:
        return row[upper_key]
    lower_key = key.lower()
    if lower_key in row:
        return row[lower_key]
    if default is not ...:
        return default
    raise SchemaReadError(f"Missing column metadata field: {key}")


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
