"""Job/process orchestration to implement; the HTTP layer does not run a solver."""

from sqlalchemy.orm import Session

from models import User
from schemas import GenerationControl, GenerationStart, JobResponse


def start_generation(db: Session, data: GenerationStart, actor: User) -> JobResponse:
    """Validate inputs, create the period and immutable JSON snapshot, start workers.

    Persist the mode-specific limit/timeout, job and worker rows atomically.
    Give each process its own DB session. Save committed solutions as draft
    schedules; update worker counters together with those commits. Handle
    exhaustion, timeout, failure and stop distinctly, with durable process logs.
    """
    raise NotImplementedError("services.generation.start_generation")


def control_generation(db: Session, data: GenerationControl, actor: User) -> None:
    """Pause/resume/stop the active job with valid, synchronized state transitions.

    A restart is a new job/snapshot. Resume keeps the original inputs and elapsed
    runtime; stale input edits must never silently change a running calculation.
    """
    raise NotImplementedError("services.generation.control_generation")
