"""Real workspace data, filtered before it reaches the HTTP router."""

from datetime import timedelta
from sqlalchemy import select
from models import EmployeeRequest, GenerationJob, PlanningPeriod, Schedule, Swap, SwapCandidate
from schemas import PlanningInput, PlanningResponse, WorkspaceResponse
from sqlalchemy.orm import Session
from models import User
from services import data as shared


# === Method: get_workspace ===
# Loads real workspace records and applies the authenticated user's visibility.
# Inputs db/actor: Router session and authenticated account.
def get_workspace(db: Session, actor: User) -> WorkspaceResponse:
    # - Management receives private configuration.
    private = actor.role == "manager"
    # - Saved application configuration.
    config = shared.settings(db)
    # - Selected database planning period.
    period = db.scalar(select(PlanningPeriod).where(PlanningPeriod.is_selected.is_(True)))
    if period:
        plan = PlanningResponse(month=period.month.strftime("%Y-%m"), cutoff=period.cutoff_date,
                                closed=shared.today() >= period.cutoff_date,
                                from_date=period.from_date, to_date=period.to_date)
    else:
        # - Unsaved preview uses server calendar.
        month = (shared.today().replace(day=28) + timedelta(days=4)).replace(day=1)
        preview = PlanningInput(month=month.strftime("%Y-%m"))
        plan = PlanningResponse(month=preview.month, from_date=preview.from_date, to_date=preview.to_date,
                                cutoff=month - timedelta(days=config.cutoff_days if config else 0), closed=True)
    schedules = select(Schedule).order_by(Schedule.period_month.desc(), Schedule.id)
    requests = select(EmployeeRequest).order_by(EmployeeRequest.from_date, EmployeeRequest.id)
    swaps = select(Swap).order_by(Swap.id.desc())
    if not private:
        # - Hide drafts and other requests.
        schedules = schedules.where(Schedule.status == "published")
        requests = requests.where(EmployeeRequest.employee_id == actor.id)
        swaps = swaps.where((Swap.sender_id == actor.id) | Swap.id.in_(
            select(SwapCandidate.swap_id).where(SwapCandidate.recipient_id == actor.id)))
    else:
        swaps = swaps.where(Swap.status == "accepted")
    # - Persisted generation job.
    job = db.scalar(select(GenerationJob).order_by(GenerationJob.id.desc()).limit(1)) if private else None
    # - Return the prepared result.
    return WorkspaceResponse(
        employees=shared.employees(db, private),
        # - Comprehension: Build collection using loop.
        schedules=[shared.schedule_dto(db, row) for row in db.scalars(schedules)],
        # - Comprehension: Build collection using loop.
        requests=[shared.request_dto(row) for row in db.scalars(requests)],
        # - Comprehension: Build collection using loop.
        swaps=[shared.swap_dto(db, row, private) for row in db.scalars(swaps)],
        settings=config if private else None, job=shared.job_dto(db, job) if job else None, planning=plan,
    )
