from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """Raised when the YAML configuration is missing required values."""


@dataclass(frozen=True)
class DatabaseConfig:
    type: str
    host: str
    port: int
    user: str
    password: str
    database: str
    charset: str | None = None
    schema: str | None = None


@dataclass(frozen=True)
class MigrationConfig:
    tables: list[str]
    batch_size: int
    drop_if_exists: bool


@dataclass(frozen=True)
class ValidationConfig:
    enabled: bool
    checksum: bool
    sample_compare: bool
    sample_size: int
    order_by_primary_key: bool


@dataclass(frozen=True)
class OutputConfig:
    result_dir: Path
    json_report: str
    markdown_report: str
    log_file: str


@dataclass(frozen=True)
class AppConfig:
    source: DatabaseConfig
    target: DatabaseConfig
    migration: MigrationConfig
    validation: ValidationConfig
    output: OutputConfig


def load_config(config_path: str | Path) -> AppConfig:
    path = Path(config_path)
    if not path.exists():
        raise ConfigError(f"Config file does not exist: {path}")

    with path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file)

    if not isinstance(raw, dict):
        raise ConfigError("Config file must contain a YAML mapping.")

    source = _parse_database_config(_require_section(raw, "source"), "source")
    target = _parse_database_config(_require_section(raw, "target"), "target")
    migration = _parse_migration_config(_require_section(raw, "migration"))
    validation = _parse_validation_config(raw.get("validation", {}))
    output = _parse_output_config(raw.get("output", {}))

    return AppConfig(
        source=source,
        target=target,
        migration=migration,
        validation=validation,
        output=output,
    )


def _require_section(raw: dict[str, Any], name: str) -> dict[str, Any]:
    section = raw.get(name)
    if not isinstance(section, dict):
        raise ConfigError(f"Missing or invalid section: {name}")
    return section


def _require_value(section: dict[str, Any], section_name: str, key: str) -> Any:
    value = section.get(key)
    if value in (None, ""):
        raise ConfigError(f"Missing required config value: {section_name}.{key}")
    return value


def _parse_database_config(section: dict[str, Any], section_name: str) -> DatabaseConfig:
    return DatabaseConfig(
        type=str(_require_value(section, section_name, "type")),
        host=str(_require_value(section, section_name, "host")),
        port=int(_require_value(section, section_name, "port")),
        user=str(_require_value(section, section_name, "user")),
        password=str(section.get("password", "")),
        database=str(_require_value(section, section_name, "database")),
        charset=_optional_str(section.get("charset")),
        schema=_optional_str(section.get("schema")),
    )


def _parse_migration_config(section: dict[str, Any]) -> MigrationConfig:
    tables = section.get("tables")
    if not isinstance(tables, list) or not tables or not all(isinstance(item, str) for item in tables):
        raise ConfigError("migration.tables must be a non-empty list of table names.")

    batch_size = int(section.get("batch_size", 1000))
    if batch_size <= 0:
        raise ConfigError("migration.batch_size must be greater than 0.")

    return MigrationConfig(
        tables=tables,
        batch_size=batch_size,
        drop_if_exists=bool(section.get("drop_if_exists", False)),
    )


def _parse_validation_config(section: dict[str, Any]) -> ValidationConfig:
    return ValidationConfig(
        enabled=bool(section.get("enabled", True)),
        checksum=bool(section.get("checksum", True)),
        sample_compare=bool(section.get("sample_compare", True)),
        sample_size=int(section.get("sample_size", 10)),
        order_by_primary_key=bool(section.get("order_by_primary_key", True)),
    )


def _parse_output_config(section: dict[str, Any]) -> OutputConfig:
    return OutputConfig(
        result_dir=Path(str(section.get("result_dir", "results"))),
        json_report=str(section.get("json_report", "migration_report.json")),
        markdown_report=str(section.get("markdown_report", "migration_report.md")),
        log_file=str(section.get("log_file", "migration.log")),
    )


def _optional_str(value: Any) -> str | None:
    if value in (None, ""):
        return None
    return str(value)

