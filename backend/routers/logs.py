# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - Filesystem path objects.
from pathlib import Path
# - Type hints and validation metadata.
from typing import Annotated

# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException, Query
# - HTTP framework and dependency helpers.
from fastapi.responses import FileResponse
# - Input validation and schema helpers.
from pydantic import BaseModel

# - Injected database and permission dependencies.
from dependencies import ManagerUser
# - Limited log file reading helpers.
from log_reader import read_log_tail
# - Shared persistent logging setup.
from logging_config import log_directory

# - HTTP route group.
# - tags: API documentation group labels.
router = APIRouter(tags=["Logs"])
# - Static log viewer assets directory.
# - Read and validate URL identifier.
WEB = Path(__file__).resolve().parents[1] / "web" / "logs"


# === Class: LogEntry ===
# Defines typed fields that Pydantic reads and validates.
class LogEntry(BaseModel):
    # - Source log filename.
    file: str
    # - Displayed log record text.
    text: str


# === Class: LogTail ===
# Defines typed fields that Pydantic reads and validates.
class LogTail(BaseModel):
    # - Collected attempts or log records.
    entries: list[LogEntry]
    # - Number of inspected files.
    files: int
    # - Whether some output was omitted.
    truncated: bool
    # - Count of unreadable log files.
    unavailable: int


# === Method: logs_page ===
# Returns the log viewer page without private log records.
# Inputs: No arguments from caller.
# - Register this HTTP route handler.
# - include_in_schema=False: Include route in API docs.
@router.get("/logs", include_in_schema=False)
def logs_page():
    # The shell contains no log data; authentication is enforced by /api/logs.
    # - Return the computed result.
    # - media_type='text/html': Returned file content type.
    return FileResponse(WEB / "index.html", media_type="text/html")


# === Method: logs_script ===
# Returns the JavaScript file used by the log viewer.
# Inputs: No arguments from caller.
# - Register this HTTP route handler.
# - include_in_schema=False: Include route in API docs.
@router.get("/logs/assets/app.mjs", include_in_schema=False)
def logs_script():
    # - Return the computed result.
    # - media_type='text/javascript': Returned file content type.
    return FileResponse(WEB / "app.mjs", media_type="text/javascript")


# === Method: logs_style ===
# Returns the CSS file used by the log viewer.
# Inputs: No arguments from caller.
# - Register this HTTP route handler.
# - include_in_schema=False: Include route in API docs.
@router.get("/logs/assets/style.css", include_in_schema=False)
def logs_style():
    # - Return the computed result.
    # - media_type='text/css': Returned file content type.
    return FileResponse(WEB / "style.css", media_type="text/css")


# === Method: logs_tail ===
# Returns recent log records after checking the manager role.
# Input user: Manager from role-checking FastAPI dependency.
# Input limit: Maximum count supplied by caller.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.get("/api/logs", response_model=LogTail)
# - Read and validate URL query.
# - ge=1: Minimum allowed value, included.
# - le=500: Maximum allowed value, included.
def logs_tail(user: ManagerUser, limit: Annotated[int, Query(ge=1, le=500)] = 200):
    # - Handle expected operation failures.
    try:
        # - Return the computed result.
        return read_log_tail(log_directory(), limit)
    # - Handle filesystem access failure.
    except OSError:
        # - Report temporarily unavailable resource.
        raise HTTPException(503, "Logy teď nejsou dostupné.") from None
