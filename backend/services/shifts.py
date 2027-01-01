"""Validated manager edits and staff exchange candidate discovery."""
from fastapi import HTTPException
from sqlalchemy import delete, select
from models import Assignment, Employee, Schedule, Shift, User
from schemas import ShiftResponse, SwapCandidateResponse, ShiftUpdate
from sqlalchemy.orm import Session
from services import data as shared, planning


# === Method: update_shift ===
# Applies assignments only when the resulting complete schedule stays valid.
# Inputs db/shift_id/data/actor: Session, URL ID, patch, manager account.
def update_shift(db: Session, shift_id: int, data: ShiftUpdate, actor: User) -> None:
    # - Require an active manager account.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Selected database record.
    row = db.get(Shift, shift_id)
    # - Check whether data is missing.
    if row is None:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Směna nebyla nalezena.")
    # - Selected employee identifiers.
    ids = list(map(int, data.employee_ids))
    # - Rules matching the current date.
    active = set(db.scalars(select(Employee.user_id).join(User, User.id == Employee.user_id).where(User.is_active.is_(True), User.role == "staff", Employee.user_id.in_(ids))))
    if active != set(ids):
        # - Reject invalid operation or input.
        raise HTTPException(422, "Vyber aktivní existující zaměstnance.")
    # - Execute prepared SQL statement.
    db.execute(delete(Assignment).where(Assignment.shift_id == shift_id))
    for identifier in ids:
        # - Queue record for database saving.
        db.add(Assignment(shift_id=shift_id, employee_id=identifier, assigned_by=actor.id))
    # - Send changes; keep transaction open.
    db.flush()
    # - Apply all current schedule rules.
    planning.validate_schedule(db, row.schedule_id)
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()


# === Method: find_swap_candidates ===
# Returns only currently valid recipient/shift pairs without exposing private rules.
# Inputs db/shift_id/actor: Session, own shift ID, employee account.
def find_swap_candidates(db: Session, shift_id: int, actor: User) -> list[SwapCandidateResponse]:
    from dependencies import owned_published_shift
    # - Require an active staff account.
    shared.staff(actor)
    owned_published_shift(db, shift_id, actor)
    # - Comprehension: Build collection using loop.
    people = {int(row.id): row for row in shared.employees(db) if row.active}
    # - Prepared output for caller.
    result = []
    for target, assignment in db.execute(select(Shift, Assignment).join(
            Assignment, Assignment.shift_id == Shift.id).join(Schedule, Schedule.id == Shift.schedule_id)
            .where(Schedule.status == "published", Shift.id != shift_id, Assignment.employee_id != actor.id)
            .order_by(Shift.shift_date, Shift.type, Assignment.employee_id)):
        if assignment.employee_id not in people:
            continue
        try:
            # - Validate both simulated assignment changes.
            planning.check_exchange(db, actor.id, shift_id, assignment.employee_id, target.id)
        except HTTPException as error:
            # - Check the current workflow state.
            if error.status_code != 409:
                # - Reject invalid operation or input.
                raise
            continue
        # - Selected employee identifiers.
        ids = list(db.scalars(select(Assignment.employee_id).where(Assignment.shift_id == target.id).order_by(Assignment.employee_id)))
        # - Append one item to list.
        result.append(SwapCandidateResponse(employee=people[assignment.employee_id],
                      shift=ShiftResponse(id=str(target.id), date=target.shift_date, type=target.type, employee_ids=list(map(str, ids)))))
    # - Return the prepared result.
    return result
