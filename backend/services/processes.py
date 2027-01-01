"""Dynamic spawned workers, transferable search chunks, and result reservations."""

from collections import deque
from datetime import UTC, datetime
import hashlib
import logging
import multiprocessing as mp
import os
import queue
import threading
import time

from services.rules import Rules, SearchBatch, SearchFrame, search_batch, split_frame

# - Registry belongs to this API process.
_jobs = {}
_lock = threading.Lock()
log = logging.getLogger(__name__)


# === Method: worker ===
# Runs bounded tasks and returns unfinished branches for redistribution.
# Inputs snapshot/index/controls/commands/messages: Frozen inputs and owned IPC primitives.
def worker(snapshot, index, running, stopped, allowed, commands, messages):
    from logging_config import configure_logging
    configure_logging()
    logger = logging.getLogger(__name__)
    rules = Rules(snapshot)
    paused = False

    # === Method: checkpoint ===
    # Preserves local work during user pauses and handles parent loss.
    # Inputs: Shared events and process parent from closure.
    def checkpoint():
        nonlocal paused
        while True:
            parent = mp.parent_process()
            if stopped.is_set() or parent is not None and not parent.is_alive():
                raise InterruptedError
            if not running.is_set() and not paused:
                logger.info("Worker %s paused", index + 1)
                paused = True
            if running.wait(0.1):
                if paused:
                    logger.info("Worker %s resumed", index + 1)
                    paused = False
                return

    # === Method: send ===
    # Applies output backpressure without ignoring cancellation.
    # Inputs kind/token/payload: Message category, reservation ID, returned data.
    def send(kind, token, payload):
        while True:
            checkpoint()
            try:
                messages.put((kind, index, token, payload), timeout=0.1)
                return
            except queue.Full:
                continue

    try:
        logger.info("Worker %s ready pid=%s", index + 1, os.getpid())
        send("ready", 0, os.getpid())
        while True:
            checkpoint()
            try:
                token, frames = commands.get(timeout=0.1)
            except queue.Empty:
                # - Idle workers block without searching.
                continue
            batch = search_batch(rules, frames, checkpoint, allowed)
            send("batch", token, batch)
    except InterruptedError:
        logger.info("Worker %s stopped", index + 1)
    except BaseException:
        logger.exception("Worker %s failed", index + 1)
        try:
            messages.put(("error", index, 0, "Výpočetní proces selhal; podrobnosti jsou v logu."), timeout=0.5)
        except queue.Full:
            pass
        raise
    finally:
        parent = mp.parent_process()
        cancelled = stopped.is_set() or parent is not None and not parent.is_alive()
        if cancelled:
            messages.cancel_join_thread()
        messages.close()
        if not cancelled:
            messages.join_thread()


# === Class: Runtime ===
# Owns the bounded process pool and read-only scheduling metrics.
class Runtime:
    # === Method: __init__ ===
    # Creates spawn-compatible controls without launching unused processes.
    # Inputs job_id/count: Persisted job ID and maximum pool size.
    def __init__(self, job_id, count):
        self.job_id, self.count = job_id, count
        self.context = mp.get_context("spawn")
        self.running, self.stopped = self.context.Event(), self.context.Event()
        self.running.set()
        self.messages = self.context.Queue(maxsize=max(2, count * 2))
        self.commands = [self.context.Queue(maxsize=1) for _ in range(count)]
        self.allowed = [self.context.Event() for _ in range(count)]
        self.children, self.ready_pids = [], {}
        self.thread = None
        self.metrics_lock = threading.Lock()
        self.active_workers, self.pending_tasks = 0, 0

    # === Method: usage ===
    # Exposes consistent scheduling counters to workspace responses.
    # Inputs: Coordinator-owned counters protected by a thread lock.
    def usage(self):
        with self.metrics_lock:
            return self.active_workers if self.running.is_set() and not self.stopped.is_set() else 0

    # === Method: report ===
    # Publishes active reservations without claiming hardware CPU utilization.
    # Inputs active/pending: Granted workers and queued task count.
    def report(self, active, pending):
        with self.metrics_lock:
            self.active_workers, self.pending_tasks = active, pending

    # === Method: close_queues ===
    # Releases command transports after completion or failed startup.
    # Inputs: IPC queues owned by this runtime.
    def close_queues(self):
        for commands in self.commands:
            commands.cancel_join_thread()
            commands.close()
        self.messages.close()
        self.messages.join_thread()


