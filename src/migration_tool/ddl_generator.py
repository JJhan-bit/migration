from __future__ import annotations

import re

from migration_tool.schema_reader import ColumnSchema, TableSchema
from migration_tool.type_mapping import map_mysql_type_to_ymatrix

_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_RESERVED_WORDS = {
    "select",
    "from",
    "where",
    "table",
    "user",
    "order",
    "group",
    "by",
    "limit",
}


def generate_create_table_sql(table_schema: TableSchema, schema_name: str | None = None) -> str:
    table_name = _qualified_name(table_schema.table_name, schema_name)
    lines = [_column_definition(column) for column in table_schema.columns]

    if table_schema.primary_key:
        primary_key = ", ".join(_quote_identifier(column_name) for column_name in table_schema.primary_key)
        lines.append(f"PRIMARY KEY ({primary_key})")

    body = ",\n".join(f"    {line}" for line in lines)
    return f"CREATE TABLE {table_name} (\n{body}\n);"


def generate_drop_table_sql(table_name: str, schema_name: str | None = None) -> str:
    return f"DROP TABLE IF EXISTS {_qualified_name(table_name, schema_name)};"


def _column_definition(column: ColumnSchema) -> str:
    parts = [
        _quote_identifier(column.name),
        map_mysql_type_to_ymatrix(column),
    ]
    if not column.is_nullable:
        parts.append("NOT NULL")
    return " ".join(parts)


def _qualified_name(table_name: str, schema_name: str | None) -> str:
    if schema_name:
        return f"{_quote_identifier(schema_name)}.{_quote_identifier(table_name)}"
    return _quote_identifier(table_name)


def _quote_identifier(identifier: str) -> str:
    if _IDENTIFIER_PATTERN.match(identifier) and identifier.lower() not in _RESERVED_WORDS:
        return identifier
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'
