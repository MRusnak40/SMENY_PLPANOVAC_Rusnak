"""Selected planning periods and shared database-backed schedule validation."""

from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import select, update
from models import Assignment, GenerationJob, PlanningPeriod, Schedule, Shift, Swap, SwapCandidate
from schemas import PlanningInput, PlanningResponse
from sqlalchemy.orm import Session
from models import User
from services import data as shared
from services.rules import Rules


# === Method: select_period ===
# Saves one selected period without changing dates already used by calculations.
# Inputs db/data/actor: Router session, validated dates, manager account.
def select_period(db: Session, data: PlanningInput, actor: User) -> PlanningResponse:
    # - Require an active manager account.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Saved application configuration.
    config = shared.settings(db)
    # - Check whether data is missing.
    if config is None:
        # - Reject invalid operation or input.
        raise HTTPException(409, "Nejprve ulož nastavení plánování.")
    month = data.from_date.replace(day=1)
    # - Selected database record.
    row = db.get(PlanningPeriod, month)
    if row:
        # - Current saved employee response.
        current = PlanningInput(month=data.month, from_date=row.from_date, to_date=row.to_date)
        changed = (current.from_date, current.to_date) != (data.from_date, data.to_date)
        used = db.scalar(select(Schedule.id).where(Schedule.period_month == month).limit(1)) or db.scalar(select(GenerationJob.id).where(GenerationJob.period_month == month).limit(1))
        if changed and used:
            # - Reject invalid operation or input.
            raise HTTPException(409, "Období používaného rozpisu nebo výpočtu nelze změnit.")
        if changed:
            row.cutoff_date = data.from_date - timedelta(days=config.cutoff_days)
    else:
        # - Selected database record.
        row = PlanningPeriod(month=month, cutoff_date=data.from_date - timedelta(days=config.cutoff_days))
        # - Queue record for database saving.
        db.add(row)
    # - Clear selection before unique-index update.
    db.execute(update(PlanningPeriod).values(is_selected=False))
    # - Send changes; keep transaction open.
    db.flush()
    row.from_date, row.to_date, row.is_selected = data.from_date, data.to_date, True
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()
    # - Return the prepared result.
    return PlanningResponse(month=data.month, from_date=row.from_date, to_date=row.to_date,
                            cutoff=row.cutoff_date, closed=shared.today() >= row.cutoff_date)


# === Method: snapshot ===
# Freezes actual configuration and requests for one inclusive planning interval.
# Inputs db/period: Session and stored PlanningPeriod.
def snapshot(db, period):
    from models import EmployeeRequest
    # - Saved application configuration.
    config = shared.settings(db)
    # - Check whether data is missing.
    if config is None:
        # - Reject invalid operation or input.
        raise HTTPException(409, "Nejprve ulož nastavení plánování.")
    # - Effective inclusive rule interval.
    bounds = PlanningInput(month=period.month.strftime("%Y-%m"), from_date=period.from_date, to_date=period.to_date)
    # - Comprehension: Build collection using loop.
    dates = [bounds.from_date + timedelta(days=index) for index in range((bounds.to_date - bounds.from_date).days + 1)]
    # - Return the prepared result.
    # - Include published neighboring shift history.
    context = {}
    neighboring = db.execute(select(Shift.id, Shift.shift_date, Shift.type, Assignment.employee_id)
        .join(Assignment, Assignment.shift_id == Shift.id).join(Schedule, Schedule.id == Shift.schedule_id)
        .where(Schedule.status == "published", Schedule.period_month != period.month,
               Shift.shift_date >= bounds.from_date - timedelta(days=366),
               Shift.shift_date <= bounds.to_date + timedelta(days=366),
               (Shift.shift_date < bounds.from_date) | (Shift.shift_date > bounds.to_date)))
    for identifier, day, kind, employee in neighboring:
        key = (identifier, day, kind)
        context.setdefault(key, dict(shiftId=str(identifier), date=day.isoformat(), type=kind, employeeIds=[]))
        context[key]["employeeIds"].append(str(employee))
    return dict(period={"from": bounds.from_date.isoformat(), "to": bounds.to_date.isoformat()},
                context=list(context.values()),
                # - Comprehension: Build collection using loop.
                dates=[day.isoformat() for day in dates],
                settings=config.model_dump(mode="json", by_alias=True),
                # - Comprehension: Build collection using loop.
                employees=[e.model_dump(mode="json", by_alias=True) for e in shared.employees(db, True)],
                # - Comprehension: Build collection using loop.
                requests=[shared.request_dto(r).model_dump(mode="json", by_alias=True) for r in db.scalars(
                    select(EmployeeRequest).where(EmployeeRequest.from_date <= bounds.to_date, EmployeeRequest.to_date >= bounds.from_date))])


