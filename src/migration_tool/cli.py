from __future__ import annotations

import argparse
import sys
from pathlib import Path

from migration_tool.config import ConfigError, load_config
from migration_tool.ddl_generator import generate_create_table_sql
from migration_tool.exceptions import MigrationToolError
from migration_tool.logger import setup_logging
from migration_tool.migrator import migrate_tables
from migration_tool.mysql_client import MySQLClient
from migration_tool.reporter import build_report, write_reports
from migration_tool.schema_reader import ColumnSchema, SchemaReader
from migration_tool.table_creator import create_tables
from migration_tool.validator import validate_tables
from migration_tool.ymatrix_client import YMatrixClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="migration-tool",
        description="Migrate and validate data from MySQL to YMatrix.",
        epilog="If no action option is provided, the full workflow runs: create tables, migrate data, validate, write reports.",
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Path to YAML config file.",
    )
    parser.add_argument(
        "--check-connections",
        action="store_true",
        help="Connect to MySQL and YMatrix and run SELECT 1.",
    )
    parser.add_argument(
        "--show-schema",
        action="store_true",
        help="Read configured MySQL table schemas from information_schema and print them.",
    )
    parser.add_argument(
        "--show-ddl",
        action="store_true",
        help="Generate and print YMatrix CREATE TABLE SQL for configured tables.",
    )
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Create configured tables in YMatrix using generated DDL.",
    )
    parser.add_argument(
        "--migrate-data",
        action="store_true",
        help="Migrate configured table data from MySQL to YMatrix in batches.",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate migrated tables with row count, SHA-256 checksum, and sample comparison.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        logger = setup_logging(config.output.result_dir, config.output.log_file)
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    logger.info("Loaded config: %s", Path(args.config))
    logger.info("Source: %s/%s", config.source.host, config.source.database)
    logger.info("Target: %s/%s", config.target.host, config.target.database)
    logger.info("Tables: %s", ", ".join(config.migration.tables))
    logger.info("Batch size: %s", config.migration.batch_size)
    logger.info("Result directory: %s", config.output.result_dir)
    create_results = []
    migrate_results = []
    validation_results = []
    report_actions = []
    exit_code = 0
    run_full = _should_run_full(args)

    if args.check_connections:
        try:
            check_connections(config, logger)
        except MigrationToolError as exc:
            logger.error("Connection check failed: %s", exc)
            return 1

    if args.show_schema:
        try:
            show_schema(config, logger)
        except MigrationToolError as exc:
            logger.error("Schema read failed: %s", exc)
            return 1

    if args.show_ddl:
        try:
            show_ddl(config, logger)
        except MigrationToolError as exc:
            logger.error("DDL generation failed: %s", exc)
            return 1

    if run_full:
        logger.info("No action option provided; running full workflow: create tables, migrate data, validate.")

    if args.create_tables or run_full:
        report_actions.append("create_tables")
        try:
            create_results = create_target_tables(config, logger)
        except MigrationToolError as exc:
            logger.error("Create tables failed before table loop: %s", exc)
            return 1
        if any(not result.success for result in create_results):
            logger.error("One or more tables failed to create.")
            exit_code = 1

    if args.migrate_data or run_full:
        report_actions.append("migrate_data")
        try:
            migrate_results = migrate_data(config, logger)
        except MigrationToolError as exc:
            logger.error("Data migration failed before table loop: %s", exc)
            return 1
        if any(not result.success for result in migrate_results):
            logger.error("One or more tables failed to migrate.")
            exit_code = 1

    if args.validate or run_full:
        report_actions.append("validate")
        try:
            validation_results = validate_data(config, logger)
        except MigrationToolError as exc:
            logger.error("Validation failed before table loop: %s", exc)
            return 1
        if any(not result.success for result in validation_results):
            logger.error("One or more tables failed validation.")
            exit_code = 1

    if report_actions:
        report = build_report(
            config,
            actions=report_actions,
            create_results=create_results,
            migrate_results=migrate_results,
            validation_results=validation_results,
        )
        json_path, markdown_path = write_reports(report, config)
        logger.info("Wrote JSON report: %s", json_path)
        logger.info("Wrote Markdown report: %s", markdown_path)

    logger.info("Command finished.")

    return exit_code


def _should_run_full(args: argparse.Namespace) -> bool:
    return not any(
        [
            args.check_connections,
            args.show_schema,
            args.show_ddl,
            args.create_tables,
            args.migrate_data,
            args.validate,
        ]
    )


def check_connections(config, logger) -> None:
    logger.info("Checking MySQL connection...")
    with MySQLClient(config.source) as mysql_client:
        if not mysql_client.test_connection():
            raise MigrationToolError("MySQL SELECT 1 returned an unexpected result.")
    logger.info("MySQL connection OK.")

    logger.info("Checking YMatrix connection...")
    with YMatrixClient(config.target) as ymatrix_client:
        if not ymatrix_client.test_connection():
            raise MigrationToolError("YMatrix SELECT 1 returned an unexpected result.")
    logger.info("YMatrix connection OK.")


def show_schema(config, logger) -> None:
    logger.info("Reading MySQL table schemas from information_schema...")
    with MySQLClient(config.source) as mysql_client:
        reader = SchemaReader(mysql_client, config.source.database)
        for table_schema in reader.read_tables(config.migration.tables):
            primary_key = ", ".join(table_schema.primary_key) or "-"
            logger.info("Table: %s", table_schema.table_name)
            logger.info("Primary key: %s", primary_key)
            for column in table_schema.columns:
                logger.info("  %s", _format_column(column))


def show_ddl(config, logger) -> None:
    logger.info("Generating YMatrix CREATE TABLE SQL from MySQL information_schema...")
    with MySQLClient(config.source) as mysql_client:
        reader = SchemaReader(mysql_client, config.source.database)
        for table_schema in reader.read_tables(config.migration.tables):
            ddl = generate_create_table_sql(table_schema, schema_name=config.target.schema)
            logger.info("DDL for table %s:\n%s", table_schema.table_name, ddl)


def create_target_tables(config, logger):
    logger.info("Creating YMatrix tables from MySQL information_schema...")
    with MySQLClient(config.source) as mysql_client, YMatrixClient(config.target) as ymatrix_client:
        results = create_tables(
            mysql_client,
            ymatrix_client,
            source_database=config.source.database,
            table_names=config.migration.tables,
            target_schema=config.target.schema,
            drop_if_exists=config.migration.drop_if_exists,
            logger=logger,
        )

    success_count = sum(1 for result in results if result.success)
    failure_count = len(results) - success_count
    logger.info("Create table summary: %s succeeded, %s failed.", success_count, failure_count)
    return results


def migrate_data(config, logger):
    logger.info("Migrating data from MySQL to YMatrix...")
    with MySQLClient(config.source) as mysql_client, YMatrixClient(config.target) as ymatrix_client:
        results = migrate_tables(
            mysql_client,
            ymatrix_client,
            source_database=config.source.database,
            table_names=config.migration.tables,
            target_schema=config.target.schema,
            batch_size=config.migration.batch_size,
            logger=logger,
        )

    success_count = sum(1 for result in results if result.success)
    failure_count = len(results) - success_count
    total_rows = sum(result.rows_migrated for result in results)
    logger.info(
        "Data migration summary: %s succeeded, %s failed, %s rows migrated.",
        success_count,
        failure_count,
        total_rows,
    )
    return results


def validate_data(config, logger):
    if not config.validation.enabled:
        logger.info("Validation is disabled by config.")
        return []

    logger.info("Validating migrated data...")
    with MySQLClient(config.source) as mysql_client, YMatrixClient(config.target) as ymatrix_client:
        results = validate_tables(
            mysql_client,
            ymatrix_client,
            source_database=config.source.database,
            table_names=config.migration.tables,
            target_schema=config.target.schema,
            batch_size=config.migration.batch_size,
            checksum_enabled=config.validation.checksum,
            sample_enabled=config.validation.sample_compare,
            sample_size=config.validation.sample_size,
            logger=logger,
        )

    success_count = sum(1 for result in results if result.success)
    failure_count = len(results) - success_count
    for result in results:
        logger.info(
            "Validation result for %s: rows %s/%s match=%s checksum_match=%s sample_match=%s",
            result.table_name,
            result.source_count,
            result.target_count,
            result.row_count_match,
            result.checksum_match,
            result.sample_match,
        )
    logger.info("Validation summary: %s succeeded, %s failed.", success_count, failure_count)
    return results


def _format_column(column: ColumnSchema) -> str:
    nullable = "NULL" if column.is_nullable else "NOT NULL"
    default = "" if column.default is None else f" DEFAULT {column.default}"
    extra = "" if not column.extra else f" {column.extra}"
    return f"{column.name} {column.column_type} {nullable}{default}{extra}"


if __name__ == "__main__":
    raise SystemExit(main())
