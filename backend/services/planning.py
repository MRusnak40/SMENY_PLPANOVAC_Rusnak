"""Shared planning rules: reuse these for generation, publication, edits and swaps."""

from sqlalchemy.orm import Session


def validate_schedule(db: Session, schedule_id: int) -> None:
    """Check dates, staffing/qualifications, availability and binding requests.

    Apply weekly employee overrides and selected global week/period limits;
    check rest, consecutive days/nights, no-double/no-day-after-night flags and
    cooperation (blocks are symmetric; required links mean at least one match).
    Return normally only for a valid schedule; raise a clear error otherwise.
    Confirm how pending/recorded requests affect generation before implementing.
    """
    raise NotImplementedError("services.planning.validate_schedule")


def validate_swap(db: Session, swap_id: int, candidate_id: int) -> None:
    """Simulate both assignment changes and validate affected dates using shared rules."""
    raise NotImplementedError("services.planning.validate_swap")
