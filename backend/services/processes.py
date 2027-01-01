"""Spawned search workers with bounded queues and coordinated persistence."""

import logging
import multiprocessing as mp
import os
import queue
import threading
import time
from datetime import UTC, datetime

from services.rules import Rules, search

# - Registry belongs to this API process.
_jobs = {}
_lock = threading.Lock()
log = logging.getLogger(__name__)


# === Method: worker ===
# Searches one disjoint partition while retaining its stack during pauses.
# Inputs snapshot/index/count/events/messages/barrier: Frozen data and process primitives.
def worker(snapshot, index, count, running, stopped, messages, barrier):
    from logging_config import configure_logging
    configure_logging()
    logger = logging.getLogger(__name__)
    paused = False

    # === Method: checkpoint ===
    # Cooperatively pauses or stops without discarding the generator stack.
    # Inputs: Shared process events from worker closure.
    def checkpoint():
        # - Reuse the worker's pause flag.
        nonlocal paused
        while True:
            parent = mp.parent_process()
            # - Check whether data is missing.
            if stopped.is_set() or parent is not None and not parent.is_alive():
                # - Stop this cancelled calculation.
                raise InterruptedError
            if not running.is_set() and not paused:
                # - Record process pause transition.
                logger.info("Worker %s paused", index + 1)
                paused = True
            if running.wait(0.1):
                if paused:
                    # - Record process resume transition.
                    logger.info("Worker %s resumed", index + 1)
                    paused = False
                # - Return the prepared result.
                return

    # === Method: send ===
    # Applies backpressure while keeping cancellation responsive.
    # Input message: Worker result or status tuple.
    def send(message):
        while True:
            checkpoint()
            try:
                # - Send status/result through process queue.
                messages.put(message, timeout=0.1)
                # - Return the prepared result.
                return
            except queue.Full:
                continue

    try:
        # - Persist an informational log record.
        logger.info("Worker %s ready pid=%s", index + 1, os.getpid())
        send(("ready", index, os.getpid()))
        # - Begin only after all workers exist.
        barrier.wait(timeout=30)
        for result in search(snapshot, (index, count), checkpoint):
            send(("result", index, result))
        send(("done", index, None))
        # - Persist an informational log record.
        logger.info("Worker %s exhausted partition", index + 1)
    except InterruptedError:
        # - Persist an informational log record.
        logger.info("Worker %s stopped", index + 1)
    except BaseException:
        # - Persist error details and traceback.
        logger.exception("Worker %s failed", index + 1)
        try:
            # - Send status/result through process queue.
            messages.put(("error", index, "Výpočetní proces selhal; podrobnosti jsou v logu."), timeout=0.5)
        except queue.Full:
            pass
        # - Reject invalid operation or input.
        raise
    finally:
        # - Flush transport before normal exit.
        parent = mp.parent_process()
        cancelled = stopped.is_set() or parent is not None and not parent.is_alive()
        if cancelled:
            # - Avoid blocked transport during cancellation.
            messages.cancel_join_thread()
        # - Release the owned resource.
        messages.close()
        if not cancelled:
            # - Finish the queue transport thread.
            messages.join_thread()


# === Class: Runtime ===
# Owns process controls; database connections stay in the coordinator thread.
class Runtime:
    # === Method: __init__ ===
    # Creates spawn-compatible events, queue, and worker synchronization.
    # Inputs job_id/count: Persisted job identifier and process count.
    def __init__(self, job_id, count):
        self.job_id = job_id
        self.context = mp.get_context("spawn")
        self.running, self.stopped = self.context.Event(), self.context.Event()
        # - Signal the shared process event.
        self.running.set()
        self.messages = self.context.Queue(maxsize=32)
        self.barrier = self.context.Barrier(count)
        self.children = []
        self.ready_pids = {}
        self.thread = None


# === Method: active ===
# Finds a calculation owned by this API process.
# Input job_id: Persisted generation identifier.
def active(job_id):
    # - Release resource after this block.
    with _lock:
        # - Return the prepared result.
        return _jobs.get(job_id)


# === Method: discard ===
# Releases a reserved runtime when its coordinator thread could not start.
# Input runtime: Reserved controls from generation startup.
def discard(runtime):
    # - Release resource after this block.
    with _lock:
        _jobs.pop(runtime.job_id, None)
    # - Release the owned resource.
    runtime.messages.close()
    # - Finish the queue transport thread.
    runtime.messages.join_thread()


# === Method: spawn ===
# Starts a coordinator without blocking the HTTP request.
# Inputs job/snapshot/url/options: Job DTO, saved input, connection settings.
def spawn(job, snapshot, url, options, start=True):
    # - Owned process controls and handles.
    runtime = Runtime(job.id, job.processes)
    runtime.thread = threading.Thread(target=coordinate, args=(runtime, snapshot, url, options),
                                     name=f"generation-{job.id}", daemon=True)
    # - Release resource after this block.
    with _lock:
        _jobs[job.id] = runtime
    try:
        if start:
            # - Start this process or thread.
            runtime.thread.start()
    except BaseException:
        # - Release resource after this block.
        with _lock:
            _jobs.pop(job.id, None)
        # - Release the owned resource.
        runtime.messages.close()
        # - Reject invalid operation or input.
        raise
    # - Return the prepared result.
    return runtime


