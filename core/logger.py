from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_LOGGER_NAME = "guardian"
_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_MAX_BYTES = 10 * 1024 * 1024  # 10 MiB per file
_BACKUP_COUNT = 5


def setup_logging(log_dir: str = "logs", level: str = "INFO") -> logging.Logger:
    root = logging.getLogger(_LOGGER_NAME)
    if root.handlers:
        return root

    root.setLevel(level.upper())
    root.propagate = False

    Path(log_dir).mkdir(parents=True, exist_ok=True)
    log_path = Path(log_dir) / "guardian.log"

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    console_handler = logging.StreamHandler(sys.stdout)

    formatter = logging.Formatter(_FORMAT, datefmt=_DATE_FORMAT)
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    root.addHandler(file_handler)
    root.addHandler(console_handler)
    return root


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"{_LOGGER_NAME}.{name}")