# === Method: assignments ===
# Reads assignment IDs and keeps every stored empty shift.
# Inputs db/schedule_id: Session and selected schedule identifier.
def assignments(db, schedule_id):
    # - Rows returned by database.
    rows = db.execute(select(Shift.shift_date, Shift.type, Assignment.employee_id).outerjoin(
        Assignment, Assignment.shift_id == Shift.id).where(Shift.schedule_id == schedule_id)).all()
    # - Candidate employee assignments.
    candidate = {}
    for day, kind, identifier in rows:
        # - Create an empty missing collection.
        candidate.setdefault((day, kind), [])
        # - Check whether data is missing.
        if identifier is not None:
            # - Append one item to list.
            candidate[day, kind].append(identifier)
    # - Return the prepared result.
    return candidate


# === Method: validate_schedule ===
# Checks the whole schedule against the current saved planning rules.
# Inputs db/schedule_id: Session and selected schedule identifier.
def validate_schedule(db: Session, schedule_id: int) -> None:
    # - Selected database record.
    row = db.get(Schedule, schedule_id)
    # - Check whether data is missing.
    if row is None:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    engine = Rules(snapshot(db, db.get(PlanningPeriod, row.period_month)))
    if not engine.valid(assignments(db, row.id)):
        # - Reject invalid operation or input.
        raise HTTPException(409, "Rozpis porušuje obsazení, dostupnost nebo aktivní pravidla.")


# === Method: check_exchange ===
# Simulates both assignment changes before accepting an exchange.
# Inputs db/sender/offered/recipient/target: Session and employee/shift identifiers.
def check_exchange(db, sender, offered, recipient, target):
    first, second = db.get(Shift, offered), db.get(Shift, target)
    # - Check whether data is missing.
    if first is None or second is None or offered == target or sender == recipient:
        # - Reject invalid operation or input.
        raise HTTPException(409, "Neplatná dvojice pro výměnu.")
    # - Comprehension: Build collection using loop.
    schedules = [db.get(Schedule, identifier) for identifier in sorted({first.schedule_id, second.schedule_id})]
    # - Check the current workflow state.
    if any(row.status != "published" for row in schedules):
        # - Reject invalid operation or input.
        raise HTTPException(409, "Vyměnit lze jen směny zveřejněného rozpisu.")
    # - Both assignments involved in exchange.
    pair = []
    for shift_id, employee_id in ((offered, sender), (target, recipient)):
        # - Selected database record.
        row = db.scalar(select(Assignment).where(Assignment.shift_id == shift_id, Assignment.employee_id == employee_id))
        # - Check whether data is missing.
        if row is None:
            # - Reject invalid operation or input.
            raise HTTPException(409, "Přiřazení směn se mezitím změnilo.")
        # - Append one item to list.
        pair.append(row)
    for schedule in schedules:
        # - Candidate employee assignments.
        candidate = assignments(db, schedule.id)
        for shift, previous, following in ((first, sender, recipient), (second, recipient, sender)):
            if shift.schedule_id == schedule.id:
                # - Selected employee identifiers.
                ids = candidate[shift.shift_date, shift.type]
                if following in ids:
                    # - Reject invalid operation or input.
                    raise HTTPException(409, "Zaměstnanec už na cílové směně pracuje.")
                ids.remove(previous)
                # - Append one item to list.
                ids.append(following)
        # - Check date or interval conditions.
        # - Simulate cross-period context changes too.
        frozen = snapshot(db, db.get(PlanningPeriod, schedule.period_month))
        for context in frozen["context"]:
            for shift, previous, following in ((first, sender, recipient), (second, recipient, sender)):
                if context["shiftId"] == str(shift.id):
                    context["employeeIds"].remove(str(previous))
                    context["employeeIds"].append(str(following))
        if not Rules(frozen).valid(candidate):
            # - Reject invalid operation or input.
            raise HTTPException(409, "Výměna porušuje aktuální plánovací pravidla.")
    # - Return the prepared result.
    return pair


# === Method: validate_swap ===
# Loads a stored offer and validates its selected recipient/shift pair.
# Inputs db/swap_id/candidate_id: Session, exchange ID, candidate ID.
def validate_swap(db: Session, swap_id: int, candidate_id: int) -> None:
    offer, candidate = db.get(Swap, swap_id), db.get(SwapCandidate, candidate_id)
    # - Check whether data is missing.
    if offer is None or candidate is None or candidate.swap_id != swap_id:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Výměna nebyla nalezena.")
    # - Validate both simulated assignment changes.
    check_exchange(db, offer.sender_id, offer.offered_shift_id, candidate.recipient_id, candidate.target_shift_id)
