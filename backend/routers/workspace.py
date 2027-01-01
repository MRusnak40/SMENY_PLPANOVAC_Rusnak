# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - HTTP framework and dependency helpers.
from fastapi import APIRouter

# - Injected database and permission dependencies.
from dependencies import CurrentUser, DbSession
# - Project input and response schemas.
from schemas import PublicEmployeeResponse, WorkspaceResponse
# - Project business operation methods.
from services import workspace as service

# - HTTP route group.
# - tags: API documentation group labels.
router = APIRouter(tags=["Workspace"])


# === Method: workspace ===
# Builds the workspace response and filters private data by user role.
# Input user: User from authenticated FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.get("/workspace", response_model=WorkspaceResponse)
def workspace(user: CurrentUser, db: DbSession):
    # - Operation output for further checks.
    result = WorkspaceResponse.model_validate(service.get_workspace(db, user))
    # - Check the current account role.
    if user.role == "manager":
        # - Operation output for further checks.
        result = result.model_copy(
            # - Comprehension: Build collection using loop.
            update={"swaps": [s for s in result.swaps if s.status == "accepted"]}
        )
    # - Check the current account role.
    if user.role == "staff":
        # Enforce privacy at the HTTP boundary even if a future service overfetches.
        # - Operation output for further checks.
        result = result.model_copy(
            update={
                # - employees: Employee response records.
                # - Comprehension: Build collection using loop.
                "employees": [
                    # - model_dump(): Convert model to Python dictionary.
                    PublicEmployeeResponse.model_validate(p.model_dump())
                    for p in result.employees
                ],
                # - schedules: Schedule response records.
                # - Comprehension: Build collection using loop.
                "schedules": [s for s in result.schedules if s.status == "published"],
                # - requests: Employee planning requests.
                # - Comprehension: Build collection using loop.
                "requests": [
                    # - str(): Convert value to text.
                    r for r in result.requests if r.employee_id == str(user.id)
                ],
                # - swaps: Shift exchange offers.
                # - Comprehension: Build collection using loop.
                "swaps": [
                    s
                    for s in result.swaps
                    # - str(): Convert value to text.
                    if s.sender_id == str(user.id) or str(user.id) in s.recipient_ids
                ],
                # - settings: Shared planning configuration.
                "settings": None,
                # - job: Current generation job.
                "job": None,
            }
        )
    # - Return the prepared result.
    return result
