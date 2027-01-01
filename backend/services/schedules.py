"""Schedule publication logic to implement."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User


# === Method: publish_schedule ===
# Unfinished: publishes the selected schedule after the required validation.
# Input db: Open session passed by caller.
# Input schedule_id: Record ID supplied by caller.
# Input actor: Authenticated account from calling router.
# Returns: None.
def publish_schedule(db: Session, schedule_id: int, actor: User) -> None:
    """Lock the period, validate against CURRENT planning rules and publish once.

    Demote the old published alternative and clear its publication metadata;
    set the chosen row's status/published_by/published_at in the same commit.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.schedules.publish_schedule")
