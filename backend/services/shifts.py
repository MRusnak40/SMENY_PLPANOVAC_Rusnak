"""Manual assignment changes and valid swap candidate selection to implement."""

from sqlalchemy.orm import Session

from models import User
from schemas import ShiftUpdate, SwapCandidateResponse


def update_shift(db: Session, shift_id: int, data: ShiftUpdate, actor: User) -> None:
    """Lock the shift, validate proposed active staff and all planning rules.

    Replace assignments atomically only after validation; set assigned_by and
    commit. Do not bypass constraints when a manager edits a published schedule.
    """
    raise NotImplementedError("services.shifts.update_shift")


def find_swap_candidates(
    db: Session, shift_id: int, actor: User
) -> list[SwapCandidateResponse]:
    """Simulate both sides of each possible exchange using the common validator.

    Include only current published assignments of compatible active colleagues
    and return the public employee DTO plus the matched shift; do not mutate DB.
    """
    raise NotImplementedError("services.shifts.find_swap_candidates")