# === Method: coordinate ===
# Receives worker output and commits each complete schedule with its counter.
# Inputs runtime/snapshot/url/options: Owned controls and independent DB configuration.
def coordinate(runtime, snapshot, url, options):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from models import Assignment, GenerationJob, GenerationWorker, Schedule, Shift
    from services import data as shared
    engine = create_engine(url, execution_options=options, pool_pre_ping=True, hide_parameters=True)
    sessions = sessionmaker(engine)
    done, ready, seen = set(), set(), set()
    failure, reason, final_status = None, None, "completed"
    try:
        # - Release resource after this block.
        with sessions() as db:
            # - Selected database record.
            row = db.get(GenerationJob, runtime.job_id)
            count = row.processes
        for index in range(count):
            child = runtime.context.Process(target=worker,
                args=(snapshot, index, count, runtime.running, runtime.stopped, runtime.messages, runtime.barrier),
                name=f"job-{runtime.job_id}-worker-{index + 1}", daemon=True)
            # - Start this process or thread.
            child.start()
            # - Append one item to list.
            runtime.children.append(child)
        # - Persist an informational log record.
        # - Comprehension: Build collection using loop.
        log.info("Job %s started pids=%s", runtime.job_id, [p.pid for p in runtime.children])
        while True:
            # - Release resource after this block.
            with sessions() as db:
                # - Persisted generation job.
                job = db.get(GenerationJob, runtime.job_id)
                # - Active runtime, excluding paused time.
                elapsed = job.elapsed_ms / 1000
                # - Check the current workflow state.
                if job.status == "running" and job.resumed_at:
                    from security import _utc
                    elapsed += (datetime.now(UTC) - _utc(job.resumed_at)).total_seconds()
                # - Check the current workflow state.
                if job.status == "stopped" or runtime.stopped.is_set():
                    reason, final_status = job.reason or "Výpočet zastaven uživatelem.", "stopped"
                    break
                if job.mode == "TIMEOUT" and elapsed >= job.timeout_seconds:
                    # - Human-readable calculation completion reason.
                    reason = "Dosažen časový limit; úplnost hledání není prokázána."
                    break
            # - Check whether data is missing.
            if any(child.exitcode not in (None, 0) for child in runtime.children):
                # - Reject invalid operation or input.
                raise RuntimeError("Výpočetní proces neočekávaně skončil.")
            try:
                kind, index, payload = runtime.messages.get(timeout=0.1)
            except queue.Empty:
                # - Check whether data is missing.
                if all(child.exitcode is not None for child in runtime.children) and len(done) != count:
                    # - Reject invalid operation or input.
                    raise RuntimeError("Výpočet skončil bez potvrzení dokončených úloh.")
                continue
            if kind == "error":
                # - Reject invalid operation or input.
                raise RuntimeError(payload)
            if kind == "ready":
                # - Queue record for database saving.
                ready.add(index)
                runtime.ready_pids[index] = payload
                # - Commit together; rollback on failure.
                with sessions.begin() as db:
                    # - Stored progress for this worker.
                    worker_row = db.scalar(select(GenerationWorker).where(GenerationWorker.job_id == runtime.job_id, GenerationWorker.worker_no == index + 1))
                    state = db.get(GenerationJob, runtime.job_id).status
                    worker_row.status = state if state in {"running", "paused", "stopped"} else "running"
                continue
            if kind == "done":
                # - Queue record for database saving.
                done.add(index)
                # - Commit together; rollback on failure.
                with sessions.begin() as db:
                    # - Stored progress for this worker.
                    worker_row = db.scalar(select(GenerationWorker).where(GenerationWorker.job_id == runtime.job_id, GenerationWorker.worker_no == index + 1))
                    worker_row.status = "completed"
                if len(done) == count:
                    # - Human-readable calculation completion reason.
                    reason = "Prohledány všechny možnosti." if seen else "Prohledány všechny možnosti; zadání je nesplnitelné."
                    break
                continue
            if kind != "result" or not Rules(snapshot).valid(payload):
                # - Reject invalid operation or input.
                raise RuntimeError("Proces vrátil neplatný výsledek.")
            # - Unique ordered solution representation.
            signature = tuple((day.isoformat(), shift, tuple(sorted(ids))) for (day, shift), ids in sorted(payload.items()))
            if signature in seen:
                # - Reject invalid operation or input.
                raise RuntimeError("Procesy vrátily duplicitní řešení.")
            # - Commit together; rollback on failure.
            with sessions.begin() as db:
                # - Persisted generation job.
                job = db.scalar(select(GenerationJob).where(GenerationJob.id == runtime.job_id).with_for_update())
                # - Check the current workflow state.
                if job.status not in {"running", "paused"}:
                    continue
                # - Persisted progress for all workers.
                workers = list(db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == job.id)))
                found = sum(w.found for w in workers)
                # - Check the applicable configured limit.
                if job.mode == "LIMIT" and found >= job.solution_limit:
                    # - Human-readable calculation completion reason.
                    reason = "Dosažen požadovaný počet řešení."
                    break
                # - Complete draft schedule being saved.
                schedule = Schedule(period_month=job.period_month, job_id=job.id,
                                    name=f"Varianta {found + 1}", status="draft", created_by=job.created_by)
                # - Queue record for database saving.
                db.add(schedule)
                # - Send changes; keep transaction open.
                db.flush()
                for (day, shift_type), identifiers in sorted(payload.items()):
                    # - Stored day or night shift.
                    shift = Shift(schedule_id=schedule.id, shift_date=day, type=shift_type)
                    # - Queue record for database saving.
                    db.add(shift)
                    # - Send changes; keep transaction open.
                    db.flush()
                    for identifier in identifiers:
                        # - Queue record for database saving.
                        db.add(Assignment(shift_id=shift.id, employee_id=identifier, assigned_by=job.created_by))
                # - Worker responsible for this solution.
                selected = next(w for w in workers if w.worker_no == index + 1)
                selected.found += 1
                limit_reached = job.mode == "LIMIT" and found + 1 >= job.solution_limit
            # - Count only committed complete solutions.
            seen.add(signature)
            # - Persist an informational log record.
            log.info("Job %s worker %s saved solution %s", runtime.job_id, index + 1, len(seen))
            # - Check the applicable configured limit.
            if limit_reached:
                # - Human-readable calculation completion reason.
                reason = "Dosažen požadovaný počet řešení."
                break
    except BaseException:
        # - Persist error details and traceback.
        log.exception("Job %s failed", runtime.job_id)
        failure, final_status = True, "failed"
        # - Human-readable calculation completion reason.
        reason = "Výpočet selhal nebo byl neúplný; podrobnosti jsou v logu."
    finally:
        # - Signal the shared process event.
        runtime.stopped.set()
        # - Signal the shared process event.
        runtime.running.set()
        # - Maximum allowed wait deadline.
        deadline = time.monotonic() + 3
        # - Drain transport while children stop.
        while any(p.is_alive() for p in runtime.children) and time.monotonic() < deadline:
            try:
                runtime.messages.get(timeout=0.1)
            except queue.Empty:
                pass
        for child in runtime.children:
            # - Check the actual child-process state.
            if child.is_alive():
                # - Terminate the remaining child process.
                child.terminate()
            # - Wait for the process/thread exit.
            child.join(timeout=2)
            # - Check the actual child-process state.
            if child.is_alive():
                # - Force-stop an unresponsive child.
                child.kill()
                # - Wait for the process/thread exit.
                child.join(timeout=2)
            # - Release the owned resource.
            child.close()
        try:
            # - Commit together; rollback on failure.
            with sessions.begin() as db:
                from security import _utc
                # - Persisted generation job.
                job = db.scalar(select(GenerationJob).where(GenerationJob.id == runtime.job_id).with_for_update())
                if job:
                    if job.resumed_at:
                        job.elapsed_ms += max(0, int((datetime.now(UTC) - _utc(job.resumed_at)).total_seconds() * 1000))
                    # - Check the current workflow state.
                    if job.status != "stopped":
                        job.status, job.reason = final_status, reason
                    job.finished_at, job.resumed_at = datetime.now(UTC), None
                    for row in db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == job.id)):
                        # - Check the current workflow state.
                        if row.status != "completed":
                            row.status = "failed" if failure else "stopped" if final_status == "stopped" else "completed"
        except BaseException:
            # - Persist error details and traceback.
            log.exception("Could not finalize job %s", runtime.job_id)
        # - Release the owned resource.
        runtime.messages.close()
        # - Finish the queue transport thread.
        runtime.messages.join_thread()
        engine.dispose()
        # - Release resource after this block.
        with _lock:
            _jobs.pop(runtime.job_id, None)
        # - Persist an informational log record.
        log.info("Job %s finished status=%s reason=%s", runtime.job_id, final_status, reason)


# === Method: shutdown ===
# Stops all owned processes and waits for coordinator cleanup during app exit.
# Inputs: Registry of this API process.
def shutdown():
    # - Release resource after this block.
    with _lock:
        runtimes = list(_jobs.values())
    for runtime in runtimes:
        # - Signal the shared process event.
        runtime.stopped.set()
        # - Signal the shared process event.
        runtime.running.set()
    for runtime in runtimes:
        # - Wait for the process/thread exit.
        runtime.thread.join(timeout=12)
