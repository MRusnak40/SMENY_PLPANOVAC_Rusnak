"""Real PostgreSQL CRUD and spawned-worker integration checks."""

import os
import time
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from datetime import timedelta

from sqlalchemy import func, select, text

import test_service_transactions as transactions
from fixtures import settings
from models import GenerationJob, GenerationWorker, Schedule, User
from schemas import EmployeeCreate, EmployeePatch, GenerationControl, GenerationStart, SettingsPayload
from services import data, employees, generation, processes, settings as settings_service, workspace


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Requires an explicit disposable TEST_DATABASE_URL.")
class BusinessIntegrationTests(unittest.TestCase):
    # - Reuse isolated PostgreSQL schema setup.
    cleanup_schema = transactions.ServiceTransactionTests.cleanup_schema

    # === Method: setUp ===
    # Creates an isolated schema and registers process cleanup before schema removal.
    # Input self: Test instance from unittest.
    def setUp(self):
        transactions.ServiceTransactionTests.setUp(self)
        self.addCleanup(processes.shutdown)
        # - Explicit fixture IDs bypass PostgreSQL sequences.
        from database import Base
        # - Commit together; rollback on failure.
        with self.sessions.begin() as db:
            for name in ("users", "shifts", "schedules", "assignments"):
                table = Base.metadata.tables[name]
                # - Next unused sequence value.
                following = (db.scalar(select(func.max(table.c.id))) or 0) + 1
                # - Execute prepared SQL statement.
                db.execute(text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :following, false)"),
                           dict(table=f"{self.schema}.{name}", following=following))

    # === Method: start ===
    # Starts a real generation job using this test's PostgreSQL schema.
    # Inputs mode/days/extra: Requested mode, date count, mode options.
    def start(self, mode="UNLIMITED", days=3, **extra):
        # - Release resource after this block.
        with self.sessions() as db:
            # - Check date or interval conditions.
            if days != 3:
                # - Use a fresh month for longer runs.
                from models import PlanningPeriod
                # - Selected database planning period.
                period = db.get(PlanningPeriod, self.month)
                period.to_date = self.month + timedelta(days=days - 1)
                # - Commit all related changes together.
                db.commit()
            payload = GenerationStart(month=self.month.strftime("%Y-%m"), from_date=self.month,
                to_date=self.month + timedelta(days=days - 1), processes=2, mode=mode, **extra)
            # - Return the prepared result.
            return generation.start_generation(db, payload, db.get(User, 1))

    # === Method: wait ===
    # Waits for real coordinator completion with a bounded test deadline.
    # Inputs job_id/seconds: Persisted job ID and maximum wait.
    def wait(self, job_id, seconds=20, allow_failure=False):
        # - Maximum allowed wait deadline.
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            # - Release resource after this block.
            with self.sessions() as db:
                # - Persisted generation job.
                job = db.get(GenerationJob, int(job_id))
                # - Check whether data is missing.
                if job.status in {"completed", "stopped", "failed"} and processes.active(job.id) is None:
                    # - Prepared output for caller.
                    result = data.job_dto(db, job)
                    if not allow_failure:
                        # - Check the expected test outcome.
                        self.assertNotEqual(job.status, "failed", result.reason)
                    # - Return the prepared result.
                    return result
            # - Wait briefly before the next check.
            time.sleep(0.05)
        self.fail("Calculation did not finish before the test deadline.")

    # === Method: test_employee_configuration_and_workspace_roundtrip ===
    # Verifies actual employee writes, advanced rules, and staff privacy.
    # Input self: Test instance from unittest.
    def test_employee_configuration_and_workspace_roundtrip(self):
        # - Release resource after this block.
        with self.sessions() as db:
            actor = db.get(User, 1)
            created = employees.create_employee(db, EmployeeCreate(
                name="New Staff", email="new@example.com", password="password-123",
                profession="Doctor", profession_type="doctor", qualifications=["ICU"],
                blocked_ids=["2"], required_ids=["3"],
                limit_rules=[dict(scope="week", minDay=1)],
                cooperation_rules=[dict(relationType="required", colleagueIds=["3"])],
            ), actor)
            # - Check the expected test outcome.
            self.assertEqual(created.qualifications, ["ICU"])
            changed = employees.update_employee(db, int(created.id), EmployeePatch(min_shifts=0, max_hours=0), actor)
            # - Check the expected test outcome.
            self.assertEqual(changed.max_hours, 0)
            # - Check the expected test outcome.
            self.assertEqual(changed.limit_rules[0].min_day, 1)
            # - Saved application configuration.
            config = SettingsPayload.model_validate({**settings(), "limitRules": [dict(scope="week")]})
            settings_service.save_settings(db, config, actor)
            loaded = workspace.get_workspace(db, actor)
            # - Check the expected test outcome.
            self.assertEqual(len(loaded.employees), 4)
            # - Check the expected test outcome.
            self.assertEqual(len(loaded.settings.limit_rules), 1)
            staff = workspace.get_workspace(db, db.get(User, 2))
            # - Check the expected test outcome.
            self.assertIsNone(staff.settings)
            # - Check the expected test outcome.
            self.assertNotIn("email", staff.employees[0].model_dump())

    # === Method: test_two_real_processes_enumerate_all_solutions ===
    # Verifies different live worker PIDs and all 27 distinct three-day schedules.
    # Input self: Test instance from unittest.
    def test_two_real_processes_enumerate_all_solutions(self):
        # - Prepared output for caller.
        result = self.start()
        # - Owned process controls and handles.
        runtime = processes.active(int(result.id))
        completed = self.wait(result.id)
        # - Check the expected test outcome.
        self.assertEqual(len(set(runtime.ready_pids.values())), 2)
        # - Check the expected test outcome.
        self.assertNotIn(os.getpid(), runtime.ready_pids.values())
        # - Check the expected test outcome.
        self.assertEqual(completed.found, 27)
        # - Check the expected test outcome.
        self.assertEqual(len(completed.workers), 2)
        # - Check the expected test outcome.
        self.assertTrue(all(w.found > 0 for w in completed.workers))
        # - Release resource after this block.
        with self.sessions() as db:
            # - Check the expected test outcome.
            self.assertEqual(db.scalar(select(func.count()).select_from(Schedule).where(Schedule.job_id == int(result.id))), 27)

    # === Method: test_limit_counts_committed_solutions ===
    # Checks that LIMIT 1 saves exactly one complete schedule with two processes.
    # Input self: Test instance from unittest.
    def test_limit_counts_committed_solutions(self):
        # - Prepared output for caller.
        result = self.wait(self.start("LIMIT", limit=1).id)
        # - Check the expected test outcome.
        self.assertEqual(result.found, 1)

    # === Method: test_pause_resume_preserves_snapshot_and_stop_joins_processes ===
    # Checks real pause/resume state, immutable input, and complete process shutdown.
    # Input self: Test instance from unittest.
    def test_pause_resume_preserves_snapshot_and_stop_joins_processes(self):
        started = self.start(days=14)
        # - Release resource after this block.
        with self.sessions() as db:
            actor = db.get(User, 1)
            # - Immutable input snapshot for workers.
            frozen = db.get(GenerationJob, int(started.id)).input_snapshot
            generation.control_generation(db, GenerationControl(action="pause"), actor)
        # - Owned process controls and handles.
        runtime = processes.active(int(started.id))
        # - Check the expected test outcome.
        self.assertFalse(runtime.running.is_set())
        # - Wait briefly before the next check.
        time.sleep(0.25)
        # - Release resource after this block.
        with self.sessions() as db:
            # - Check the expected test outcome.
            self.assertEqual(db.get(GenerationJob, int(started.id)).status, "paused")
            generation.control_generation(db, GenerationControl(action="resume"), db.get(User, 1))
            # - Check the expected test outcome.
            self.assertEqual(db.get(GenerationJob, int(started.id)).input_snapshot, frozen)
            generation.control_generation(db, GenerationControl(action="stop"), db.get(User, 1))
        # - Check the expected test outcome.
        self.assertEqual(self.wait(started.id).status, "stopped")
        # - Check the expected test outcome.
        self.assertFalse(runtime.thread.is_alive())

    # === Method: test_timeout_is_not_reported_as_unsatisfiable ===
    # Checks that a time-limited unfinished search has an explicit timeout reason.
    # Input self: Test instance from unittest.
    def test_timeout_is_not_reported_as_unsatisfiable(self):
        # - Prepared output for caller.
        result = self.wait(self.start("TIMEOUT", days=14, timeout=1).id)
        # - Check the expected test outcome.
        self.assertIn("časový limit", result.reason)
        # - Check the expected test outcome.
        self.assertNotIn("nesplnitelné", result.reason)

    # === Method: test_worker_failure_is_reported_and_other_processes_stop ===
    # Checks actual worker termination, error state, and coordinated child cleanup.
    # Input self: Test instance from unittest.
    def test_worker_failure_is_reported_and_other_processes_stop(self):
        started = self.start(days=14)
        # - Owned process controls and handles.
        runtime = processes.active(int(started.id))
        # - Maximum allowed wait deadline.
        deadline = time.monotonic() + 10
        while len(runtime.ready_pids) < 2 and time.monotonic() < deadline:
            # - Wait briefly before the next check.
            time.sleep(0.02)
        # - Check the expected test outcome.
        self.assertEqual(len(runtime.ready_pids), 2)
        # - Release resource after this block.
        with self.assertLogs("services.processes", level="ERROR"):
            # - Terminate the remaining child process.
            runtime.children[0].terminate()
            # - Prepared output for caller.
            result = self.wait(started.id, allow_failure=True)
        # - Check the expected test outcome.
        self.assertEqual(result.status, "failed")
        # - Check the expected test outcome.
        self.assertFalse(runtime.thread.is_alive())

    # === Method: test_launch_failure_releases_reserved_runtime ===
    # Checks that a failed thread launch leaves neither a running job nor registry entry.
    # Input self: Test instance from unittest.
    def test_launch_failure_releases_reserved_runtime(self):
        # - Release resource after this block.
        with self.assertLogs("services.generation", level="ERROR"):
            # - Release resource after this block.
            with patch.object(processes.threading.Thread, "start", side_effect=RuntimeError("test launch failure")):
                # - Release resource after this block.
                with self.assertRaises(HTTPException) as error:
                    # - Start this process or thread.
                    self.start("LIMIT", limit=1)
        # - Check the expected test outcome.
        self.assertEqual(error.exception.status_code, 503)
        # - Release resource after this block.
        with self.sessions() as db:
            # - Persisted generation job.
            job = db.scalar(select(GenerationJob))
            # - Check the expected test outcome.
            self.assertEqual(job.status, "failed")
            # - Check the expected test outcome.
            self.assertIsNone(processes.active(job.id))

    # === Method: test_limit_above_solution_count_finishes_after_exhaustion ===
    # Checks that fewer existing solutions do not leave LIMIT mode running forever.
    # Input self: Test instance from unittest.
    def test_limit_above_solution_count_finishes_after_exhaustion(self):
        # - Prepared output for caller.
        result = self.wait(self.start("LIMIT", limit=100).id)
        # - Check the expected test outcome.
        self.assertEqual(result.found, 27)
        # - Check the expected test outcome.
        self.assertIn("všechny možnosti", result.reason)

    # === Method: test_real_http_workspace_and_employee_creation ===
    # Exercises authentication, real service writes, and workspace loading without service mocks.
    # Input self: Test instance from unittest.
    def test_real_http_workspace_and_employee_creation(self):
        from config import ApiConfig
        from database import get_db
        from fastapi.testclient import TestClient
        from main import create_app
        from security import hash_password
        # - Commit together; rollback on failure.
        with self.sessions.begin() as db:
            db.get(User, 1).password_hash = hash_password("test-password-123")
        app = create_app(ApiConfig(cookie_secure=True, allowed_origins=("https://testserver",)))
        # === Method: database ===
        # Supplies this test's isolated real PostgreSQL session to FastAPI.
        # Inputs: Session factory from test setup.
        def database():
            # - Release resource after this block.
            with self.sessions() as db:
                # - Yield one complete valid schedule.
                yield db
        app.dependency_overrides[get_db] = database
        # - Release resource after this block.
        with TestClient(app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
            login = client.post("/api/auth/login", json={"email": "test1@example.com", "password": "test-password-123"})
            # - Check the expected test outcome.
            self.assertEqual(login.status_code, 200, login.text)
            loaded = client.get("/api/workspace")
            # - Check the expected test outcome.
            self.assertEqual(loaded.status_code, 200, loaded.text)
            # - Check the expected test outcome.
            self.assertEqual(len(loaded.json()["employees"]), 3)
            token = client.cookies.get(app.state.config.csrf_cookie)
            created = client.post("/api/employees", headers={"X-CSRF-Token": token}, json=dict(
                name="HTTP Staff", email="http@example.com", password="new-password-123",
                profession="Doctor", professionType="doctor"))
            # - Check the expected test outcome.
            self.assertEqual(created.status_code, 201, created.text)
            # - Check the expected test outcome.
            self.assertNotIn("password", created.text)
            # - Check the expected test outcome.
            self.assertEqual(len(client.get("/api/workspace").json()["employees"]), 4)
