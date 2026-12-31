"""Bounded tail reads across backend/worker logs, including rotated files."""

import os
import re
import stat
from datetime import datetime
from pathlib import Path

_NAME = re.compile(r"backend-[0-9]+\.log(?:\.[1-3])?\Z")
_TIMESTAMP = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})\b")
MAX_FILES = 64
MAX_READ_BYTES = 32768
MAX_RECORD_CHARS = 8192
MAX_RESPONSE_CHARS = 262144


def _records(path: Path, fallback_time: str) -> list[tuple[str, str, bool]]:
    flags = (
        os.O_RDONLY
        | getattr(os, "O_BINARY", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            return []
        start = max(0, info.st_size - MAX_READ_BYTES)
        if start:
            stream.seek(start - 1)
            if stream.read(1) != b"\n":
                # Discard only an incomplete first line, with a bounded read.
                stream.readline(MAX_READ_BYTES)
        data = stream.read(MAX_READ_BYTES)
    # A worker may still be writing its final line; expose it on the next poll.
    if not data.endswith(b"\n"):
        data = data.rsplit(b"\n", 1)[0] if b"\n" in data else b""
    records: list[tuple[str, str, bool]] = []
    for line in data.decode("utf-8", errors="replace").splitlines():
        timestamp = _TIMESTAMP.match(line)
        if timestamp or not records:
            records.append(
                (
                    timestamp[1] if timestamp else fallback_time,
                    line[:MAX_RECORD_CHARS],
                    len(line) > MAX_RECORD_CHARS,
                )
            )
        else:
            key, text, clipped = records[-1]
            joined = text + "\n" + line
            records[-1] = (
                key,
                joined[:MAX_RECORD_CHARS],
                clipped or len(joined) > MAX_RECORD_CHARS,
            )
    return records


def read_log_tail(directory: Path, limit: int = 200) -> dict:
    candidates = []
    unavailable = 0
    try:
        paths = directory.iterdir()
        for path in paths:
            if not _NAME.fullmatch(path.name) or path.is_symlink():
                continue
            try:
                info = path.stat()
                if stat.S_ISREG(info.st_mode):
                    candidates.append((info.st_mtime, info.st_size, path))
            except FileNotFoundError:
                continue
            except OSError:
                unavailable += 1
    except FileNotFoundError:
        return {"entries": [], "files": 0, "truncated": False, "unavailable": 0}

    candidates.sort(key=lambda item: (item[0], item[2].name), reverse=True)
    truncated = len(candidates) > MAX_FILES
    entries = []
    for modified, size, path in candidates[:MAX_FILES]:
        truncated |= size > MAX_READ_BYTES
        try:
            fallback = datetime.fromtimestamp(modified).strftime(
                "%Y-%m-%d %H:%M:%S,000"
            )
            for index, (timestamp, text, clipped) in enumerate(
                _records(path, fallback)
            ):
                truncated |= clipped
                entries.append((timestamp, path.name, index, text))
        except FileNotFoundError:
            # Rotation between listing and opening is normal.
            continue
        except OSError:
            unavailable += 1
    entries.sort(key=lambda entry: entry[:3])
    truncated |= len(entries) > limit
    selected = entries[-limit:]
    remaining = MAX_RESPONSE_CHARS
    result = []
    for _, name, _, text in reversed(selected):
        if len(text) > remaining:
            truncated = True
            break
        result.append({"file": name, "text": text})
        remaining -= len(text)
    return {
        "entries": list(reversed(result)),
        "files": min(len(candidates), MAX_FILES),
        "truncated": truncated,
        "unavailable": unavailable,
    }
