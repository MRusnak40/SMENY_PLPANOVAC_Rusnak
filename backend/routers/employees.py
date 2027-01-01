# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException

# - Injected database and permission dependencies.
from dependencies import DbSession, ManagerUser, RecordId
# - Project database table classes.
from models import Employee
# - Project input and response schemas.
from schemas import EmployeeCreate, EmployeePatch, EmployeeResponse
# - Project business operation methods.
from services import employees as service

# - HTTP route group.
# - prefix='/employees': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/employees", tags=["Employees"])


# === Method: create_employee ===
# Creates an employee from validated input and the manager account.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
# - status_code=201: HTTP response status code.
@router.post("", response_model=EmployeeResponse, status_code=201)
def create_employee(data: EmployeeCreate, user: ManagerUser, db: DbSession):
    # - Pass checked input to service.
    return service.create_employee(db, data, user)


# === Method: update_employee ===
# Updates the selected employee using only the supplied fields.
# Input employee_id: Record ID from URL path.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.patch("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: RecordId, data: EmployeePatch, user: ManagerUser, db: DbSession
):
    # - Check whether value is missing.
    if db.get(Employee, employee_id) is None:
        # - Report missing requested record.
        raise HTTPException(404, "Zaměstnanec nebyl nalezen.")
    # - Pass checked input to service.
    return service.update_employee(db, employee_id, data, user)
