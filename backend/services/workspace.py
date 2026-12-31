"""Start here: assemble the data that the React screens need to render."""

from sqlalchemy.orm import Session

from models import User
from schemas import WorkspaceResponse


def get_workspace(db: Session, actor: User) -> WorkspaceResponse:
    """Load staff/qualifications, schedules/assignments, requests and candidate pairs.

    Return string IDs and camelCase DTOs through schemas.py. Management receives
    private employee fields, all requests, schedule alternatives, settings and
    the latest job; staff receive public colleague fields, published schedules,
    their requests and relevant swaps. The router adds a privacy boundary too.
    Derive planning.closed from the server date in Europe/Prague; calculate
    Job.found from worker counters and Job.target only for LIMIT mode. For
    management swap history, project the accepted recipient/shift pair only.
    Do not invent settings or fixture schedules when records are missing.
    """
    raise NotImplementedError("services.workspace.get_workspace")