# === Method: active ===
# Finds a calculation owned by this API process.
# Input job_id: Persisted generation identifier.
def active(job_id):
    with _lock:
        return _jobs.get(job_id)


# === Method: discard ===
# Releases a reservation whose coordinator could not start.
# Input runtime: Reserved process controls from generation startup.
def discard(runtime):
    with _lock:
        _jobs.pop(runtime.job_id, None)
    runtime.close_queues()


# === Method: spawn ===
# Reserves process ownership before the caller commits its new job.
# Inputs job/snapshot/url/options/start: Job, frozen input, DB settings, launch flag.
def spawn(job, snapshot, url, options, start=True):
    runtime = Runtime(job.id, job.processes)
    runtime.thread = threading.Thread(target=coordinate, args=(runtime, snapshot, url, options),
                                     name=f"generation-{job.id}", daemon=True)
    with _lock:
        _jobs[job.id] = runtime
    try:
        if start:
            runtime.thread.start()
    except BaseException:
        discard(runtime)
        raise
    return runtime


# === Method: save_result ===
# Commits one complete schedule and its worker counter under the job lock.
# Inputs sessions/job_id/index/result: Independent sessions, job, worker, candidate.
def save_result(sessions, job_id, index, result):
    from sqlalchemy import func, select
    from models import Assignment, GenerationJob, GenerationWorker, Schedule, Shift
    with sessions.begin() as db:
        job = db.scalar(select(GenerationJob).where(GenerationJob.id == job_id).with_for_update())
        if job is None or job.status not in {"running", "paused"}:
            return None
        found = db.scalar(select(func.coalesce(func.sum(GenerationWorker.found), 0))
                          .where(GenerationWorker.job_id == job_id))
        if job.mode == "LIMIT" and found >= job.solution_limit:
            return found, False
        schedule = Schedule(period_month=job.period_month, job_id=job.id,
                            name=f"Varianta {found + 1}", status="draft", created_by=job.created_by)
        db.add(schedule)
        db.flush()
        keys = sorted(result)
        shifts = [Shift(schedule_id=schedule.id, shift_date=day, type=kind) for day, kind in keys]
        # - Flush all shifts together.
        db.add_all(shifts)
        db.flush()
        db.add_all([Assignment(shift_id=shift.id, employee_id=identifier, assigned_by=job.created_by)
                    for key, shift in zip(keys, shifts) for identifier in result[key]])
        selected = db.scalar(select(GenerationWorker).where(GenerationWorker.job_id == job_id,
                                                            GenerationWorker.worker_no == index + 1))
        selected.found += 1
    return found + 1, True


# === Method: solution_digest ===
# Stores a compact duplicate guard instead of retaining full schedules in memory.
# Input result: Complete candidate returned by a worker.
def solution_digest(result):
    digest = hashlib.sha256()
    for (day, kind), identifiers in sorted(result.items()):
        digest.update(f"{day.isoformat()}:{kind}:{','.join(map(str, sorted(identifiers)))};".encode("ascii"))
    return digest.digest()


