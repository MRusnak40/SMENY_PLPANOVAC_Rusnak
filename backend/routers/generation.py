from fastapi import APIRouter, Response

from dependencies import DbSession, ManagerUser
from schemas import GenerationControl, GenerationStart, JobResponse
from services import generation as service

router = APIRouter(prefix="/generation", tags=["Generation"])


@router.post("", response_model=JobResponse, status_code=201)
def start_generation(data: GenerationStart, user: ManagerUser, db: DbSession):
    return service.start_generation(db, data, user)


@router.post("/control", status_code=204)
def control_generation(data: GenerationControl, user: ManagerUser, db: DbSession):
    service.control_generation(db, data, user)
    return Response(status_code=204)
