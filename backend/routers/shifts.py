# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException, Response

# - Injected database and permission dependencies.
from dependencies import (
    StaffUser,
    DbSession,
    ManagerUser,
    RecordId,
    owned_published_shift,
)
# - Project database table classes.
from models import Shift
# - Project input and response schemas.
from schemas import ShiftUpdate, SwapCandidateResponse
# - Project business operation methods.
from services import shifts as service

# - HTTP route group.
# - prefix='/shifts': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/shifts", tags=["Shifts"])


# === Method: update_shift ===
# Changes the selected shift assignments after permission checks.
# Input shift_id: Record ID from URL path.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.patch("/{shift_id}", status_code=204)
def update_shift(
    shift_id: RecordId, data: ShiftUpdate, user: ManagerUser, db: DbSession
):
    # - Check whether value is missing.
    if db.get(Shift, shift_id) is None:
        # - Report missing requested record.
        raise HTTPException(404, "Směna nebyla nalezena.")
    # - Pass checked input to service.
    service.update_shift(db, shift_id, data, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)


# === Method: find_swap_candidates ===
# Finds possible exchanges for a shift owned by the employee.
# Input shift_id: Record ID from URL path.
# Input user: Staff from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.get("/{shift_id}/swap-candidates", response_model=list[SwapCandidateResponse])
def find_swap_candidates(shift_id: RecordId, user: StaffUser, db: DbSession):
    owned_published_shift(db, shift_id, user)
    # - Pass checked input to service.
    return service.find_swap_candidates(db, shift_id, user)
