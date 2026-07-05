from __future__ import annotations

from typing import Any

from migration_tool.migrator import migrate_tables


class FakeMySQLClient:
    def __init__(self, missing_tables: set[str] | None = None) -> None:
        self.missing_tables = missing_tables or set()
        self.batch_reads: list[tuple[str, int]] = []

    def execute_query(self, sql: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        table_name = params[1] if params else ""
        if table_name in self.missing_tables:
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
                    "column_name": "username",
                    "data_type": "varchar",
                    "column_type": "varchar(100)",
                    "ordinal_position": 2,
                    "is_nullable": "NO",
                    "column_default": None,
                    "character_maximum_length": 100,
                    "numeric_precision": None,
                    "numeric_scale": None,
                    "datetime_precision": None,
                    "extra": "",
                },
            ]
        if "information_schema.key_column_usage" in sql:
            return [{"column_name": "id"}]
        raise AssertionError(f"Unexpected SQL: {sql}")

    def fetch_table_batches(self, table_name: str, columns: list[str], batch_size: int, order_by: list[str] | None = None):
        self.batch_reads.append((table_name, batch_size))
        yield [{"id": 1, "username": "alice"}]
        yield [{"id": 2, "username": "bob"}]


class FakeYMatrixClient:
    def __init__(self) -> None:
        self.inserts: list[tuple[str, list[str], list[tuple[Any, ...]], str | None]] = []

    def insert_rows(
        self,
        table_name: str,
        columns: list[str],
        rows: list[tuple[Any, ...]],
        schema_name: str | None = None,
    ) -> None:
        self.inserts.append((table_name, columns, rows, schema_name))


def test_migrate_tables_reads_batches_and_inserts_rows() -> None:
    mysql_client = FakeMySQLClient()
    ymatrix_client = FakeYMatrixClient()

    results = migrate_tables(
        mysql_client,
        ymatrix_client,
        source_database="migration_source",
        table_names=["users"],
        target_schema="public",
        batch_size=1,
    )

    assert results[0].success is True
    assert results[0].rows_migrated == 2
    assert results[0].batches == 2
    assert mysql_client.batch_reads == [("users", 1)]
    assert ymatrix_client.inserts == [
        ("users", ["id", "username"], [(1, "alice")], "public"),
        ("users", ["id", "username"], [(2, "bob")], "public"),
    ]


def test_migrate_tables_continues_after_single_table_failure() -> None:
    mysql_client = FakeMySQLClient(missing_tables={"users"})
    ymatrix_client = FakeYMatrixClient()

    results = migrate_tables(
        mysql_client,
        ymatrix_client,
        source_database="migration_source",
        table_names=["users", "orders"],
        target_schema="public",
        batch_size=1000,
    )

    assert [result.table_name for result in results] == ["users", "orders"]
    assert [result.success for result in results] == [False, True]
    assert results[1].rows_migrated == 2
