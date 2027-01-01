"""Publishing uses the same planning rules as generation and exchanges."""
from datetime import UTC, datetime
from fastapi import HTTPException
from sqlalchemy import select, update
from models import Schedule, User
from models import PlanningPeriod, Shift
from schemas import PlanningInput
from sqlalchemy.orm import Session
from services import data as shared, planning


# === Method: publish_schedule ===
# Validates and publishes one schedule as the selected period's only publication.
# Inputs db/schedule_id/actor: Session, URL identifier, manager account.
def publish_schedule(db: Session, schedule_id: int, actor: User) -> None:
    # - Require an active manager account.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Selected database record.
    row = db.scalar(select(Schedule).where(Schedule.id == schedule_id).with_for_update().execution_options(populate_existing=True))
    # - Check whether data is missing.
    if row is None:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    # - Reject overlapping independently published periods.
    period = db.get(PlanningPeriod, row.period_month)
    bounds = PlanningInput(month=row.period_month.strftime("%Y-%m"), from_date=period.from_date, to_date=period.to_date)
    overlapping = db.scalar(select(Shift.id).join(Schedule, Schedule.id == Shift.schedule_id)
        .where(Schedule.status == "published", Schedule.period_month != row.period_month,
               Shift.shift_date >= bounds.from_date, Shift.shift_date <= bounds.to_date).limit(1))
    if overlapping is not None:
        raise HTTPException(409, "Období se překrývá s jiným zveřejněným rozpisem.")
    # - Apply all current schedule rules.
    planning.validate_schedule(db, schedule_id)
    # - Execute prepared SQL statement.
    db.execute(update(Schedule).where(Schedule.period_month == row.period_month, Schedule.id != row.id,
                                     Schedule.status == "published").values(status="draft", published_by=None, published_at=None))
    # - Release the previous unique publication.
    db.flush()
    row.status, row.published_by, row.published_at = "published", actor.id, datetime.now(UTC)
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()
