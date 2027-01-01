# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException, Response
# - Database models, sessions, and queries.
from sqlalchemy import select

# - Injected database and permission dependencies.
from dependencies import StaffUser, DbSession, RecordId, owned_published_shift
# - Project database table classes.
from models import Swap, SwapCandidate
# - Project input and response schemas.
from schemas import SwapCreate, SwapRespond
# - Project business operation methods.
from services import swaps as service

# - HTTP route group.
# - prefix='/swaps': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/swaps", tags=["Swaps"])


# === Method: create_swap ===
# Creates a shift exchange offer with recipient and target pairs.
# Input data: Validated input from caller or FastAPI.
# Input user: Staff from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("", status_code=204)
def create_swap(data: SwapCreate, user: StaffUser, db: DbSession):
    # - int(): Convert to whole number.
    owned_published_shift(db, int(data.offered_shift_id), user)
    # - Check requested employee ownership.
    # - str(): Convert value to text.
    if any(candidate.employee_id == str(user.id) for candidate in data.candidates):
        # - Reject invalid input values.
        raise HTTPException(422, "Vyber jiného zaměstnance.")
    # - Pass checked input to service.
    service.create_swap(db, data, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)


# === Method: respond_swap ===
# Processes one recipient response or sender cancellation.
# Input swap_id: Record ID from URL path.
# Input data: Validated input from caller or FastAPI.
# Input user: Staff from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/{swap_id}/respond", status_code=204)
def respond_swap(swap_id: RecordId, data: SwapRespond, user: StaffUser, db: DbSession):
    # - Selected database record.
    record = db.get(Swap, swap_id)
    # - Check whether value is missing.
    if record is None:
        # - Report missing requested record.
        raise HTTPException(404, "Žádost o výměnu nebyla nalezena.")
    # - Check sender cancellation permission.
    if data.action == "cancel":
        allowed = record.sender_id == user.id
    else:
        allowed = (
            # - scalar(): Read one scalar query result.
            db.scalar(
                # - where(): Keep rows matching these conditions.
                select(SwapCandidate.id).where(
                    SwapCandidate.swap_id == swap_id,
                    SwapCandidate.recipient_id == user.id,
                )
            )
            is not None
        )
    # - Reject caller lacking exchange permission.
    if not allowed:
        # - Reject forbidden user action.
        raise HTTPException(403, "Tuto žádost o výměnu nemůžeš vyřídit.")
    # - Pass checked input to service.
    service.respond_swap(db, swap_id, data, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)
