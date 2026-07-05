from __future__ import annotations

import pytest

from migration_tool.exceptions import TypeMappingError
from migration_tool.schema_reader import ColumnSchema
from migration_tool.type_mapping import map_mysql_type_to_ymatrix


def _column(
    name: str,
    data_type: str,
    column_type: str,
    *,
    character_maximum_length: int | None = None,
    numeric_precision: int | None = None,
    numeric_scale: int | None = None,
) -> ColumnSchema:
    return ColumnSchema(
        name=name,
        data_type=data_type,
        column_type=column_type,
        ordinal_position=1,
        is_nullable=True,
        default=None,
        character_maximum_length=character_maximum_length,
        numeric_precision=numeric_precision,
        numeric_scale=numeric_scale,
        datetime_precision=None,
        extra="",
    )


@pytest.mark.parametrize(
    ("column", "expected"),
    [
        (_column("age", "int", "int"), "INTEGER"),
        (_column("id", "bigint", "bigint"), "BIGINT"),
        (_column("name", "varchar", "varchar(100)", character_maximum_length=100), "VARCHAR(100)"),
        (_column("profile", "text", "text"), "TEXT"),
        (_column("created_at", "datetime", "datetime"), "TIMESTAMP"),
        (_column("updated_at", "timestamp", "timestamp"), "TIMESTAMP"),
        (_column("amount", "decimal", "decimal(12,2)", numeric_precision=12, numeric_scale=2), "NUMERIC(12, 2)"),
    ],
)
def test_map_mysql_type_to_ymatrix(column: ColumnSchema, expected: str) -> None:
    assert map_mysql_type_to_ymatrix(column) == expected


def test_map_mysql_type_rejects_unsupported_type() -> None:
    with pytest.raises(TypeMappingError, match="Unsupported MySQL type"):
        map_mysql_type_to_ymatrix(_column("payload", "json", "json"))


def test_map_mysql_type_rejects_varchar_without_length() -> None:
    with pytest.raises(TypeMappingError, match="missing length"):
        map_mysql_type_to_ymatrix(_column("name", "varchar", "varchar"))
