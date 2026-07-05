from __future__ import annotations

from migration_tool.ddl_generator import generate_create_table_sql, generate_drop_table_sql
from migration_tool.schema_reader import ColumnSchema, TableSchema


def test_generate_create_table_sql_for_users_table() -> None:
    table = TableSchema(
        table_name="users",
        columns=[
            _column("id", "bigint", "bigint", is_nullable=False),
            _column("username", "varchar", "varchar(100)", is_nullable=False, character_maximum_length=100),
            _column("email", "varchar", "varchar(200)", character_maximum_length=200),
            _column("profile", "text", "text"),
            _column("status", "int", "int", is_nullable=False),
            _column("created_at", "datetime", "datetime", is_nullable=False),
            _column("updated_at", "timestamp", "timestamp"),
        ],
        primary_key=["id"],
    )

    assert generate_create_table_sql(table, schema_name="public") == (
        "CREATE TABLE public.users (\n"
        "    id BIGINT NOT NULL,\n"
        "    username VARCHAR(100) NOT NULL,\n"
        "    email VARCHAR(200),\n"
        "    profile TEXT,\n"
        "    status INTEGER NOT NULL,\n"
        "    created_at TIMESTAMP NOT NULL,\n"
        "    updated_at TIMESTAMP,\n"
        "    PRIMARY KEY (id)\n"
        ");"
    )


def test_generate_create_table_sql_quotes_unusual_identifiers() -> None:
    table = TableSchema(
        table_name="order-items",
        columns=[_column("select", "int", "int")],
        primary_key=[],
    )

    assert generate_create_table_sql(table) == (
        'CREATE TABLE "order-items" (\n'
        '    "select" INTEGER\n'
        ");"
    )


def test_generate_drop_table_sql() -> None:
    assert generate_drop_table_sql("users", schema_name="public") == "DROP TABLE IF EXISTS public.users;"


def _column(
    name: str,
    data_type: str,
    column_type: str,
    *,
    is_nullable: bool = True,
    character_maximum_length: int | None = None,
    numeric_precision: int | None = None,
    numeric_scale: int | None = None,
) -> ColumnSchema:
    return ColumnSchema(
        name=name,
        data_type=data_type,
        column_type=column_type,
        ordinal_position=1,
        is_nullable=is_nullable,
        default=None,
        character_maximum_length=character_maximum_length,
        numeric_precision=numeric_precision,
        numeric_scale=numeric_scale,
        datetime_precision=None,
        extra="",
    )
