"""Job/process orchestration to implement; the HTTP layer does not run a solver."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import GenerationControl, GenerationStart, JobResponse


# === Method: start_generation ===
# Unfinished: starts schedule generation using the selected period and mode.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: JobResponse.
def start_generation(db: Session, data: GenerationStart, actor: User) -> JobResponse:
    """Validate inputs, create the period and immutable JSON snapshot, start workers.

    Persist the mode-specific limit/timeout, job and worker rows atomically.
    Give each process its own DB session. Save committed solutions as draft
    schedules; update worker counters together with those commits. Handle
    exhaustion, timeout, failure and stop distinctly, with durable process logs.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.generation.start_generation")


# === Method: control_generation ===
# Unfinished: passes a pause, resume, or stop action to generation control.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: None.
def control_generation(db: Session, data: GenerationControl, actor: User) -> None:
    """Pause/resume/stop the active job with valid, synchronized state transitions.

    A restart is a new job/snapshot. Resume keeps the original inputs and elapsed
    runtime; stale input edits must never silently change a running calculation.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.generation.control_generation")
