from __future__ import annotations

from typing import Any

from migration_tool.table_creator import create_tables


class FakeMySQLClient:
    def __init__(self, missing_tables: set[str] | None = None) -> None:
        self.missing_tables = missing_tables or set()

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
                    "extra": "auto_increment",
                }
            ]
        if "information_schema.key_column_usage" in sql:
            return [{"column_name": "id"}]
        raise AssertionError(f"Unexpected SQL: {sql}")


class FakeYMatrixClient:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute_statement(self, sql: str) -> None:
        self.statements.append(sql)


def test_create_tables_executes_drop_then_create_when_enabled() -> None:
    ymatrix_client = FakeYMatrixClient()

    results = create_tables(
        FakeMySQLClient(),
        ymatrix_client,
        source_database="migration_source",
        table_names=["users"],
        target_schema="public",
        drop_if_exists=True,
    )

    assert results[0].success is True
    assert ymatrix_client.statements == [
        "DROP TABLE IF EXISTS public.users;",
        "CREATE TABLE public.users (\n    id BIGINT NOT NULL,\n    PRIMARY KEY (id)\n);",
    ]


def test_create_tables_continues_after_single_table_failure() -> None:
    ymatrix_client = FakeYMatrixClient()

    results = create_tables(
        FakeMySQLClient(missing_tables={"users"}),
        ymatrix_client,
        source_database="migration_source",
        table_names=["users", "orders"],
        target_schema="public",
        drop_if_exists=False,
    )

    assert [result.table_name for result in results] == ["users", "orders"]
    assert [result.success for result in results] == [False, True]
    assert len(ymatrix_client.statements) == 1
    assert ymatrix_client.statements[0].startswith("CREATE TABLE public.orders")
