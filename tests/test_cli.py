from __future__ import annotations

from argparse import Namespace

import pytest

from migration_tool.cli import build_parser
from migration_tool.cli import _should_run_full


def test_should_run_full_when_no_action_options_are_set() -> None:
    args = Namespace(
        check_connections=False,
        show_schema=False,
        show_ddl=False,
        create_tables=False,
        migrate_data=False,
        validate=False,
    )

    assert _should_run_full(args) is True


def test_should_not_run_full_when_single_action_is_set() -> None:
    args = Namespace(
        check_connections=False,
        show_schema=False,
        show_ddl=False,
        create_tables=True,
        migrate_data=False,
        validate=False,
    )

    assert _should_run_full(args) is False


def test_parser_supports_help_option(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--help"])

    assert exc_info.value.code == 0
    assert "--config CONFIG" in capsys.readouterr().out
