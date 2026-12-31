"""Shared database, authentication and role dependencies for HTTP routers."""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Path, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import ApiConfig
from database import get_db
from models import Assignment, Schedule, Shift, User
from security import authenticated_user

DbSession = Annotated[Session, Depends(get_db)]
RecordId = Annotated[int, Path(ge=1, le=2147483647)]


def get_config(request: Request) -> ApiConfig:
    return request.app.state.config


Config = Annotated[ApiConfig, Depends(get_config)]
CsrfHeader = Annotated[
    str | None,
    Header(
        alias="X-CSRF-Token",
        description="Required for state-changing requests; read from the CSRF cookie.",
    ),
]


def get_current_user(
    request: Request,
    db: DbSession,
    config: Config,
    csrf_token: CsrfHeader = None,
) -> User:
    return authenticated_user(db, request, config, csrf_token)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_manager(user: CurrentUser) -> User:
    if user.role != "manager":
        raise HTTPException(403, "Tato akce je dostupná jen vedení.")
    return user


def require_staff(user: CurrentUser) -> User:
    if user.role != "staff":
        raise HTTPException(403, "Tato akce je dostupná jen zaměstnancům.")
    return user


ManagerUser = Annotated[User, Depends(require_manager)]
StaffUser = Annotated[User, Depends(require_staff)]


def owned_published_shift(db: Session, shift_id: int, user: User) -> Shift:
    shift = db.get(Shift, shift_id)
    if shift is None:
        raise HTTPException(404, "Směna nebyla nalezena.")
    schedule = db.get(Schedule, shift.schedule_id)
    assigned = db.scalar(
        select(Assignment.id).where(
            Assignment.shift_id == shift.id, Assignment.employee_id == user.id
        )
    )
    if schedule is None or schedule.status != "published" or assigned is None:
        raise HTTPException(403, "Vyber vlastní směnu ve zveřejněném rozpisu.")
    return shift
