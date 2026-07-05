from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path


PRODUCTS = [
    ("Mechanical Keyboard", Decimal("299.90")),
    ("USB Cable", Decimal("9.99")),
    ("Monitor", Decimal("899.00")),
    ("Laptop Stand", Decimal("129.50")),
    ("Wireless Mouse", Decimal("79.90")),
    ("Docking Station", Decimal("499.00")),
    ("Notebook", Decimal("19.90")),
    ("Desk Lamp", Decimal("159.00")),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate MySQL demo data for migration tests.")
    parser.add_argument("--users", type=int, default=100, help="Number of users to generate.")
    parser.add_argument("--orders", type=int, default=300, help="Number of orders to generate.")
    parser.add_argument("--items", type=int, default=900, help="Number of order items to generate.")
    parser.add_argument("--user-start-id", type=int, default=1001, help="First generated users.id value.")
    parser.add_argument("--order-start-id", type=int, default=1001, help="First generated orders.id value.")
    parser.add_argument("--item-start-id", type=int, default=1001, help="First generated order_items.id value.")
    parser.add_argument("--seed", type=int, default=20260705, help="Random seed for reproducible output.")
    parser.add_argument("--output", default="data/generated_data.sql", help="Output SQL file path.")
    args = parser.parse_args()

    if args.users <= 0 or args.orders <= 0 or args.items <= 0:
        parser.error("--users, --orders, and --items must be greater than 0.")
    if args.user_start_id <= 0 or args.order_start_id <= 0 or args.item_start_id <= 0:
        parser.error("--user-start-id, --order-start-id, and --item-start-id must be greater than 0.")

    random.seed(args.seed)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    user_ids = list(range(args.user_start_id, args.user_start_id + args.users))
    order_ids = list(range(args.order_start_id, args.order_start_id + args.orders))
    users = _generate_users(user_ids)
    orders = _generate_orders(order_ids, user_ids)
    order_items = _generate_order_items(args.items, args.item_start_id, order_ids)

    output_path.write_text(
        "\n".join(
            [
                "-- Generated demo data for migration_source.",
                f"-- users.id starts at {args.user_start_id}.",
                f"-- orders.id starts at {args.order_start_id}.",
                f"-- order_items.id starts at {args.item_start_id}.",
                "SET NAMES utf8mb4;",
                "USE migration_source;",
                "",
                _render_insert("users", ["id", "username", "email", "profile", "status", "created_at"], users),
                "",
                _render_insert("orders", ["id", "user_id", "order_no", "amount", "status", "created_at"], orders),
                "",
                _render_insert(
                    "order_items",
                    ["id", "order_id", "product_name", "quantity", "unit_price", "remark", "created_at"],
                    order_items,
                ),
                "",
            ]
        ),
        encoding="utf-8",
    )

    print(f"Generated {len(users)} users, {len(orders)} orders, {len(order_items)} order_items.")
    print(f"Output: {output_path}")
    return 0


def _generate_users(user_ids: list[int]) -> list[tuple[object, ...]]:
    base_time = datetime(2026, 7, 5, 9, 0, 0)
    rows = []
    for index, user_id in enumerate(user_ids, start=1):
        username = f"user_{user_id:04d}"
        email = None if user_id % 17 == 0 else f"{username}@example.com"
        profile = None if user_id % 13 == 0 else f"demo profile {user_id}"
        status = 0 if user_id % 11 == 0 else 1
        created_at = base_time + timedelta(minutes=index)
        rows.append((user_id, username, email, profile, status, created_at))
    return rows


def _generate_orders(order_ids: list[int], user_ids: list[int]) -> list[tuple[object, ...]]:
    base_time = datetime(2026, 7, 5, 10, 0, 0)
    rows = []
    for index, order_id in enumerate(order_ids, start=1):
        user_id = random.choice(user_ids)
        amount = Decimal(random.randint(1000, 200000)) / Decimal("100")
        status = random.choice([1, 1, 1, 2, 3])
        created_at = base_time + timedelta(minutes=index * 2)
        rows.append((order_id, user_id, f"ORD-20260705-{order_id:06d}", amount, status, created_at))
    return rows


def _generate_order_items(count: int, start_id: int, order_ids: list[int]) -> list[tuple[object, ...]]:
    base_time = datetime(2026, 7, 5, 10, 5, 0)
    rows = []
    for index, item_id in enumerate(range(start_id, start_id + count), start=1):
        order_id = random.choice(order_ids)
        product_name, unit_price = random.choice(PRODUCTS)
        quantity = random.randint(1, 5)
        remark = None if item_id % 7 == 0 else f"generated item {item_id}"
        created_at = base_time + timedelta(minutes=index)
        rows.append((item_id, order_id, product_name, quantity, unit_price, remark, created_at))
    return rows


def _render_insert(table_name: str, columns: list[str], rows: list[tuple[object, ...]], chunk_size: int = 200) -> str:
    statements = []
    column_sql = ", ".join(columns)
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start : start + chunk_size]
        values_sql = ",\n".join(
            "(" + ", ".join(_sql_literal(value) for value in row) + ")" for row in chunk
        )
        statements.append(f"INSERT INTO {table_name} ({column_sql}) VALUES\n{values_sql};")
    return "\n\n".join(statements)


def _sql_literal(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, datetime):
        return f"'{value:%Y-%m-%d %H:%M:%S}'"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"
    return str(value)


if __name__ == "__main__":
    raise SystemExit(main())
