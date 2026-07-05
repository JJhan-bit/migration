from pathlib import Path

import pytest

from migration_tool.config import ConfigError, load_config


def test_load_config_parses_example_file() -> None:
    config = load_config(Path("config.example.yaml"))

    assert config.source.database == "migration_source"
    assert config.target.database == "migration_demo"
    assert config.migration.tables == ["users", "orders", "order_items"]
    assert config.migration.batch_size == 1000
    assert config.output.result_dir == Path("results")


def test_load_config_rejects_missing_tables() -> None:
    with pytest.raises(ConfigError, match="migration.tables"):
        load_config(Path("tests/fixtures/missing_tables.yaml"))
