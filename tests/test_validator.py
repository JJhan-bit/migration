from __future__ import annotations

from decimal import Decimal
from typing import Any

from migration_tool.validator import validate_tables


class FakeValidationClient:
    def __init__(self, rows: list[dict[str, Any]], *, missing_schema: bool = False) -> None:
        self.rows = rows
        self.missing_schema = missing_schema

    def execute_query(self, sql: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        if self.missing_schema:
            return []
        if "information_schema.columns" in sql:
            return [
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
                    "extra": "",
                },
                {
                    "column_name": "amount",
                    "data_type": "decimal",
                    "column_type": "decimal(12,2)",
                    "ordinal_position": 2,
                    "is_nullable": "NO",
                    "column_default": None,
                    "character_maximum_length": None,
                    "numeric_precision": 12,
                    "numeric_scale": 2,
                    "datetime_precision": None,
                    "extra": "",
                },
            ]
        if "information_schema.key_column_usage" in sql:
            return [{"column_name": "id"}]
        raise AssertionError(f"Unexpected SQL: {sql}")

    def execute_scalar(self, sql: str) -> int:
        return len(self.rows)

    def fetch_table_batches(
        self,
        table_name: str,
        columns: list[str],
        batch_size: int,
        order_by: list[str] | None = None,
        schema_name: str | None = None,
    ):
        sorted_rows = sorted(self.rows, key=lambda row: tuple(row[column] for column in (order_by or columns)))
        for start in range(0, len(sorted_rows), batch_size):
            yield sorted_rows[start : start + batch_size]


def test_validate_tables_passes_when_counts_checksum_and_samples_match() -> None:
    rows = [
        {"id": 1, "amount": Decimal("12.30")},
        {"id": 2, "amount": Decimal("45.00")},
    ]

    results = validate_tables(
        FakeValidationClient(rows),
        FakeValidationClient(rows),
        source_database="migration_source",
        table_names=["orders"],
        target_schema="public",
        batch_size=1,
        checksum_enabled=True,
        sample_enabled=True,
        sample_size=2,
    )

    assert results[0].success is True
    assert results[0].row_count_match is True
    assert results[0].checksum_match is True
    assert results[0].sample_match is True
    assert results[0].source_checksum == results[0].target_checksum


def test_validate_tables_fails_when_sample_and_checksum_differ() -> None:
    source_rows = [{"id": 1, "amount": Decimal("12.30")}]
    target_rows = [{"id": 1, "amount": Decimal("99.99")}]

    results = validate_tables(
        FakeValidationClient(source_rows),
        FakeValidationClient(target_rows),
        source_database="migration_source",
        table_names=["orders"],
        target_schema="public",
        batch_size=10,
        checksum_enabled=True,
        sample_enabled=True,
        sample_size=10,
    )

    assert results[0].success is False
    assert results[0].row_count_match is True
    assert results[0].checksum_match is False
    assert results[0].sample_match is False
    assert len(results[0].sample_mismatches) == 1


def test_validate_tables_continues_after_single_table_failure() -> None:
    results = validate_tables(
        FakeValidationClient([], missing_schema=True),
        FakeValidationClient([]),
        source_database="migration_source",
        table_names=["missing", "also_missing"],
        target_schema="public",
        batch_size=10,
        checksum_enabled=True,
        sample_enabled=True,
        sample_size=10,
    )

    assert [result.success for result in results] == [False, False]
    assert all(result.error for result in results)
