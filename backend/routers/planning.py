# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter

# - Injected database and permission dependencies.
from dependencies import DbSession, ManagerUser
# - Project input and response schemas.
from schemas import PlanningInput, PlanningResponse
# - Project business operation methods.
from services import planning as service

# - HTTP route group.
# - prefix='/planning': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/planning", tags=["Planning"])


# === Method: select_period ===
# Selects the planning dates and returns their cutoff information.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.put("", response_model=PlanningResponse)
def select_period(data: PlanningInput, user: ManagerUser, db: DbSession):
    # - Pass checked input to service.
    return service.select_period(db, data, user)
