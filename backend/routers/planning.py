from fastapi import APIRouter

from dependencies import DbSession, ManagerUser
from schemas import PlanningInput, PlanningResponse
from services import planning as service

router = APIRouter(prefix="/planning", tags=["Planning"])


@router.put("", response_model=PlanningResponse)
def select_period(data: PlanningInput, user: ManagerUser, db: DbSession):
    return service.select_period(db, data, user)
