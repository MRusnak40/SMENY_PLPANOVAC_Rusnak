"""Employee account operations to implement as the next business-layer exercise."""

from sqlalchemy.orm import Session

from models import User
from schemas import EmployeeCreate, EmployeePatch, EmployeeResponse


def create_employee(db: Session, data: EmployeeCreate, actor: User) -> EmployeeResponse:
    """Create User and Employee, hash the password, link qualifications/cooperation.

    Flush User to obtain its ID, reuse it as Employee.user_id, validate all linked
    colleagues and weekly limits, then commit once and return the frontend DTO.
    New employees always have role staff. Mark affected running/paused jobs stale.
    """
    raise NotImplementedError("services.employees.create_employee")


def update_employee(
    db: Session, employee_id: int, data: EmployeePatch, actor: User
) -> EmployeeResponse:
    """Apply model_dump(exclude_unset=True); null limits restore global defaults.

    Empty/None password keeps the existing hash. Update linked rows atomically,
    reject self/conflicting cooperation and mark affected jobs stale. Password,
    role and email changes automatically invalidate sessions on their next use.
    """
    raise NotImplementedError("services.employees.update_employee")
