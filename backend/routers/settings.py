# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, Response

# - Injected database and permission dependencies.
from dependencies import DbSession, ManagerUser
# - Project input and response schemas.
from schemas import SettingsPayload
# - Project business operation methods.
from services import settings as service

# - HTTP route group.
# - prefix='/settings': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/settings", tags=["Settings"])


# === Method: save_settings ===
# Saves validated staffing, limits, and other planning settings.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.put("", status_code=204)
def save_settings(data: SettingsPayload, user: ManagerUser, db: DbSession):
    # - Pass checked input to service.
    service.save_settings(db, data, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)
