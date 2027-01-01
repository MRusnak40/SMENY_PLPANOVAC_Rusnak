"""Durable job lifecycle around real spawned multiprocessing workers."""

from datetime import UTC, datetime
import logging
from fastapi import HTTPException
from sqlalchemy import select
from models import GenerationJob, GenerationWorker, PlanningPeriod, User
from sqlalchemy.orm import Session
from schemas import PlanningInput, GenerationStart, GenerationControl, JobResponse
from services import data as shared, planning, processes


# === Method: recover_jobs ===
# Marks calculations interrupted by an API restart as failed rather than completed.
# Input db: Independent startup or router session.
def recover_jobs(db):
    for job in db.scalars(select(GenerationJob).where(GenerationJob.status.in_(("running", "paused")))):
        # - Check whether data is missing.
        if processes.active(job.id) is None:
            logging.getLogger(__name__).warning("Job %s interrupted by API restart", job.id)
            job.status, job.finished_at, job.resumed_at = "failed", datetime.now(UTC), None
            # - Human-readable calculation completion reason.
            job.reason = "Běh přerušen restartem aplikace; spusť nový výpočet."
            for row in db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == job.id)):
                # - Check the current workflow state.
                if row.status != "completed":
                    row.status = "failed"
    # - Send changes; keep transaction open.
    db.flush()


# === Method: start_generation ===
# Persists a frozen input and launches the requested number of real processes.
# Inputs db/data/actor: Router session, validated configuration, manager account.
def start_generation(db: Session, data: GenerationStart, actor: User) -> JobResponse:
    # - Require an active manager account.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    recover_jobs(db)
    # - Check the current workflow state.
    if db.scalar(select(GenerationJob.id).where(GenerationJob.status.in_(("running", "paused"))).limit(1)):
        # - Reject invalid operation or input.
        raise HTTPException(409, "Nejprve zastav běžící výpočet.")
    # - Selected database planning period.
    period = db.get(PlanningPeriod, data.from_date.replace(day=1))
    # - Check whether data is missing.
    if period is None or not period.is_selected or (period.from_date, period.to_date) != (data.from_date, data.to_date):
        planning.select_period(db, PlanningInput(month=data.month, from_date=data.from_date, to_date=data.to_date), actor)
        # - Serialize mutations before validating inputs.
        shared.lock_inputs(db)
        # - Check the current workflow state.
        if db.scalar(select(GenerationJob.id).where(GenerationJob.status.in_(("running", "paused"))).limit(1)):
            # - Reject invalid operation or input.
            raise HTTPException(409, "Jiný výpočet byl mezitím spuštěn.")
        # - Selected database planning period.
        period = db.get(PlanningPeriod, data.from_date.replace(day=1))
    # - Immutable input snapshot for workers.
    frozen = planning.snapshot(db, period)
    from services.rules import Rules
    # - Check snapshot before spawning children.
    Rules(frozen)
    # - Current UTC timestamp.
    now = datetime.now(UTC)
    # - Persisted generation job.
    job = GenerationJob(period_month=period.month, created_by=actor.id, mode=data.mode,
                        processes=data.processes, solution_limit=data.limit, timeout_seconds=data.timeout,
                        input_snapshot=frozen, status="running", stale=False, elapsed_ms=0,
                        started_at=now, resumed_at=now)
    # - Queue record for database saving.
    db.add(job)
    # - Send changes; keep transaction open.
    db.flush()
    for number in range(1, data.processes + 1):
        # - Queue record for database saving.
        db.add(GenerationWorker(job_id=job.id, worker_no=number, status="queued", found=0))
    # - Reserve ownership before releasing transaction lock.
    bind = db.get_bind()
    # - Owned process controls and handles.
    runtime = None
    try:
        # - Owned process controls and handles.
        runtime = processes.spawn(job, frozen, bind.url, dict(bind.get_execution_options()), start=False)
        # - Commit all related changes together.
        db.commit()
        # - Start this process or thread.
        runtime.thread.start()
    except Exception:
        import logging
        # - Persist error details and traceback.
        logging.getLogger(__name__).exception("Could not start generation coordinator")
        # - Database record identifier.
        identifier = job.id
        # - Undo the uncommitted database transaction.
        db.rollback()
        # - Check whether data is missing.
        if runtime is not None:
            # - Remove this relation when present.
            processes.discard(runtime)
        persisted = db.get(GenerationJob, identifier)
        # - Check whether data is missing.
        if persisted is not None:
            persisted.status, persisted.reason, persisted.finished_at, persisted.resumed_at = "failed", "Výpočetní procesy nelze spustit.", datetime.now(UTC), None
            for row in db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == identifier)):
                row.status = "failed"
            # - Commit all related changes together.
            db.commit()
        # - Reject invalid operation or input.
        raise HTTPException(503, "Výpočetní procesy nelze spustit; podrobnosti jsou v logu.") from None
    # - Return the prepared result.
    return shared.job_dto(db, job)


# === Method: control_generation ===
# Changes state without replacing snapshots or discarding paused generator stacks.
# Inputs db/data/actor: Session, pause/resume/stop action, manager account.
def control_generation(db: Session, data: GenerationControl, actor: User) -> None:
    from security import _utc
    # - Require an active manager account.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Persisted generation job.
    job = db.scalar(select(GenerationJob).where(GenerationJob.status.in_(("running", "paused")))
                    .order_by(GenerationJob.id.desc()).with_for_update().execution_options(populate_existing=True))
    # - Check whether data is missing.
    if job is None:
        # - Reject invalid operation or input.
        raise HTTPException(409, "Žádný výpočet právě neběží.")
    # - Owned process controls and handles.
    runtime = processes.active(job.id)
    # - Check whether data is missing.
    if runtime is None:
        recover_jobs(db)
        # - Commit all related changes together.
        db.commit()
        # - Reject invalid operation or input.
        raise HTTPException(409, "Původní procesy už neběží; spusť nový výpočet.")
    expected = "paused" if data.action == "resume" else "running"
    # - Check the current workflow state.
    if data.action != "stop" and job.status != expected:
        # - Reject invalid operation or input.
        raise HTTPException(409, "Tato změna stavu teď není možná.")
    # - Current UTC timestamp.
    now = datetime.now(UTC)
    if job.resumed_at:
        job.elapsed_ms += max(0, int((now - _utc(job.resumed_at)).total_seconds() * 1000))
    job.resumed_at = now if data.action == "resume" else None
    job.status = {"pause": "paused", "resume": "running", "stop": "stopped"}[data.action]
    if data.action == "stop":
        job.reason, job.finished_at = "Výpočet zastaven uživatelem.", now
    for row in db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == job.id)):
        # - Check the current workflow state.
        if row.status in {"queued", "running", "paused"}:
            row.status = job.status
    # - Commit all related changes together.
    db.commit()
    if data.action == "pause":
        # - Clear the shared process event.
        runtime.running.clear()
    else:
        if data.action == "stop":
            # - Signal the shared process event.
            runtime.stopped.set()
        # - Signal the shared process event.
        runtime.running.set()
    # - Persist the requested lifecycle transition.
    logging.getLogger(__name__).info("Job %s action=%s actor=%s", job.id, data.action, actor.id)
