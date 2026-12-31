from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select

from dependencies import CurrentUser, DbSession, RecordId, owned_published_shift
from models import Swap, SwapCandidate
from schemas import SwapCreate, SwapRespond
from services import swaps as service

router = APIRouter(prefix="/swaps", tags=["Swaps"])


@router.post("", status_code=204)
def create_swap(data: SwapCreate, user: CurrentUser, db: DbSession):
    owned_published_shift(db, int(data.offered_shift_id), user)
    if any(candidate.employee_id == str(user.id) for candidate in data.candidates):
        raise HTTPException(422, "Vyber jiného zaměstnance.")
    service.create_swap(db, data, user)
    return Response(status_code=204)


@router.post("/{swap_id}/respond", status_code=204)
def respond_swap(
    swap_id: RecordId, data: SwapRespond, user: CurrentUser, db: DbSession
):
    record = db.get(Swap, swap_id)
    if record is None:
        raise HTTPException(404, "Žádost o výměnu nebyla nalezena.")
    if data.action == "cancel":
        allowed = record.sender_id == user.id
    else:
        allowed = (
            db.scalar(
                select(SwapCandidate.id).where(
                    SwapCandidate.swap_id == swap_id,
                    SwapCandidate.recipient_id == user.id,
                )
            )
            is not None
        )
    if not allowed:
        raise HTTPException(403, "Tuto žádost o výměnu nemůžeš vyřídit.")
    service.respond_swap(db, swap_id, data, user)
    return Response(status_code=204)
