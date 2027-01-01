"""Atomic multi-recipient shift exchanges with current-rule revalidation."""

from datetime import UTC, datetime
from fastapi import HTTPException
from sqlalchemy import select
from models import Swap, SwapCandidate, User
from sqlalchemy.orm import Session
from schemas import SwapCreate, SwapRespond
from services import data as shared, planning


# === Method: create_swap ===
# Validates every selected pair and saves the complete offer together.
# Inputs db/data/actor: Router session, validated offer, authenticated employee.
def create_swap(db: Session, data: SwapCreate, actor: User) -> None:
    from dependencies import owned_published_shift
    # - Require an active staff account.
    shared.staff(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    offered = int(data.offered_shift_id)
    owned_published_shift(db, offered, actor)
    for candidate in data.candidates:
        # - Validate both simulated assignment changes.
        planning.check_exchange(db, actor.id, offered, int(candidate.employee_id), int(candidate.shift_id))
    # - Selected database record.
    row = Swap(sender_id=actor.id, offered_shift_id=offered, status="pending")
    # - Queue record for database saving.
    db.add(row)
    # - Send changes; keep transaction open.
    db.flush()
    for position, candidate in enumerate(data.candidates):
        # - Queue record for database saving.
        db.add(SwapCandidate(swap_id=row.id, position=position, recipient_id=int(candidate.employee_id),
                             target_shift_id=int(candidate.shift_id), status="pending"))
    # - Commit all related changes together.
    db.commit()


# === Method: respond_swap ===
# Accepts at most once and saves both changed assignments in one transaction.
# Inputs db/swap_id/data/actor: Session, URL ID, action, authenticated employee.
def respond_swap(db: Session, swap_id: int, data: SwapRespond, actor: User) -> None:
    # - Require an active staff account.
    shared.staff(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Stored exchange offer.
    offer = db.scalar(select(Swap).where(Swap.id == swap_id).with_for_update().execution_options(populate_existing=True))
    # - Check whether data is missing.
    if offer is None:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Žádost o výměnu nebyla nalezena.")
    # - Check the current workflow state.
    if offer.status != "pending":
        # - Reject invalid operation or input.
        raise HTTPException(409, "Žádost již byla vyřízena.")
    candidates = list(db.scalars(select(SwapCandidate).where(SwapCandidate.swap_id == swap_id)
                                 .order_by(SwapCandidate.position).with_for_update().execution_options(populate_existing=True)))
    # - Current UTC timestamp.
    now = datetime.now(UTC)
    if data.action == "cancel":
        if offer.sender_id != actor.id:
            # - Reject invalid operation or input.
            raise HTTPException(403, "Zrušit žádost může jen její odesílatel.")
        offer.status, offer.resolved_at = "cancelled", now
        for candidate in candidates:
            # - Check the current workflow state.
            if candidate.status == "pending":
                candidate.status, candidate.responded_at = "cancelled", now
    else:
        # - Candidate employee assignments.
        candidate = next((c for c in candidates if c.recipient_id == actor.id), None)
        # - Check whether data is missing.
        if candidate is None:
            # - Reject invalid operation or input.
            raise HTTPException(403, "Nejsi adresátem žádosti.")
        # - Check the current workflow state.
        if candidate.status != "pending":
            # - Reject invalid operation or input.
            raise HTTPException(409, "Na žádost už jsi odpověděl.")
        if data.action == "accept":
            # - Revalidate after acquiring transaction locks.
            first, second = planning.check_exchange(db, offer.sender_id, offer.offered_shift_id,
                                                     candidate.recipient_id, candidate.target_shift_id)
            first.employee_id, second.employee_id = candidate.recipient_id, offer.sender_id
            first.assigned_by = second.assigned_by = actor.id
            candidate.status, candidate.responded_at = "accepted", now
            offer.status, offer.resolved_at = "accepted", now
            for other in candidates:
                # - Check the current workflow state.
                if other.id != candidate.id and other.status == "pending":
                    other.status, other.responded_at = "cancelled", now
            # - Mark active calculation inputs stale.
            shared.stale(db)
        else:
            candidate.status, candidate.responded_at = "rejected", now
            # - Check the current workflow state.
            if all(c.status != "pending" for c in candidates):
                offer.status, offer.resolved_at = "rejected", now
    # - Commit all related changes together.
    db.commit()
