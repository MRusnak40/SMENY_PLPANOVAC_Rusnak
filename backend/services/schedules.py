"""Schedule publication logic to implement."""

from sqlalchemy.orm import Session

from models import User


def publish_schedule(db: Session, schedule_id: int, actor: User) -> None:
    """Lock the period, validate against CURRENT planning rules and publish once.

    Demote the old published alternative and clear its publication metadata;
    set the chosen row's status/published_by/published_at in the same commit.
    """
    raise NotImplementedError("services.schedules.publish_schedule")
