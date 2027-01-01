"""Manual assignment changes and valid swap candidate selection to implement."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import ShiftUpdate, SwapCandidateResponse


# === Method: update_shift ===
# Unfinished: changes the selected shift assignments after permission checks.
# Input db: Open session passed by caller.
# Input shift_id: Record ID supplied by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: None.
def update_shift(db: Session, shift_id: int, data: ShiftUpdate, actor: User) -> None:
    """Lock the shift, validate proposed active staff and all planning rules.

    Replace assignments atomically only after validation; set assigned_by and
    commit. Do not bypass constraints when a manager edits a published schedule.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.shifts.update_shift")


# === Method: find_swap_candidates ===
# Unfinished: finds possible exchanges for a shift owned by the employee.
# Input db: Open session passed by caller.
# Input shift_id: Record ID supplied by caller.
# Input actor: Authenticated account from calling router.
# Returns: list[SwapCandidateResponse].
def find_swap_candidates(
    db: Session, shift_id: int, actor: User
) -> list[SwapCandidateResponse]:
    """Simulate both sides of each possible exchange using the common validator.

    Include only current published assignments of compatible active colleagues
    and return the public employee DTO plus the matched shift; do not mutate DB.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.shifts.find_swap_candidates")
