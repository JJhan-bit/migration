from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from migration_tool.schema_reader import SchemaReader, TableSchema


@dataclass(frozen=True)
class MigrateTableResult:
    table_name: str
    success: bool
    rows_migrated: int = 0
    batches: int = 0
    error: str | None = None


def migrate_tables(
    mysql_client: Any,
    ymatrix_client: Any,
    *,
    source_database: str,
    table_names: list[str],
    target_schema: str | None,
    batch_size: int,
    logger: Any | None = None,
) -> list[MigrateTableResult]:
    reader = SchemaReader(mysql_client, source_database)
    results: list[MigrateTableResult] = []

    for table_name in table_names:
        try:
            table_schema = reader.read_table_schema(table_name)
            result = migrate_table(
                mysql_client,
                ymatrix_client,
                table_schema=table_schema,
                target_schema=target_schema,
                batch_size=batch_size,
                logger=logger,
            )
            results.append(result)
        except Exception as exc:
            error = f"{exc.__class__.__name__}: {exc}"
            _log_error(logger, "Data migration failed for %s: %s", table_name, error)
            results.append(MigrateTableResult(table_name=table_name, success=False, error=error))

    return results


def migrate_table(
    mysql_client: Any,
    ymatrix_client: Any,
    *,
    table_schema: TableSchema,
    target_schema: str | None,
    batch_size: int,
    logger: Any | None = None,
) -> MigrateTableResult:
    column_names = [column.name for column in table_schema.columns]
    order_by = table_schema.primary_key or column_names
    rows_migrated = 0
    batches = 0

    _log_info(logger, "Migrating table: %s", table_schema.table_name)
    for batch in mysql_client.fetch_table_batches(
        table_schema.table_name,
        column_names,
        batch_size,
        order_by=order_by,
    ):
        rows = [_row_to_tuple(row, column_names) for row in batch]
        ymatrix_client.insert_rows(table_schema.table_name, column_names, rows, schema_name=target_schema)
        rows_migrated += len(rows)
        batches += 1
        _log_info(logger, "Migrated %s rows from %s", rows_migrated, table_schema.table_name)

    return MigrateTableResult(
        table_name=table_schema.table_name,
        success=True,
        rows_migrated=rows_migrated,
        batches=batches,
    )


def _row_to_tuple(row: dict[str, Any], columns: list[str]) -> tuple[Any, ...]:
    return tuple(row[column] for column in columns)


def _log_info(logger: Any | None, message: str, *args: Any) -> None:
    if logger is not None:
        logger.info(message, *args)


def _log_error(logger: Any | None, message: str, *args: Any) -> None:
    if logger is not None:
        logger.error(message, *args)
