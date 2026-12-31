from fastapi import APIRouter, Response

from dependencies import DbSession, ManagerUser
from schemas import SettingsPayload
from services import settings as service

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.put("", status_code=204)
def save_settings(data: SettingsPayload, user: ManagerUser, db: DbSession):
    service.save_settings(db, data, user)
    return Response(status_code=204)