# === Method: coordinate ===
# Redistributes disjoint work and adapts active reservations to any result target.
# Inputs runtime/snapshot/url/options: Owned controls, frozen inputs, independent DB settings.
def coordinate(runtime, snapshot, url, options):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from models import GenerationJob, GenerationWorker
    from security import _utc
    engine = None
    sessions = None
    busy, idle, seen = {}, set(), set()
    pending = deque([SearchFrame()])
    token, found, extra = 0, 0, 0
    failure, reason, final_status = False, None, "completed"
    worker_states = {}
    last_job_state = None

    # === Method: launch_until ===
    # Starts helpers only when current work can use more process capacity.
    # Input wanted: Desired pool size within the saved cap.
    def launch_until(wanted):
        while len(runtime.children) < min(runtime.count, wanted):
            index = len(runtime.children)
            child = runtime.context.Process(target=worker,
                args=(snapshot, index, runtime.running, runtime.stopped, runtime.allowed[index],
                      runtime.commands[index], runtime.messages),
                name=f"job-{runtime.job_id}-worker-{index + 1}", daemon=True)
            child.start()
            runtime.children.append(child)
            log.info("Job %s started worker %s pid=%s", runtime.job_id, index + 1, child.pid)

    # === Method: refill ===
    # Splits wide queued rank ranges so idle workers can steal useful work.
    # Input wanted: Number of tasks needed for current reservations.
    def refill(wanted):
        attempts = 0
        while pending and len(pending) < wanted and attempts < len(pending):
            frame = pending.popleft()
            parts = split_frame(rules, frame)
            if parts:
                pending.extendleft(reversed(parts))
                attempts = 0
            else:
                pending.append(frame)
                attempts += 1

    # === Method: rebalance ===
    # Gives remaining result slots to workers and parks surplus reservations.
    # Inputs cap/running: Current active budget and user-pause state.
    def rebalance(cap, running):
        nonlocal token
        if not running:
            runtime.report(0, len(pending))
            return
        # - Older reservations keep their progress.
        keep = set(list(busy)[:cap])
        for index in busy:
            if index in keep:
                runtime.allowed[index].set()
            else:
                runtime.allowed[index].clear()
        refill(max(0, cap - len(keep)))
        useful = len(keep) + min(len(pending), max(0, cap - len(keep)))
        if useful:
            launch_until(useful)
        while pending and idle and len(keep) < cap:
            index = min(idle)
            token += 1
            frame = pending.pop()
            runtime.allowed[index].set()
            runtime.commands[index].put((token, (frame,)))
            busy[index] = token
            idle.remove(index)
            keep.add(index)
        runtime.report(len(keep), len(pending))

    # === Method: sync_states ===
    # Writes only changed worker states, avoiding per-chunk database churn.
    # Inputs: Current reservations and persisted job state.
    def sync_states():
        wanted = {index: "running" if index in busy and runtime.allowed[index].is_set() else "queued"
                  for index in runtime.ready_pids}
        changed = {index: state for index, state in wanted.items() if worker_states.get(index) != state}
        if not changed:
            return
        with sessions.begin() as db:
            current = db.scalar(select(GenerationJob).where(GenerationJob.id == runtime.job_id).with_for_update())
            for row in db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == runtime.job_id)):
                index = row.worker_no - 1
                if index in changed:
                    state = changed[index]
                    if current.status == "paused" and state == "running":
                        state = "paused"
                    elif current.status not in {"running", "paused"}:
                        state = "stopped"
                    row.status = state
                    worker_states[index] = changed[index]

    try:
        engine = create_engine(url, execution_options=options, pool_pre_ping=True, hide_parameters=True)
        sessions = sessionmaker(engine)
        rules = Rules(snapshot)
        while True:
            with sessions() as db:
                job = db.get(GenerationJob, runtime.job_id)
                if job is None:
                    raise RuntimeError("Stored calculation disappeared.")
                elapsed = job.elapsed_ms / 1000
                if job.status == "running" and job.resumed_at:
                    elapsed += (datetime.now(UTC) - _utc(job.resumed_at)).total_seconds()
                if job.status == "stopped" or runtime.stopped.is_set():
                    reason, final_status = job.reason or "Výpočet zastaven uživatelem.", "stopped"
                    break
                if job.mode == "TIMEOUT" and elapsed >= job.timeout_seconds:
                    reason = "Dosažen časový limit; úplnost hledání není prokázána."
                    break
                remaining = max(0, job.solution_limit - found) if job.mode == "LIMIT" else runtime.count
                if job.mode == "LIMIT" and not remaining:
                    reason = "Dosažen požadovaný počet řešení."
                    break
                state = job.status
            if state != last_job_state:
                worker_states.clear()
                last_job_state = state
            if any(child.exitcode is not None for child in runtime.children):
                raise RuntimeError("Výpočetní proces neočekávaně skončil.")
            if not pending and not busy:
                reason = "Prohledány všechny možnosti." if found else "Prohledány všechny možnosti; zadání je nesplnitelné."
                break
            cap = min(runtime.count, remaining + extra)
            rebalance(cap, state == "running")
            sync_states()
            try:
                kind, index, lease, payload = runtime.messages.get(timeout=0.1)
            except queue.Empty:
                continue
            if kind == "error":
                raise RuntimeError(payload)
            if kind == "ready":
                if index in runtime.ready_pids or payload != runtime.children[index].pid:
                    raise RuntimeError("Invalid worker readiness message.")
                runtime.ready_pids[index] = payload
                idle.add(index)
                continue
            if kind != "batch" or busy.get(index) != lease or not isinstance(payload, SearchBatch):
                raise RuntimeError("Invalid or repeated search reservation.")
            busy.pop(index)
            idle.add(index)
            runtime.allowed[index].clear()
            if not all(isinstance(frame, SearchFrame) for frame in payload.frontier):
                raise RuntimeError("Invalid unfinished search task.")
            pending.extend(payload.frontier)
            if payload.result is None:
                if not payload.frontier:
                    # - Unsuccessful branches invite additional helpers.
                    extra = min(runtime.count - min(runtime.count, remaining), extra + 1)
                continue
            if not rules.valid(payload.result):
                raise RuntimeError("Proces vrátil neplatný výsledek.")
            signature = solution_digest(payload.result)
            if signature in seen:
                raise RuntimeError("Procesy vrátily duplicitní řešení.")
            saved = save_result(sessions, runtime.job_id, index, payload.result)
            if saved is None:
                reason, final_status = "Výpočet zastaven uživatelem.", "stopped"
                break
            found, stored = saved
            if stored:
                seen.add(signature)
                log.info("Job %s worker %s saved solution %s", runtime.job_id, index + 1, found)
            # - Release speculative helpers after progress.
            extra = 0
    except BaseException:
        log.exception("Job %s failed", runtime.job_id)
        failure, final_status = True, "failed"
        reason = "Výpočet selhal nebo byl neúplný; podrobnosti jsou v logu."
    finally:
        runtime.stopped.set()
        runtime.running.set()
        for allowed in runtime.allowed:
            allowed.set()
        runtime.report(0, len(pending))
        deadline = time.monotonic() + 3
        while any(p.is_alive() for p in runtime.children) and time.monotonic() < deadline:
            try:
                runtime.messages.get(timeout=0.1)
            except queue.Empty:
                pass
        for child in runtime.children:
            if child.is_alive():
                child.terminate()
            child.join(timeout=2)
            if child.is_alive():
                child.kill()
                child.join(timeout=2)
            child.close()
        try:
            if sessions is not None:
                with sessions.begin() as db:
                    job = db.scalar(select(GenerationJob).where(GenerationJob.id == runtime.job_id).with_for_update())
                    if job:
                        if job.resumed_at:
                            job.elapsed_ms += max(0, int((datetime.now(UTC) - _utc(job.resumed_at)).total_seconds() * 1000))
                        if job.status != "stopped":
                            job.status, job.reason = final_status, reason
                        job.finished_at, job.resumed_at = datetime.now(UTC), None
                        for row in db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == job.id)):
                            row.status = "failed" if failure else "stopped" if final_status == "stopped" else "completed"
        except BaseException:
            log.exception("Could not finalize job %s", runtime.job_id)
        runtime.close_queues()
        if engine is not None:
            engine.dispose()
        with _lock:
            _jobs.pop(runtime.job_id, None)
        log.info("Job %s finished status=%s reason=%s", runtime.job_id, final_status, reason)


# === Method: shutdown ===
# Stops all owned processes and waits for coordinator cleanup during app exit.
# Inputs: Registry of this API process.
def shutdown():
    with _lock:
        runtimes = list(_jobs.values())
    for runtime in runtimes:
        runtime.stopped.set()
        runtime.running.set()
    for runtime in runtimes:
        if runtime.thread.ident is not None:
            runtime.thread.join(timeout=12)
