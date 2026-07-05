from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from migration_tool.config import AppConfig


def build_report(
    config: AppConfig,
    *,
    actions: list[str],
    create_results: list[Any] | None = None,
    migrate_results: list[Any] | None = None,
    validation_results: list[Any] | None = None,
) -> dict[str, Any]:
    create_data = _to_jsonable(create_results or [])
    migrate_data = _to_jsonable(migrate_results or [])
    validation_data = _to_jsonable(validation_results or [])
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "type": config.source.type,
            "host": config.source.host,
            "port": config.source.port,
            "database": config.source.database,
        },
        "target": {
            "type": config.target.type,
            "host": config.target.host,
            "port": config.target.port,
            "database": config.target.database,
            "schema": config.target.schema,
        },
        "actions": actions,
        "tables": config.migration.tables,
        "batch_size": config.migration.batch_size,
        "summary": _build_summary(create_data, migrate_data, validation_data),
        "results": {
            "create_tables": create_data,
            "migrate_data": migrate_data,
            "validation": validation_data,
        },
    }


def write_reports(report: dict[str, Any], config: AppConfig) -> tuple[Path, Path]:
    result_dir = config.output.result_dir
    result_dir.mkdir(parents=True, exist_ok=True)

    json_path = result_dir / config.output.json_report
    markdown_path = result_dir / config.output.markdown_report

    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    markdown_path.write_text(render_markdown_report(report), encoding="utf-8")

    return json_path, markdown_path


def render_markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# MySQL to YMatrix Migration Report",
        "",
        f"> Generated at `{report['generated_at']}`. This report summarizes schema creation, batched data migration, and validation results.",
        "",
        "## Executive Summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Overall status | **{report['summary']['overall_status']}** |",
        f"| Tables configured | {len(report['tables'])} |",
        f"| Tables created | {report['summary']['create_success']}/{report['summary']['create_total']} |",
        f"| Tables migrated | {report['summary']['migrate_success']}/{report['summary']['migrate_total']} |",
        f"| Rows migrated | {report['summary']['rows_migrated']} |",
        f"| Tables validated | {report['summary']['validation_success']}/{report['summary']['validation_total']} |",
        "",
        "## Run Configuration",
        "",
        "| Item | Value |",
        "| --- | --- |",
        f"| Source | `{report['source']['type']}://{report['source']['host']}:{report['source']['port']}/{report['source']['database']}` |",
        f"| Target | `{report['target']['type']}://{report['target']['host']}:{report['target']['port']}/{report['target']['database']}` |",
        f"| Target schema | `{report['target'].get('schema') or '-'}` |",
        f"| Actions | `{', '.join(report['actions']) or '-'}` |",
        f"| Batch size | `{report['batch_size']}` |",
        f"| Tables | `{', '.join(report['tables'])}` |",
        "",
        "## Results",
        "",
    ]

    lines.extend(_render_create_table_section(report["results"]["create_tables"]))
    lines.extend(_render_migrate_section(report["results"]["migrate_data"]))
    lines.extend(_render_validation_section(report["results"]["validation"]))
    lines.extend(_render_table_details(report))

    return "\n".join(lines).rstrip() + "\n"


def _render_create_table_section(results: list[dict[str, Any]]) -> list[str]:
    if not results:
        return []

    lines = [
        "### Create Tables",
        "",
        "| Table | Status | Error |",
        "| --- | --- | --- |",
    ]
    for result in results:
        lines.append(
            f"| `{result['table_name']}` | {_status(result['success'])} | {_cell(result.get('error'))} |"
        )
    lines.append("")
    return lines


