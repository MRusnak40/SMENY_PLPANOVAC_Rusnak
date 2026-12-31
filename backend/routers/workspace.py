from fastapi import APIRouter

from dependencies import CurrentUser, DbSession
from schemas import PublicEmployeeResponse, WorkspaceResponse
from services import workspace as service

router = APIRouter(tags=["Workspace"])


@router.get("/workspace", response_model=WorkspaceResponse)
def workspace(user: CurrentUser, db: DbSession):
    result = WorkspaceResponse.model_validate(service.get_workspace(db, user))
    if user.role == "manager":
        result = result.model_copy(
            update={"swaps": [s for s in result.swaps if s.status == "accepted"]}
        )
    if user.role == "staff":
        # Enforce privacy at the HTTP boundary even if a future service overfetches.
        result = result.model_copy(
            update={
                "employees": [
                    PublicEmployeeResponse.model_validate(p.model_dump())
                    for p in result.employees
                ],
                "schedules": [s for s in result.schedules if s.status == "published"],
                "requests": [
                    r for r in result.requests if r.employee_id == str(user.id)
                ],
                "swaps": [
                    s
                    for s in result.swaps
                    if s.sender_id == str(user.id) or str(user.id) in s.recipient_ids
                ],
                "settings": None,
                "job": None,
            }
        )
    return result
