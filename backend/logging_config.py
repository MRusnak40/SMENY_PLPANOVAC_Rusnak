"""Persistent per-process logs; do not log credentials, cookies or request bodies."""

# - Python log messages and writers.
import logging
# - Operating system and environment helpers.
import os
# - Python log messages and writers.
from logging.handlers import RotatingFileHandler
# - Filesystem path objects.
from pathlib import Path


# === Method: log_directory ===
# Finds the log folder from the argument, environment, or default.
# Input directory: Folder path supplied by caller.
# Returns: Path.
def log_directory(directory: str | None = None) -> Path:
    # - Return the computed result.
    # - Read and validate URL identifier.
    return Path(directory or os.getenv("LOG_DIR", "logs")).resolve()


# === Method: configure_logging ===
# Sets up one rotating log file for the current process.
# Input directory: Folder path supplied by caller.
# Returns: None.
def configure_logging(directory: str | None = None) -> None:
    # - Root logger shared by modules.
    root = logging.getLogger()
    # - Destination object or log directory.
    target = log_directory(directory)
    # - Log filename containing process ID.
    filename = target / f"backend-{os.getpid()}.log"
    # Forked workers must replace the inherited parent file before configuring theirs.
    # - Process each item or condition.
    for existing in list(root.handlers):
        # - Check current process log handler.
        # - getattr(): Read attribute using its name.
        # - str(): Convert value to text.
        if getattr(existing, "_shift_owned", False) and existing.baseFilename != str(
            filename.resolve()
        ):
            # - Detach an old log writer.
            root.removeHandler(existing)
            # - Close this resource.
            existing.close()
    # - Check current process log handler.
    if any(
        # - str(): Convert value to text.
        isinstance(h, RotatingFileHandler) and h.baseFilename == str(filename.resolve())
        for h in root.handlers
    ):
        # - Finish without a return value.
        return
    # - Create the required folder.
    # - parents=True: Create missing parent folders.
    # - exist_ok=True: Allow an existing folder.
    target.mkdir(parents=True, exist_ok=True)
    # - Rotating log file writer.
    handler = RotatingFileHandler(
        # - maxBytes=5000000: Maximum bytes before log rotation.
        # - backupCount=3: Number of rotated log backups.
        # - encoding='utf-8': Text file character encoding.
        filename, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    handler._shift_owned = True
    # - Define the log record layout.
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(processName)s[%(process)d] %(threadName)s %(name)s: %(message)s"
        )
    )
    # - Attach the log file writer.
    root.addHandler(handler)
    # - Set minimum recorded log level.
    root.setLevel(logging.INFO)
