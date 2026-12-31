from fastapi import APIRouter, HTTPException, Response

from dependencies import DbSession, ManagerUser, RecordId
from models import Schedule
from services import schedules as service

router = APIRouter(prefix="/schedules", tags=["Schedules"])


@router.post("/{schedule_id}/publish", status_code=204)
def publish_schedule(schedule_id: RecordId, user: ManagerUser, db: DbSession):
    if db.get(Schedule, schedule_id) is None:
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    service.publish_schedule(db, schedule_id, user)
    return Response(status_code=204)
