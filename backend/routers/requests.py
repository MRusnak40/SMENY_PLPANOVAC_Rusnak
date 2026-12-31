from fastapi import APIRouter, HTTPException, Response

from dependencies import CurrentUser, DbSession, ManagerUser, RecordId, StaffUser
from models import EmployeeRequest
from schemas import RequestCreate, RequestDecision, RequestPatch, RequestResponse
from services import requests as service

router = APIRouter(prefix="/requests", tags=["Requests"])


@router.post("/submit", status_code=204)
def submit_requests(user: StaffUser, db: DbSession):
    service.submit_requests(db, user)
    return Response(status_code=204)


@router.post("", response_model=RequestResponse, status_code=201)
def create_request(data: RequestCreate, user: CurrentUser, db: DbSession):
    if user.role == "staff":
        if data.employee_id is not None and data.employee_id != str(user.id):
            raise HTTPException(403, "Můžeš vytvářet pouze vlastní požadavky.")
        if data.colleague_id == str(user.id):
            raise HTTPException(422, "Vyber jiného zaměstnance.")
        data = data.model_copy(update={"employee_id": str(user.id), "status": "draft"})
    elif data.employee_id is None:
        raise HTTPException(422, "Vyber zaměstnance pro tento požadavek.")
    return service.create_request(db, data, user)


@router.patch("/{request_id}", response_model=RequestResponse)
def update_request(
    request_id: RecordId, data: RequestPatch, user: CurrentUser, db: DbSession
):
    record = db.get(EmployeeRequest, request_id)
    if record is None:
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    if user.role == "staff" and record.employee_id != user.id:
        raise HTTPException(403, "Tento požadavek nemůžeš upravit.")
    if data.employee_id is not None and data.employee_id != str(record.employee_id):
        raise HTTPException(403, "Vlastníka požadavku nelze změnit.")
    if user.role == "staff":
        data = data.model_copy(update={"status": "draft"})
    return service.update_request(db, request_id, data, user)


@router.post("/{request_id}/decision", status_code=204)
def decide_request(
    request_id: RecordId, data: RequestDecision, user: ManagerUser, db: DbSession
):
    if db.get(EmployeeRequest, request_id) is None:
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    service.decide_request(db, request_id, data, user)
    return Response(status_code=204)
