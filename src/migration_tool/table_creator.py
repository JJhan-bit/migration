from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from migration_tool.ddl_generator import generate_create_table_sql, generate_drop_table_sql
from migration_tool.schema_reader import SchemaReader


@dataclass(frozen=True)
class CreateTableResult:
    table_name: str
    success: bool
    ddl: str | None = None
    drop_sql: str | None = None
    error: str | None = None


def create_tables(
    mysql_client: Any,
    ymatrix_client: Any,
    *,
    source_database: str,
    table_names: list[str],
    target_schema: str | None,
    drop_if_exists: bool,
    logger: Any | None = None,
) -> list[CreateTableResult]:
    reader = SchemaReader(mysql_client, source_database)
    results: list[CreateTableResult] = []

    for table_name in table_names:
        try:
            table_schema = reader.read_table_schema(table_name)
            drop_sql = generate_drop_table_sql(table_name, target_schema) if drop_if_exists else None
            ddl = generate_create_table_sql(table_schema, schema_name=target_schema)

            if drop_sql is not None:
                _log_info(logger, "Dropping target table if exists: %s", table_name)
                ymatrix_client.execute_statement(drop_sql)

            _log_info(logger, "Creating target table: %s", table_name)
            ymatrix_client.execute_statement(ddl)

            results.append(
                CreateTableResult(
                    table_name=table_name,
                    success=True,
                    ddl=ddl,
                    drop_sql=drop_sql,
                )
            )
        except Exception as exc:
            error = f"{exc.__class__.__name__}: {exc}"
            _log_error(logger, "Create table failed for %s: %s", table_name, error)
            results.append(
                CreateTableResult(
                    table_name=table_name,
                    success=False,
                    error=error,
                )
            )

    return results


def _log_info(logger: Any | None, message: str, *args: Any) -> None:
    if logger is not None:
        logger.info(message, *args)


def _log_error(logger: Any | None, message: str, *args: Any) -> None:
    if logger is not None:
        logger.error(message, *args)
