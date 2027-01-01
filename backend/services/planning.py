"""Shared planning rules: reuse these for generation, publication, edits and swaps."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session
# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import PlanningInput, PlanningResponse


# === Method: select_period ===
# Unfinished: selects the planning dates and returns their cutoff information.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: PlanningResponse.
def select_period(db: Session, data: PlanningInput, actor: User) -> PlanningResponse:
    """Upsert the chosen period/range and cutoff from current settings, then commit.

    Use month as the period key; from/to may span up to 366 days. Do not silently
    replace a period used by existing schedules/jobs with a different range.
    Clear other is_selected flags and select this row in the same transaction.
    Workspace must return the selected period even before generation starts.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.planning.select_period")


# === Method: validate_schedule ===
# Unfinished: checks whether the selected schedule follows planning rules.
# Input db: Open session passed by caller.
# Input schedule_id: Record ID supplied by caller.
# Returns: None.
def validate_schedule(db: Session, schedule_id: int) -> None:
    """Check dates, staffing/qualifications, availability and binding requests.

    Apply weekly employee overrides and selected global week/period limits;
    check rest, consecutive days/nights, no-double/no-day-after-night flags and
    cooperation (blocks are symmetric; required links mean at least one match).
    Return normally only for a valid schedule; raise a clear error otherwise.
    Confirm how pending/recorded requests affect generation before implementing.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.planning.validate_schedule")


# === Method: validate_swap ===
# Unfinished: checks both sides of a proposed exchange before any assignment changes.
# Input db: Open session passed by caller.
# Input swap_id: Record ID supplied by caller.
# Input candidate_id: Record ID supplied by caller.
# Returns: None.
def validate_swap(db: Session, swap_id: int, candidate_id: int) -> None:
    """Simulate both assignment changes and validate affected dates using shared rules."""
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.planning.validate_swap")
