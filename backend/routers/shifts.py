from fastapi import APIRouter, HTTPException, Response

from dependencies import (
    CurrentUser,
    DbSession,
    ManagerUser,
    RecordId,
    owned_published_shift,
)
from models import Shift
from schemas import ShiftUpdate, SwapCandidateResponse
from services import shifts as service

router = APIRouter(prefix="/shifts", tags=["Shifts"])


@router.patch("/{shift_id}", status_code=204)
def update_shift(
    shift_id: RecordId, data: ShiftUpdate, user: ManagerUser, db: DbSession
):
    if db.get(Shift, shift_id) is None:
        raise HTTPException(404, "Směna nebyla nalezena.")
    service.update_shift(db, shift_id, data, user)
    return Response(status_code=204)


@router.get("/{shift_id}/swap-candidates", response_model=list[SwapCandidateResponse])
def find_swap_candidates(shift_id: RecordId, user: CurrentUser, db: DbSession):
    owned_published_shift(db, shift_id, user)
    return service.find_swap_candidates(db, shift_id, user)
