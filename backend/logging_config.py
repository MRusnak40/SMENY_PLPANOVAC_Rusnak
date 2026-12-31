"""Persistent per-process logs; do not log credentials, cookies or request bodies."""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


def log_directory(directory: str | None = None) -> Path:
    return Path(directory or os.getenv("LOG_DIR", "logs")).resolve()


def configure_logging(directory: str | None = None) -> None:
    root = logging.getLogger()
    target = log_directory(directory)
    filename = target / f"backend-{os.getpid()}.log"
    # Forked workers must replace the inherited parent file before configuring theirs.
    for existing in list(root.handlers):
        if getattr(existing, "_shift_owned", False) and existing.baseFilename != str(
            filename.resolve()
        ):
            root.removeHandler(existing)
            existing.close()
    if any(
        isinstance(h, RotatingFileHandler) and h.baseFilename == str(filename.resolve())
        for h in root.handlers
    ):
        return
    target.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        filename, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    handler._shift_owned = True
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(processName)s[%(process)d] %(threadName)s %(name)s: %(message)s"
        )
    )
    root.addHandler(handler)
    root.setLevel(logging.INFO)
