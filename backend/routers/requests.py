# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException, Response

# - Injected database and permission dependencies.
from dependencies import CurrentUser, DbSession, ManagerUser, RecordId, StaffUser
# - Project database table classes.
from models import EmployeeRequest
# - Project input and response schemas.
from schemas import RequestCreate, RequestDecision, RequestPatch, RequestResponse
# - Project business operation methods.
from services import requests as service

# - HTTP route group.
# - prefix='/requests': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/requests", tags=["Requests"])


# === Method: submit_requests ===
# Submits the signed-in employee draft requests before the cutoff.
# Input user: Staff from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/submit", status_code=204)
def submit_requests(user: StaffUser, db: DbSession):
    # - Pass checked input to service.
    service.submit_requests(db, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)


# === Method: create_request ===
# Creates a request after checking the target employee and caller.
# Input data: Validated input from caller or FastAPI.
# Input user: User from authenticated FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
# - status_code=201: HTTP response status code.
@router.post("", response_model=RequestResponse, status_code=201)
def create_request(data: RequestCreate, user: CurrentUser, db: DbSession):
    # - Check the current account role.
    if user.role == "staff":
        # - Check requested employee ownership.
        # - str(): Convert value to text.
        if data.employee_id is not None and data.employee_id != str(user.id):
            # - Reject forbidden user action.
            raise HTTPException(403, "Můžeš vytvářet pouze vlastní požadavky.")
        # - Check selected colleague and ownership.
        # - str(): Convert value to text.
        if data.colleague_id == str(user.id):
            # - Reject invalid input values.
            raise HTTPException(422, "Vyber jiného zaměstnance.")
        # - Input or response data.
        # - str(): Convert value to text.
        data = data.model_copy(update={"employee_id": str(user.id), "status": "draft"})
    # - Check requested employee ownership.
    elif data.employee_id is None:
        # - Reject invalid input values.
        raise HTTPException(422, "Vyber zaměstnance pro tento požadavek.")
    # - Pass checked input to service.
    return service.create_request(db, data, user)


# === Method: update_request ===
# Checks request ownership and passes the supplied changes to the service.
# Input request_id: Record ID from URL path.
# Input data: Validated input from caller or FastAPI.
# Input user: User from authenticated FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.patch("/{request_id}", response_model=RequestResponse)
def update_request(
    request_id: RecordId, data: RequestPatch, user: CurrentUser, db: DbSession
):
    # - Selected database record.
    record = db.get(EmployeeRequest, request_id)
    # - Check whether value is missing.
    if record is None:
        # - Report missing requested record.
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - Check the current account role.
    if user.role == "staff" and record.employee_id != user.id:
        # - Reject forbidden user action.
        raise HTTPException(403, "Tento požadavek nemůžeš upravit.")
    # - Check requested employee ownership.
    # - str(): Convert value to text.
    if data.employee_id is not None and data.employee_id != str(record.employee_id):
        # - Reject forbidden user action.
        raise HTTPException(403, "Vlastníka požadavku nelze změnit.")
    # - Check the current account role.
    if user.role == "staff":
        # - Input or response data.
        data = data.model_copy(update={"status": "draft"})
    # - Pass checked input to service.
    return service.update_request(db, request_id, data, user)


# === Method: decide_request ===
# Records the manager decision on a selected employee request.
# Input request_id: Record ID from URL path.
# Input data: Validated input from caller or FastAPI.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/{request_id}/decision", status_code=204)
def decide_request(
    request_id: RecordId, data: RequestDecision, user: ManagerUser, db: DbSession
):
    # - Check whether value is missing.
    if db.get(EmployeeRequest, request_id) is None:
        # - Report missing requested record.
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - Pass checked input to service.
    service.decide_request(db, request_id, data, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)
