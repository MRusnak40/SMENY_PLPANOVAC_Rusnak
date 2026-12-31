from fastapi import APIRouter, HTTPException

from dependencies import DbSession, ManagerUser, RecordId
from models import Employee
from schemas import EmployeeCreate, EmployeePatch, EmployeeResponse
from services import employees as service

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.post("", response_model=EmployeeResponse, status_code=201)
def create_employee(data: EmployeeCreate, user: ManagerUser, db: DbSession):
    return service.create_employee(db, data, user)


@router.patch("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: RecordId, data: EmployeePatch, user: ManagerUser, db: DbSession
):
    if db.get(Employee, employee_id) is None:
        raise HTTPException(404, "Zaměstnanec nebyl nalezen.")
    return service.update_employee(db, employee_id, data, user)
