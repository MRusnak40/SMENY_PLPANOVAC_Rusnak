from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from dependencies import ManagerUser
from log_reader import read_log_tail
from logging_config import log_directory

router = APIRouter(tags=["Logs"])
WEB = Path(__file__).resolve().parents[1] / "web" / "logs"


class LogEntry(BaseModel):
    file: str
    text: str


class LogTail(BaseModel):
    entries: list[LogEntry]
    files: int
    truncated: bool
    unavailable: int


@router.get("/logs", include_in_schema=False)
def logs_page():
    # The shell contains no log data; authentication is enforced by /api/logs.
    return FileResponse(WEB / "index.html", media_type="text/html")


@router.get("/logs/assets/app.mjs", include_in_schema=False)
def logs_script():
    return FileResponse(WEB / "app.mjs", media_type="text/javascript")


@router.get("/logs/assets/style.css", include_in_schema=False)
def logs_style():
    return FileResponse(WEB / "style.css", media_type="text/css")


@router.get("/api/logs", response_model=LogTail)
def logs_tail(user: ManagerUser, limit: Annotated[int, Query(ge=1, le=500)] = 200):
    try:
        return read_log_tail(log_directory(), limit)
    except OSError:
        raise HTTPException(503, "Logy teď nejsou dostupné.") from None
