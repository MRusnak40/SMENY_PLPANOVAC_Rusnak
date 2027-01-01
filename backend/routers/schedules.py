# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException, Response

# - Injected database and permission dependencies.
from dependencies import DbSession, ManagerUser, RecordId
# - Project database table classes.
from models import Schedule
# - Project business operation methods.
from services import schedules as service

# - HTTP route group.
# - prefix='/schedules': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/schedules", tags=["Schedules"])


# === Method: publish_schedule ===
# Publishes the selected schedule after the required validation.
# Input schedule_id: Record ID from URL path.
# Input user: Manager from role-checking FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/{schedule_id}/publish", status_code=204)
def publish_schedule(schedule_id: RecordId, user: ManagerUser, db: DbSession):
    # - Check whether value is missing.
    if db.get(Schedule, schedule_id) is None:
        # - Report missing requested record.
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    # - Pass checked input to service.
    service.publish_schedule(db, schedule_id, user)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)