def _render_migrate_section(results: list[dict[str, Any]]) -> list[str]:
    if not results:
        return []

    lines = [
        "### Data Migration",
        "",
        "| Table | Status | Rows Migrated | Batches | Error |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for result in results:
        lines.append(
            f"| `{result['table_name']}` | {_status(result['success'])} | "
            f"{result.get('rows_migrated', 0)} | {result.get('batches', 0)} | {_cell(result.get('error'))} |"
        )
    lines.append("")
    return lines


def _render_validation_section(results: list[dict[str, Any]]) -> list[str]:
    if not results:
        return []

    lines = [
        "### Validation",
        "",
        "| Table | Status | Source Count | Target Count | Row Count | Checksum | Sample | Error |",
        "| --- | --- | ---: | ---: | --- | --- | --- | --- |",
    ]
    for result in results:
        lines.append(
            f"| `{result['table_name']}` | {_status(result['success'])} | "
            f"{_cell(result.get('source_count'))} | {_cell(result.get('target_count'))} | "
            f"{_status(result.get('row_count_match'))} | {_status(result.get('checksum_match'))} | "
            f"{_status(result.get('sample_match'))} | {_cell(result.get('error'))} |"
        )
    lines.append("")
    return lines


def _render_table_details(report: dict[str, Any]) -> list[str]:
    create_by_table = _index_by_table(report["results"]["create_tables"])
    migrate_by_table = _index_by_table(report["results"]["migrate_data"])
    validation_by_table = _index_by_table(report["results"]["validation"])

    if not create_by_table and not migrate_by_table and not validation_by_table:
        return []

    lines = [
        "## Table Details",
        "",
    ]

    for table_name in report["tables"]:
        create_result = create_by_table.get(table_name)
        migrate_result = migrate_by_table.get(table_name)
        validation_result = validation_by_table.get(table_name)

        lines.extend(
            [
                f"### `{table_name}`",
                "",
                "| Stage | Status | Detail |",
                "| --- | --- | --- |",
                f"| Create table | {_stage_status(create_result)} | {_stage_detail(create_result, 'ddl')} |",
                f"| Migrate data | {_stage_status(migrate_result)} | {_migrate_detail(migrate_result)} |",
                f"| Validate | {_stage_status(validation_result)} | {_validation_detail(validation_result)} |",
                "",
            ]
        )

        if validation_result and validation_result.get("sample_mismatches"):
            lines.extend(_render_sample_mismatches(validation_result))

    return lines


def _render_sample_mismatches(result: dict[str, Any]) -> list[str]:
    lines = [
        "Sample mismatches:",
        "",
        "| Index | Source Row | Target Row |",
        "| ---: | --- | --- |",
    ]
    for mismatch in result.get("sample_mismatches", [])[:5]:
        lines.append(
            f"| {mismatch.get('index')} | `{_compact_json(mismatch.get('source_row'))}` | `{_compact_json(mismatch.get('target_row'))}` |"
        )
    lines.append("")
    return lines


def _build_summary(
    create_results: list[dict[str, Any]],
    migrate_results: list[dict[str, Any]],
    validation_results: list[dict[str, Any]],
) -> dict[str, Any]:
    create_success = _count_success(create_results)
    migrate_success = _count_success(migrate_results)
    validation_success = _count_success(validation_results)
    has_failure = any(
        not result.get("success", False)
        for result in create_results + migrate_results + validation_results
    )
    return {
        "overall_status": "FAIL" if has_failure else "PASS",
        "create_total": len(create_results),
        "create_success": create_success,
        "migrate_total": len(migrate_results),
        "migrate_success": migrate_success,
        "rows_migrated": sum(int(result.get("rows_migrated") or 0) for result in migrate_results),
        "validation_total": len(validation_results),
        "validation_success": validation_success,
    }


def _count_success(results: list[dict[str, Any]]) -> int:
    return sum(1 for result in results if result.get("success") is True)


def _index_by_table(results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(result["table_name"]): result for result in results}


def _stage_status(result: dict[str, Any] | None) -> str:
    if result is None:
        return "SKIP"
    return _status(result.get("success"))


def _stage_detail(result: dict[str, Any] | None, success_key: str) -> str:
    if result is None:
        return "-"
    if result.get("success"):
        return "completed" if not result.get(success_key) else "completed"
    return _cell(result.get("error"))


def _migrate_detail(result: dict[str, Any] | None) -> str:
    if result is None:
        return "-"
    if not result.get("success"):
        return _cell(result.get("error"))
    return f"{result.get('rows_migrated', 0)} rows in {result.get('batches', 0)} batches"


def _validation_detail(result: dict[str, Any] | None) -> str:
    if result is None:
        return "-"
    if not result.get("success"):
        return _cell(result.get("error")) if result.get("error") else "validation mismatch"
    return (
        f"rows {result.get('source_count')}/{result.get('target_count')}, "
        f"checksum {_status(result.get('checksum_match'))}, "
        f"sample {_status(result.get('sample_match'))}"
    )


def _compact_json(value: Any) -> str:
    if value is None:
        return "-"
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("|", "\\|")


def _to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return _to_jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(key): _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _status(value: Any) -> str:
    return "**PASS**" if bool(value) else "**FAIL**"


def _cell(value: Any) -> str:
    if value is None:
        return "-"
    text = str(value).replace("|", "\\|").replace("\n", " ")
    return text
