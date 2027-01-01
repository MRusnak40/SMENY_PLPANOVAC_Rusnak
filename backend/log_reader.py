"""Bounded tail reads across backend/worker logs, including rotated files."""

# - Operating system and environment helpers.
import os
# - Text pattern matching helpers.
import re
# - File type checking helpers.
import stat
# - Calendar dates, timestamps, and durations.
from datetime import datetime
# - Filesystem path objects.
from pathlib import Path

# - Allowed backend log filename format.
_NAME = re.compile(r"backend-[0-9]+\.log(?:\.[1-3])?\Z")
# - Log timestamp matching pattern.
_TIMESTAMP = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})\b")
# - Maximum inspected log file count.
MAX_FILES = 64
# - Maximum bytes read per file.
MAX_READ_BYTES = 32768
# - Maximum characters per log record.
MAX_RECORD_CHARS = 8192
# - Maximum returned log text size.
MAX_RESPONSE_CHARS = 262144


# === Method: _records ===
# Reads a limited file tail and joins lines that belong to one log record.
# Input path: File path supplied by caller.
# Input fallback_time: File timestamp from calling reader.
# Returns: list[tuple[str, str, bool]].
def _records(path: Path, fallback_time: str) -> list[tuple[str, str, bool]]:
    # - Combined file-opening safety options.
    flags = (
        os.O_RDONLY
        # - getattr(): Read attribute using its name.
        | getattr(os, "O_BINARY", 0)
        # - getattr(): Read attribute using its name.
        | getattr(os, "O_NOFOLLOW", 0)
        # - getattr(): Read attribute using its name.
        | getattr(os, "O_NONBLOCK", 0)
    )
    # - Close file automatically after block.
    with os.fdopen(os.open(path, flags), "rb") as stream:
        # - Filesystem metadata for open file.
        info = os.fstat(stream.fileno())
        # - Check permitted file/text format.
        if not stat.S_ISREG(info.st_mode):
            # - Return the computed result.
            return []
        # - Starting date or file offset.
        start = max(0, info.st_size - MAX_READ_BYTES)
        # - Skip file bytes before tail.
        if start:
            # - Move to this file position.
            stream.seek(start - 1)
            # - Detect an incomplete first line.
            if stream.read(1) != b"\n":
                # Discard only an incomplete first line, with a bounded read.
                # - Skip this partial file line.
                stream.readline(MAX_READ_BYTES)
        # - Byte data from log file.
        data = stream.read(MAX_READ_BYTES)
    # A worker may still be writing its final line; expose it on the next poll.
    # - Hide unfinished final log line.
    if not data.endswith(b"\n"):
        # - Byte data from log file.
        data = data.rsplit(b"\n", 1)[0] if b"\n" in data else b""
    # - Collected records for processing.
    records: list[tuple[str, str, bool]] = []
    # - Process each item or condition.
    # - errors='replace': Invalid text decoding policy.
    for line in data.decode("utf-8", errors="replace").splitlines():
        # - Timestamp matched in log line.
        timestamp = _TIMESTAMP.match(line)
        # - Start a new log record.
        if timestamp or not records:
            # - Add item to this list.
            records.append(
                (
                    timestamp[1] if timestamp else fallback_time,
                    line[:MAX_RECORD_CHARS],
                    # - len(): Count text characters or items.
                    len(line) > MAX_RECORD_CHARS,
                )
            )
        else:
            # - Unpack values into separate variables.
            key, text, clipped = records[-1]
            # - Text joined across record lines.
            joined = text + "\n" + line
            # - Collected records for processing.
            records[-1] = (
                key,
                joined[:MAX_RECORD_CHARS],
                # - len(): Count text characters or items.
                clipped or len(joined) > MAX_RECORD_CHARS,
            )
    # - Return the prepared result.
    return records


# === Method: read_log_tail ===
# Combines recent log records and limits the response size.
# Input directory: Folder path supplied by caller.
# Input limit: Maximum count supplied by caller.
# Returns: dict.
def read_log_tail(directory: Path, limit: int = 200) -> dict:
    # - Matching log files with metadata.
    candidates = []
    # - Count of unreadable log files.
    unavailable = 0
    # - Handle expected operation failures.
    try:
        paths = directory.iterdir()
        # - Process each item or condition.
        for path in paths:
            # - Check permitted file/text format.
            if not _NAME.fullmatch(path.name) or path.is_symlink():
                # - Skip to next loop item.
                continue
            # - Handle expected operation failures.
            try:
                # - Filesystem metadata for open file.
                info = path.stat()
                # - Check permitted file/text format.
                if stat.S_ISREG(info.st_mode):
                    # - Add item to this list.
                    candidates.append((info.st_mtime, info.st_size, path))
            # - Handle missing or rotated file.
            except FileNotFoundError:
                # - Skip to next loop item.
                continue
            # - Handle filesystem access failure.
            except OSError:
                # - Update running counter or flag.
                unavailable += 1
    # - Handle missing or rotated file.
    except FileNotFoundError:
        # - Return named response data.
        return {"entries": [], "files": 0, "truncated": False, "unavailable": 0}

    # - Sort collected records in place.
    # - lambda: Small unnamed callback function.
    candidates.sort(key=lambda item: (item[0], item[2].name), reverse=True)
    # - Whether some output was omitted.
    # - len(): Count text characters or items.
    truncated = len(candidates) > MAX_FILES
    # - Collected attempts or log records.
    entries = []
    # - Process each item or condition.
    for modified, size, path in candidates[:MAX_FILES]:
        # - Update running counter or flag.
        truncated |= size > MAX_READ_BYTES
        # - Handle expected operation failures.
        try:
            # - File timestamp for undated text.
            fallback = datetime.fromtimestamp(modified).strftime(
                "%Y-%m-%d %H:%M:%S,000"
            )
            # - Process each item or condition.
            for index, (timestamp, text, clipped) in enumerate(
                _records(path, fallback)
            ):
                # - Update running counter or flag.
                truncated |= clipped
                # - Add item to this list.
                entries.append((timestamp, path.name, index, text))
        # - Handle missing or rotated file.
        except FileNotFoundError:
            # Rotation between listing and opening is normal.
            # - Skip to next loop item.
            continue
        # - Handle filesystem access failure.
        except OSError:
            # - Update running counter or flag.
            unavailable += 1
    # - Sort collected records in place.
    # - lambda: Small unnamed callback function.
    entries.sort(key=lambda entry: entry[:3])
    # - Update running counter or flag.
    # - len(): Count text characters or items.
    truncated |= len(entries) > limit
    # - Newest entries within requested limit.
    selected = entries[-limit:]
    # - Remaining lifetime or size budget.
    remaining = MAX_RESPONSE_CHARS
    # - Operation output for further checks.
    result = []
    # - Process each item or condition.
    for _, name, _, text in reversed(selected):
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        if len(text) > remaining:
            # - Whether some output was omitted.
            truncated = True
            # - Stop processing this loop.
            break
        # - Add item to this list.
        result.append({"file": name, "text": text})
        # - Update running counter or flag.
        # - len(): Count text characters or items.
        remaining -= len(text)
    # - Return named response data.
    return {
        # - entries: Returned log record list.
        "entries": list(reversed(result)),
        # - files: Number of inspected files.
        # - len(): Count text characters or items.
        "files": min(len(candidates), MAX_FILES),
        # - truncated: Some log data was omitted.
        "truncated": truncated,
        # - unavailable: Number of unreadable files.
        "unavailable": unavailable,
    }
