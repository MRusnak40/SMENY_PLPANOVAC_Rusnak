"""Request persistence, cutoff policy and approval transitions to implement."""

from sqlalchemy.orm import Session

from models import User
from schemas import RequestCreate, RequestDecision, RequestPatch, RequestResponse


def create_request(db: Session, data: RequestCreate, actor: User) -> RequestResponse:
    """Map the six Czech request labels to model kinds and check target employees.

    Enforce the planning cutoff for staff, save all recurrence fields, commit and
    mark affected running/paused jobs stale. recorded is distinct from approved.
    """
    raise NotImplementedError("services.requests.create_request")


def update_request(
    db: Session, request_id: int, data: RequestPatch, actor: User
) -> RequestResponse:
    """Merge only supplied fields with stored data and validate the complete result.

    Reuse RequestCreate validation after merging; enforce cutoff, normalize
    irrelevant colleague/days fields, save review metadata if needed and commit.
    """
    raise NotImplementedError("services.requests.update_request")


def decide_request(
    db: Session, request_id: int, data: RequestDecision, actor: User
) -> None:
    """Set approved/rejected and reviewed_by/reviewed_at; commit and mark jobs stale."""
    raise NotImplementedError("services.requests.decide_request")


def submit_requests(db: Session, actor: User) -> None:
    """Before cutoff, change only this employee's drafts to pending in one commit."""
    raise NotImplementedError("services.requests.submit_requests")
