from __future__ import annotations

import logging
from pathlib import Path


def setup_logging(result_dir: str | Path, log_file: str) -> logging.Logger:
    result_path = Path(result_dir)
    result_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("migration_tool")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    file_handler = logging.FileHandler(result_path / log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger

