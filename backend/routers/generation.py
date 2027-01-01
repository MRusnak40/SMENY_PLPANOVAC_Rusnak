# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, Response

# - Injected database and permission dependencies.
from dependencies import DbSession, ManagerUser
# - Project input and response schemas.
from schemas import GenerationControl, GenerationStart, JobResponse
# - Project business operation methods.
from services import generation as service

# - HTTP route group.
# - prefix='/generation': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/generation", tags=["Generation"])


# === Method: start_generation ===
# Starts schedule generation using the selected period and mode.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
# - status_code=201: HTTP response status code.
@router.post("", response_model=JobResponse, status_code=201)
def start_generation(data: GenerationStart, user: ManagerUser, db: DbSession):
    # - Pass checked input to service.
    return service.start_generation(db, data, user)


# === Method: control_generation ===
# Passes a pause, resume, or stop action to generation control.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/control", status_code=204)
def control_generation(data: GenerationControl, user: ManagerUser, db: DbSession):
    # - Pass checked input to service.
    service.control_generation(db, data, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)
