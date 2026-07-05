from __future__ import annotations

from migration_tool.exceptions import TypeMappingError
from migration_tool.schema_reader import ColumnSchema


def map_mysql_type_to_ymatrix(column: ColumnSchema) -> str:
    data_type = column.data_type.lower()

    if data_type == "int":
        return "INTEGER"
    if data_type == "bigint":
        return "BIGINT"
    if data_type == "varchar":
        if column.character_maximum_length is None:
            raise TypeMappingError(f"varchar column is missing length: {column.name}")
        return f"VARCHAR({column.character_maximum_length})"
    if data_type == "text":
        return "TEXT"
    if data_type in {"datetime", "timestamp"}:
        return "TIMESTAMP"
    if data_type == "decimal":
        if column.numeric_precision is None or column.numeric_scale is None:
            raise TypeMappingError(f"decimal column is missing precision or scale: {column.name}")
        return f"NUMERIC({column.numeric_precision}, {column.numeric_scale})"

    raise TypeMappingError(f"Unsupported MySQL type for column {column.name}: {column.data_type}")

