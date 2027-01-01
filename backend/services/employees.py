"""Employee account operations to implement as the next business-layer exercise."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import EmployeeCreate, EmployeePatch, EmployeeResponse
from fastapi import HTTPException
from sqlalchemy import func, select
from models import Employee
from security import hash_password
from services import data as shared


# === Method: create_employee ===
# Unfinished: creates an employee from validated input and the manager account.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: EmployeeResponse.
def create_employee(db: Session, data: EmployeeCreate, actor: User) -> EmployeeResponse:
    """Create User and Employee, hash the password, link qualifications/cooperation.

    Flush User to obtain its ID, reuse it as Employee.user_id, validate all linked
    colleagues and weekly limits, then commit once and return the frontend DTO.
    New employees always have role staff. Mark affected running/paused jobs stale.
    """
    # - Stop: service implementation still missing.
    shared.manager(actor)
    if db.scalar(select(User.id).where(func.lower(User.email) == str(data.email).lower())):
        raise HTTPException(409, "Tento e-mail už používá jiný účet.")
    user = User(email=str(data.email).lower(), full_name=data.name, role="staff",
                is_active=data.active, password_hash=hash_password(data.password.get_secret_value()))
    db.add(user)
    # - Obtain shared account/employee identifier.
    db.flush()
    db.add(Employee(user_id=user.id, profession=data.profession, profession_type=data.profession_type,
                    min_shifts=data.min_shifts, max_shifts=data.max_shifts, max_hours=data.max_hours))
    db.flush()
    shared.replace_employee_relations(db, user.id, data)
    shared.stale(db)
    db.commit()
    return next(row for row in shared.employees(db, True) if row.id == str(user.id))


# === Method: update_employee ===
# Unfinished: updates the selected employee using only the supplied fields.
# Input db: Open session passed by caller.
# Input employee_id: Record ID supplied by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: EmployeeResponse.
def update_employee(
    db: Session, employee_id: int, data: EmployeePatch, actor: User
) -> EmployeeResponse:
    """Apply model_dump(exclude_unset=True); null limits restore global defaults.

    Empty/None password keeps the existing hash. Update linked rows atomically,
    reject self/conflicting cooperation and mark affected jobs stale. Password,
    role and email changes automatically invalidate sessions on their next use.
    """
    # - Stop: service implementation still missing.
    shared.manager(actor)
    user = db.scalar(select(User).where(User.id == employee_id).with_for_update())
    employee = db.get(Employee, employee_id)
    if user is None or employee is None or user.role != "staff":
        raise HTTPException(404, "Zaměstnanec nebyl nalezen.")
    current = next(row for row in shared.employees(db, True) if row.id == str(employee_id))
    changes = data.model_dump(exclude_unset=True)
    password = changes.pop("password", None)
    # - Revalidate stored and changed values.
    complete = shared.validated(EmployeeCreate, {
        **current.model_dump(exclude={"id"}), **changes,
        "password": password.get_secret_value() if password else "unchanged-placeholder",
    })
    if db.scalar(select(User.id).where(func.lower(User.email) == str(complete.email).lower(), User.id != employee_id)):
        raise HTTPException(409, "Tento e-mail už používá jiný účet.")
    user.email, user.full_name, user.is_active = str(complete.email).lower(), complete.name, complete.active
    if password:
        user.password_hash = hash_password(password.get_secret_value())
    for key in ("profession", "profession_type", "min_shifts", "max_shifts", "max_hours"):
        setattr(employee, key, getattr(complete, key))
    shared.replace_employee_relations(db, employee_id, complete)
    shared.stale(db)
    db.commit()
    return next(row for row in shared.employees(db, True) if row.id == str(employee_id))
