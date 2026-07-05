from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from migration_tool.schema_reader import SchemaReader, TableSchema


@dataclass(frozen=True)
class SampleMismatch:
    index: int
    source_row: dict[str, Any] | None
    target_row: dict[str, Any] | None


@dataclass(frozen=True)
class ValidationResult:
    table_name: str
    success: bool
    source_count: int | None = None
    target_count: int | None = None
    row_count_match: bool = False
    source_checksum: str | None = None
    target_checksum: str | None = None
    checksum_match: bool = False
    sample_match: bool = False
    sample_mismatches: list[SampleMismatch] = field(default_factory=list)
    error: str | None = None


def validate_tables(
    mysql_client: Any,
    ymatrix_client: Any,
    *,
    source_database: str,
    table_names: list[str],
    target_schema: str | None,
    batch_size: int,
    checksum_enabled: bool,
    sample_enabled: bool,
    sample_size: int,
    logger: Any | None = None,
) -> list[ValidationResult]:
    reader = SchemaReader(mysql_client, source_database)
    results: list[ValidationResult] = []

    for table_name in table_names:
        try:
            table_schema = reader.read_table_schema(table_name)
            result = validate_table(
                mysql_client,
                ymatrix_client,
                table_schema=table_schema,
                target_schema=target_schema,
                batch_size=batch_size,
                checksum_enabled=checksum_enabled,
                sample_enabled=sample_enabled,
                sample_size=sample_size,
            )
            _log_info(logger, "Validation for %s: success=%s", table_name, result.success)
            results.append(result)
        except Exception as exc:
            error = f"{exc.__class__.__name__}: {exc}"
            _log_error(logger, "Validation failed for %s: %s", table_name, error)
            results.append(ValidationResult(table_name=table_name, success=False, error=error))

    return results


def validate_table(
    mysql_client: Any,
    ymatrix_client: Any,
    *,
    table_schema: TableSchema,
    target_schema: str | None,
    batch_size: int,
    checksum_enabled: bool,
    sample_enabled: bool,
    sample_size: int,
) -> ValidationResult:
    source_count = int(mysql_client.execute_scalar(f"SELECT COUNT(*) AS count_value FROM {_quote_mysql_identifier(table_schema.table_name)}"))
    target_count = int(
        ymatrix_client.execute_scalar(
            f"SELECT COUNT(*) AS count_value FROM {_qualified_postgres_name(table_schema.table_name, target_schema)}"
        )
    )
    row_count_match = source_count == target_count

    source_checksum = None
    target_checksum = None
    checksum_match = True
    if checksum_enabled:
        source_checksum = compute_table_checksum(mysql_client, table_schema, batch_size=batch_size, database_side="mysql")
        target_checksum = compute_table_checksum(
            ymatrix_client,
            table_schema,
            batch_size=batch_size,
            database_side="ymatrix",
            target_schema=target_schema,
        )
        checksum_match = source_checksum == target_checksum

    sample_mismatches: list[SampleMismatch] = []
    sample_match = True
    if sample_enabled:
        sample_mismatches = compare_samples(
            mysql_client,
            ymatrix_client,
            table_schema=table_schema,
            target_schema=target_schema,
            sample_size=sample_size,
        )
        sample_match = not sample_mismatches

    return ValidationResult(
        table_name=table_schema.table_name,
        success=row_count_match and checksum_match and sample_match,
        source_count=source_count,
        target_count=target_count,
        row_count_match=row_count_match,
        source_checksum=source_checksum,
        target_checksum=target_checksum,
        checksum_match=checksum_match,
        sample_match=sample_match,
        sample_mismatches=sample_mismatches,
    )


def compute_table_checksum(
    client: Any,
    table_schema: TableSchema,
    *,
    batch_size: int,
    database_side: str,
    target_schema: str | None = None,
) -> str:
    digest = hashlib.sha256()
    columns = [column.name for column in table_schema.columns]
    order_by = table_schema.primary_key or columns

    if database_side == "mysql":
        batches = client.fetch_table_batches(table_schema.table_name, columns, batch_size, order_by=order_by)
    else:
        batches = client.fetch_table_batches(
            table_schema.table_name,
            columns,
            batch_size,
            order_by=order_by,
            schema_name=target_schema,
        )

    for batch in batches:
        for row in batch:
            digest.update(_serialize_row(row, columns).encode("utf-8"))
            digest.update(b"\n")

    return digest.hexdigest()


def compare_samples(
    mysql_client: Any,
    ymatrix_client: Any,
    *,
    table_schema: TableSchema,
    target_schema: str | None,
    sample_size: int,
) -> list[SampleMismatch]:
    columns = [column.name for column in table_schema.columns]
    order_by = table_schema.primary_key or columns
    source_rows = _first_batch(
        mysql_client.fetch_table_batches(table_schema.table_name, columns, sample_size, order_by=order_by)
    )
    target_rows = _first_batch(
        ymatrix_client.fetch_table_batches(
            table_schema.table_name,
            columns,
            sample_size,
            order_by=order_by,
            schema_name=target_schema,
        )
    )

    mismatches: list[SampleMismatch] = []
    max_len = max(len(source_rows), len(target_rows))
    for index in range(max_len):
        source_row = source_rows[index] if index < len(source_rows) else None
        target_row = target_rows[index] if index < len(target_rows) else None
        if source_row is None or target_row is None:
            mismatches.append(SampleMismatch(index=index, source_row=source_row, target_row=target_row))
            continue
        if _serialize_row(source_row, columns) != _serialize_row(target_row, columns):
            mismatches.append(SampleMismatch(index=index, source_row=source_row, target_row=target_row))

    return mismatches


def _first_batch(batches: Any) -> list[dict[str, Any]]:
    for batch in batches:
        return list(batch)
    return []


def _serialize_row(row: dict[str, Any], columns: list[str]) -> str:
    values = [_normalize_value(row[column]) for column in columns]
    return json.dumps(values, ensure_ascii=False, separators=(",", ":"))


def _normalize_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="microseconds")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    return value


def _quote_mysql_identifier(identifier: str) -> str:
    escaped = identifier.replace("`", "``")
    return f"`{escaped}`"


def _qualified_postgres_name(table_name: str, schema_name: str | None) -> str:
    if schema_name:
        return f"{_quote_postgres_identifier(schema_name)}.{_quote_postgres_identifier(table_name)}"
    return _quote_postgres_identifier(table_name)


def _quote_postgres_identifier(identifier: str) -> str:
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'


def _log_info(logger: Any | None, message: str, *args: Any) -> None:
    if logger is not None:
        logger.info(message, *args)


def _log_error(logger: Any | None, message: str, *args: Any) -> None:
    if logger is not None:
        logger.error(message, *args)
