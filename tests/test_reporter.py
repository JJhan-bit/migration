from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from migration_tool.config import AppConfig, DatabaseConfig, MigrationConfig, OutputConfig, ValidationConfig
from migration_tool.migrator import MigrateTableResult
from migration_tool.reporter import build_report, render_markdown_report
from migration_tool.table_creator import CreateTableResult
from migration_tool.validator import SampleMismatch, ValidationResult


def test_build_report_converts_results_to_jsonable_dict() -> None:
    report = build_report(
        _config(),
        actions=["create_tables", "migrate_data", "validate"],
        create_results=[CreateTableResult(table_name="users", success=True, ddl="CREATE TABLE users (...);")],
        migrate_results=[MigrateTableResult(table_name="users", success=True, rows_migrated=2, batches=1)],
        validation_results=[
            ValidationResult(
                table_name="users",
                success=False,
                source_count=2,
                target_count=2,
                row_count_match=True,
                checksum_match=False,
                sample_match=False,
                sample_mismatches=[
                    SampleMismatch(
                        index=0,
                        source_row={"amount": Decimal("12.30")},
                        target_row={"amount": Decimal("99.99")},
                    )
                ],
            )
        ],
    )

    json.dumps(report, ensure_ascii=False)
    assert report["summary"]["overall_status"] == "FAIL"
    assert report["results"]["migrate_data"][0]["rows_migrated"] == 2
    assert report["results"]["validation"][0]["sample_mismatches"][0]["source_row"]["amount"] == "12.30"


def test_render_markdown_report_includes_summary_tables() -> None:
    report = build_report(
        _config(),
        actions=["migrate_data"],
        migrate_results=[MigrateTableResult(table_name="orders", success=False, error="insert failed")],
    )

    markdown = render_markdown_report(report)

    assert "# MySQL to YMatrix Migration Report" in markdown
    assert "## Executive Summary" in markdown
    assert "### Data Migration" in markdown
    assert "| `orders` | **FAIL** | 0 | 0 | insert failed |" in markdown
    assert "### `orders`" in markdown
    assert "| Migrate data | **FAIL** | insert failed |" in markdown


def _config() -> AppConfig:
    return AppConfig(
        source=DatabaseConfig(
            type="mysql",
            host="127.0.0.1",
            port=3306,
            user="root",
            password="secret",
            database="migration_source",
        ),
        target=DatabaseConfig(
            type="ymatrix",
            host="127.0.0.1",
            port=5432,
            user="mxadmin",
            password="secret",
            database="migration_demo",
            schema="public",
        ),
        migration=MigrationConfig(
            tables=["users", "orders", "order_items"],
            batch_size=1000,
            drop_if_exists=True,
        ),
        validation=ValidationConfig(
            enabled=True,
            checksum=True,
            sample_compare=True,
            sample_size=10,
            order_by_primary_key=True,
        ),
        output=OutputConfig(
            result_dir=Path("results"),
            json_report="migration_report.json",
            markdown_report="migration_report.md",
            log_file="migration.log",
        ),
    )
