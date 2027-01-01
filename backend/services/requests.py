"""Request persistence, cutoff policy and approval transitions to implement."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import RequestCreate, RequestDecision, RequestPatch, RequestResponse


# === Method: create_request ===
# Unfinished: creates a request after checking the target employee and caller.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: RequestResponse.
def create_request(db: Session, data: RequestCreate, actor: User) -> RequestResponse:
    """Map the six Czech request labels to model kinds and check target employees.

    Enforce the planning cutoff for staff, save all recurrence fields, commit and
    mark affected running/paused jobs stale. recorded is distinct from approved.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.requests.create_request")


# === Method: update_request ===
# Unfinished: checks request ownership and passes the supplied changes to the service.
# Input db: Open session passed by caller.
# Input request_id: Record ID supplied by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: RequestResponse.
def update_request(
    db: Session, request_id: int, data: RequestPatch, actor: User
) -> RequestResponse:
    """Merge only supplied fields with stored data and validate the complete result.

    Reuse RequestCreate validation after merging; enforce cutoff, normalize
    irrelevant colleague/days fields, save review metadata if needed and commit.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.requests.update_request")


# === Method: decide_request ===
# Unfinished: records the manager decision on a selected employee request.
# Input db: Open session passed by caller.
# Input request_id: Record ID supplied by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: None.
def decide_request(
    db: Session, request_id: int, data: RequestDecision, actor: User
) -> None:
    """Set approved/rejected and reviewed_by/reviewed_at; commit and mark jobs stale."""
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.requests.decide_request")


# === Method: submit_requests ===
# Unfinished: submits the signed-in employee draft requests before the cutoff.
# Input db: Open session passed by caller.
# Input actor: Authenticated account from calling router.
# Returns: None.
def submit_requests(db: Session, actor: User) -> None:
    """Before cutoff, change only this employee's drafts to pending in one commit."""
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.requests.submit_requests")
