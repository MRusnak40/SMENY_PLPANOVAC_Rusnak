"""Request persistence, ownership, cutoff checks, and review transitions."""

from datetime import UTC, datetime
from fastapi import HTTPException
from sqlalchemy import select
from models import Employee, EmployeeRequest, PlanningPeriod, User
from schemas import RequestCreate, RequestResponse, RequestPatch, RequestDecision
from sqlalchemy.orm import Session
from services import data as shared


# === Method: check_target ===
# Checks ownership and the selected period before a request is saved.
# Inputs db/data/actor: Session, complete request, authenticated caller.
def check_target(db, data, actor):
    # - Check whether data is missing.
    if not data.employee_id or db.get(Employee, int(data.employee_id)) is None:
        # - Reject invalid operation or input.
        raise HTTPException(422, "Vyber existujícího zaměstnance.")
    # - Check whether data is missing.
    if data.colleague_id and db.get(Employee, int(data.colleague_id)) is None:
        # - Reject invalid operation or input.
        raise HTTPException(422, "Vybraný kolega neexistuje.")
    # - Check the authenticated account role.
    if actor.role == "staff":
        # - Require an active staff account.
        shared.staff(actor)
        if int(data.employee_id) != actor.id:
            # - Reject invalid operation or input.
            raise HTTPException(403, "Můžeš měnit pouze vlastní požadavky.")
        # - Selected database planning period.
        period = db.scalar(select(PlanningPeriod).where(PlanningPeriod.is_selected.is_(True)))
        # - Check whether data is missing.
        if period is None:
            # - Reject invalid operation or input.
            raise HTTPException(409, "Vedení musí nejprve vybrat plánovací období.")
        # - Check date or interval conditions.
        if shared.today() >= period.cutoff_date:
            # - Reject invalid operation or input.
            raise HTTPException(403, "Uzávěrka požadavků již proběhla.")
        from schemas import PlanningInput
        # - Effective inclusive rule interval.
        bounds = PlanningInput(month=period.month.strftime("%Y-%m"), from_date=period.from_date, to_date=period.to_date)
        # - Check date or interval conditions.
        if data.from_date < bounds.from_date or data.to_date > bounds.to_date:
            # - Reject invalid operation or input.
            raise HTTPException(422, "Požadavek musí patřit do vybraného období.")
    else:
        # - Require an active manager account.
        shared.manager(actor)


# === Method: apply ===
# Copies validated request values into a database record.
# Inputs row/data: Stored record and complete schema.
def apply(row, data):
    for key in ("from_date", "to_date", "shift_type", "status", "recurring", "recurring_days"):
        setattr(row, key, getattr(data, key))
    row.kind = shared.REQUEST_KINDS[data.request_type]
    row.employee_id = int(data.employee_id)
    row.colleague_id = int(data.colleague_id) if data.colleague_id else None


# === Method: create_request ===
# Creates one request after checking ownership and the staff cutoff.
# Inputs db/data/actor: Router session, validated body, authenticated caller.
def create_request(db: Session, data: RequestCreate, actor: User) -> RequestResponse:
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Check the authenticated account role.
    if actor.role == "staff":
        # - Reject an explicitly different owner.
        if data.employee_id is not None and data.employee_id != str(actor.id):
            raise HTTPException(403, "Můžeš vytvářet pouze vlastní požadavky.")
        data = data.model_copy(update={"employee_id": str(actor.id), "status": "draft"})
    # - Check ownership and staff cutoff.
    check_target(db, data, actor)
    # - Selected database record.
    row = EmployeeRequest()
    apply(row, data)
    # - Check the current workflow state.
    if actor.role == "manager" and data.status in {"approved", "rejected"}:
        row.reviewed_by, row.reviewed_at = actor.id, datetime.now(UTC)
    # - Queue record for database saving.
    db.add(row)
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()
    # - Return the prepared result.
    return shared.request_dto(row)


# === Method: update_request ===
# Merges supplied fields and revalidates the full request before saving.
# Inputs db/request_id/data/actor: Session, URL ID, patch, authenticated caller.
def update_request(db: Session, request_id: int, data: RequestPatch, actor: User) -> RequestResponse:
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Selected database record.
    row = db.scalar(select(EmployeeRequest).where(EmployeeRequest.id == request_id).with_for_update().execution_options(populate_existing=True))
    # - Check whether data is missing.
    if row is None:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - Check the authenticated account role.
    if actor.role == "staff" and row.employee_id != actor.id:
        # - Reject invalid operation or input.
        raise HTTPException(403, "Tento požadavek nemůžeš upravit.")
    # - Check the authenticated account role.
    if actor.role == "staff":
        # - Prevent moving closed requests forward.
        check_target(db, shared.request_dto(row), actor)
    # - Only explicitly supplied update fields.
    changes = data.model_dump(exclude_unset=True)
    if changes.get("employee_id", str(row.employee_id)) != str(row.employee_id):
        # - Reject invalid operation or input.
        raise HTTPException(403, "Vlastníka požadavku nelze změnit.")
    # - Check the authenticated account role.
    if actor.role == "staff":
        changes["status"] = "draft"
    # - Revalidated complete request data.
    merged = shared.validated(RequestCreate, {**shared.request_dto(row).model_dump(exclude={"id", "reviewed_by", "reviewed_at"}), **changes})
    # - Check ownership and staff cutoff.
    check_target(db, merged, actor)
    apply(row, merged)
    row.reviewed_by = actor.id if actor.role == "manager" and merged.status in {"approved", "rejected"} else None
    row.reviewed_at = datetime.now(UTC) if row.reviewed_by else None
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()
    # - Return the prepared result.
    return shared.request_dto(row)


# === Method: decide_request ===
# Saves a manager decision and keeps its review metadata.
# Inputs db/request_id/data/actor: Session, URL ID, decision, manager.
def decide_request(db: Session, request_id: int, data: RequestDecision, actor: User) -> None:
    # - Require an active manager account.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Selected database record.
    row = db.get(EmployeeRequest, request_id)
    # - Check whether data is missing.
    if row is None:
        # - Reject invalid operation or input.
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    row.status, row.reviewed_by, row.reviewed_at = data.status, actor.id, datetime.now(UTC)
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()


# === Method: submit_requests ===
# Submits all valid own drafts as one transaction before the cutoff.
# Inputs db/actor: Router session and authenticated employee.
def submit_requests(db: Session, actor: User) -> None:
    # - Require an active staff account.
    shared.staff(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Rows returned by database.
    rows = list(db.scalars(select(EmployeeRequest).where(EmployeeRequest.employee_id == actor.id, EmployeeRequest.status == "draft")))
    for row in rows:
        # - Check ownership and staff cutoff.
        check_target(db, shared.request_dto(row), actor)
    for row in rows:
        row.status, row.submitted_at = "pending", datetime.now(UTC)
    # - Mark active calculation inputs stale.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()
