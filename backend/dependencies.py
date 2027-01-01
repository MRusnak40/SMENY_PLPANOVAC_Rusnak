"""Shared database, authentication and role dependencies for HTTP routers."""
# - Annotated: Type plus dependency metadata.
# - Depends: FastAPI calls the provider.

# - Type hints and validation metadata.
from typing import Annotated

# - HTTP framework and dependency helpers.
from fastapi import Depends, Header, HTTPException, Path, Request
# - Database models, sessions, and queries.
from sqlalchemy import select
# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project API configuration helpers.
from config import ApiConfig
# - Project database connection and sessions.
from database import get_db
# - Project database table classes.
from models import Assignment, Schedule, Shift, User
# - Project authentication and session helpers.
from security import authenticated_user

# - Session injected through get_db.
# - FastAPI calls this dependency provider.
DbSession = Annotated[Session, Depends(get_db)]
# - Validated integer from URL path.
# - Read and validate URL identifier.
# - ge=1: Minimum allowed value, included.
# - le=2147483647: Maximum allowed value, included.
RecordId = Annotated[int, Path(ge=1, le=2147483647)]


# === Method: get_config ===
# Reads the API settings saved on the current application.
# Input request: HTTP request supplied by FastAPI.
# Returns: ApiConfig.
def get_config(request: Request) -> ApiConfig:
    # - Return the computed result.
    return request.app.state.config


# - Settings injected through get_config.
# - FastAPI calls this dependency provider.
Config = Annotated[ApiConfig, Depends(get_config)]
# - Optional CSRF token HTTP header.
CsrfHeader = Annotated[
    str | None,
    # - Read this HTTP request header.
    Header(
        # - alias='X-CSRF-Token': External JSON or header name.
        alias="X-CSRF-Token",
        # - description: Human-readable field description.
        description="Required for state-changing requests; read from the CSRF cookie.",
    ),
]


# === Method: get_current_user ===
# Checks the session and returns the signed-in user.
# Input request: HTTP request supplied by FastAPI.
# Input db: Session from FastAPI get_db.
# Input config: Settings from dependency or caller.
# Input csrf_token: Token from X-CSRF-Token request header.
# Returns: User.
def get_current_user(
    request: Request,
    db: DbSession,
    config: Config,
    csrf_token: CsrfHeader = None,
) -> User:
    # - Return the computed result.
    return authenticated_user(db, request, config, csrf_token)


# - User injected through session checks.
# - FastAPI calls this dependency provider.
CurrentUser = Annotated[User, Depends(get_current_user)]


# === Method: require_manager ===
# Allows the request only when the user has the manager role.
# Input user: User from authenticated FastAPI dependency.
# Returns: User.
def require_manager(user: CurrentUser) -> User:
    # - Check the current account role.
    if user.role != "manager":
        # - Reject forbidden user action.
        raise HTTPException(403, "Tato akce je dostupná jen vedení.")
    # - Return the prepared result.
    return user


# === Method: require_staff ===
# Allows the request only when the user has the staff role.
# Input user: User from authenticated FastAPI dependency.
# Returns: User.
def require_staff(user: CurrentUser) -> User:
    # - Check the current account role.
    if user.role != "staff":
        # - Reject forbidden user action.
        raise HTTPException(403, "Tato akce je dostupná jen zaměstnancům.")
    # - Return the prepared result.
    return user


# - User requiring manager permission.
# - FastAPI calls this dependency provider.
ManagerUser = Annotated[User, Depends(require_manager)]
# - User requiring staff permission.
# - FastAPI calls this dependency provider.
StaffUser = Annotated[User, Depends(require_staff)]


# === Method: owned_published_shift ===
# Checks that the user owns this shift in a published schedule.
# Input db: Session from FastAPI get_db.
# Input shift_id: Record ID supplied by caller.
# Input user: Account object passed by caller.
# Returns: Shift.
def owned_published_shift(db: Session, shift_id: int, user: User) -> Shift:
    shift = db.get(Shift, shift_id)
    # - Check whether value is missing.
    if shift is None:
        # - Report missing requested record.
        raise HTTPException(404, "Směna nebyla nalezena.")
    schedule = db.get(Schedule, shift.schedule_id)
    # - scalar(): Read one scalar query result.
    assigned = db.scalar(
        # - where(): Keep rows matching these conditions.
        select(Assignment.id).where(
            Assignment.shift_id == shift.id, Assignment.employee_id == user.id
        )
    )
    # - Check whether value is missing.
    if schedule is None or schedule.status != "published" or assigned is None:
        # - Reject forbidden user action.
        raise HTTPException(403, "Vyber vlastní směnu ve zveřejněném rozpisu.")
    # - Return the prepared result.
    return shift
