# MySQL to YMatrix Migration Report

> Generated at `2026-07-05T14:06:56.759304+00:00`. This report summarizes schema creation, batched data migration, and validation results.

## Executive Summary

| Metric | Value |
| --- | ---: |
| Overall status | **PASS** |
| Tables configured | 3 |
| Tables created | 3/3 |
| Tables migrated | 3/3 |
| Rows migrated | 1309 |
| Tables validated | 3/3 |

## Run Configuration

| Item | Value |
| --- | --- |
| Source | `mysql://127.0.0.1:3306/migration_source` |
| Target | `ymatrix://192.168.175.128:5432/migration_demo` |
| Target schema | `public` |
| Actions | `create_tables, migrate_data, validate` |
| Batch size | `1000` |
| Tables | `users, orders, order_items` |

## Results

### Create Tables

| Table | Status | Error |
| --- | --- | --- |
| `users` | **PASS** | - |
| `orders` | **PASS** | - |
| `order_items` | **PASS** | - |

### Data Migration

| Table | Status | Rows Migrated | Batches | Error |
| --- | --- | ---: | ---: | --- |
| `users` | **PASS** | 103 | 1 | - |
| `orders` | **PASS** | 303 | 1 | - |
| `order_items` | **PASS** | 903 | 1 | - |

### Validation

| Table | Status | Source Count | Target Count | Row Count | Checksum | Sample | Error |
| --- | --- | ---: | ---: | --- | --- | --- | --- |
| `users` | **PASS** | 103 | 103 | **PASS** | **PASS** | **PASS** | - |
| `orders` | **PASS** | 303 | 303 | **PASS** | **PASS** | **PASS** | - |
| `order_items` | **PASS** | 903 | 903 | **PASS** | **PASS** | **PASS** | - |

## Table Details

### `users`

| Stage | Status | Detail |
| --- | --- | --- |
| Create table | **PASS** | completed |
| Migrate data | **PASS** | 103 rows in 1 batches |
| Validate | **PASS** | rows 103/103, checksum **PASS**, sample **PASS** |

### `orders`

| Stage | Status | Detail |
| --- | --- | --- |
| Create table | **PASS** | completed |
| Migrate data | **PASS** | 303 rows in 1 batches |
| Validate | **PASS** | rows 303/303, checksum **PASS**, sample **PASS** |

### `order_items`

| Stage | Status | Detail |
| --- | --- | --- |
| Create table | **PASS** | completed |
| Migrate data | **PASS** | 903 rows in 1 batches |
| Validate | **PASS** | rows 903/903, checksum **PASS**, sample **PASS** |
