"""DESCRIPTION 9-10: opt-in real PostgreSQL service/transaction acceptance.

TEST_DATABASE_URL must point to a disposable PostgreSQL test database. Each test
creates and drops only its own randomly named schema. No application database,
demo adapter or mocked transaction is used. Services may still be unimplemented.
"""
# - Inputs: Artificial values from tests.
# - self: Test instance created by unittest.
# - fixtures: Shared data from fixtures.py.
# - patch: Temporary method or value replacement.
# - Assertions: Actual value, then expected value.

# - Operating system and environment helpers.
import os
# - Python import path helpers.
import sys
# - Python test framework and replacements.
import unittest
# - Concurrent test thread helpers.
from concurrent.futures import ThreadPoolExecutor
# - Calendar dates, timestamps, and durations.
from datetime import UTC, date, datetime, timedelta
# - Filesystem path objects.
from pathlib import Path
# - Thread locks and synchronization.
from threading import Barrier
# - Unique test schema name helpers.
from uuid import uuid4

# - Set isolated test database configuration.
os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
# - Make backend modules importable here.
# - Read and validate URL identifier.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# - HTTP framework and dependency helpers.
from fastapi import HTTPException
# - Database models, sessions, and queries.
from sqlalchemy import create_engine, func, select
# - Database models, sessions, and queries.
from sqlalchemy.orm import sessionmaker
# - Database models, sessions, and queries.
from sqlalchemy.schema import CreateSchema, DropSchema
# - Project database connection and sessions.
from database import Base
# - Project database table classes.
from models import (
    Assignment,
    Employee,
    EmployeeRequest,
    PlanningPeriod,
    Schedule,
    Settings,
    Shift,
    Swap,
    User,
)
# - Project input and response schemas.
from schemas import RequestCreate, SwapCreate, SwapRespond
# - Project business operation methods.
from services import requests, swaps
# - Artificial data from tests/fixtures.py.
from fixtures import settings


# === Class: ServiceTransactionTests ===
# Groups tests that Python unittest discovers and runs.
@unittest.skipUnless(
    os.getenv("TEST_DATABASE_URL"),
    "Requires an explicit disposable TEST_DATABASE_URL and implemented services.",
)
class ServiceTransactionTests(unittest.TestCase):
    # === Method: setUp ===
    # Prepares fresh test data before unittest runs each test method.
    # Input self: Test instance created by unittest.
    def setUp(self):
        # - Random schema for this test.
        self.schema = "test_shift_" + uuid4().hex
        # - Database connection manager.
        self.engine = create_engine(
            os.environ["TEST_DATABASE_URL"],
            # - execution_options: SQLAlchemy execution settings.
            execution_options={"schema_translate_map": {None: self.schema}},
            # - connect_args: Database driver connection options.
            connect_args={
                "options": f"-csearch_path={self.schema} -clock_timeout=5000 -cstatement_timeout=10000"
            },
        )
        # - Register automatic unittest resource cleanup.
        self.addCleanup(self.cleanup_schema)
        # - Commit together; rollback on error.
        with self.engine.begin() as connection:
            # - Run the prepared SQL statement.
            connection.execute(CreateSchema(self.schema))
            # - Create missing model tables.
            Base.metadata.create_all(connection)
        # - Factory for database sessions.
        self.sessions = sessionmaker(self.engine)
        # A past month makes the cutoff check independent of a frozen clock.
        # - Past month for cutoff testing.
        last_month = date.today().replace(day=1) - timedelta(days=1)
        # - Selected planning month start.
        self.month = last_month.replace(day=1)
        # - Current time for expiry checks.
        now = datetime.now(UTC)
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Queue several records for saving.
            db.add_all(
                # - Comprehension: Build collection using loop.
                [
                    User(
                        # - id: Record identifier.
                        id=i,
                        # - email: Account email address.
                        email=f"test{i}@example.com",
                        # - full_name: Account full name.
                        full_name=f"Test {i}",
                        # - password_hash: Stored password hash.
                        password_hash="unused-test-hash",
                        # - role: Account permission role.
                        role="manager" if i == 1 else "staff",
                        # - is_active=True: Account activation flag.
                        is_active=True,
                    )
                    for i in range(1, 5)
                ]
            )
            # - Send inserts; keep transaction open.
            db.flush()
            # - Queue several records for saving.
            db.add_all(
                # - Comprehension: Build collection using loop.
                [
                    # - user_id: Linked account identifier.
                    # - profession='Doctor': Displayed profession name.
                    # - profession_type='doctor': Doctor or nurse category.
                    Employee(user_id=i, profession="Doctor", profession_type="doctor")
                    for i in (2, 3, 4)
                ]
            )
            # - Application or test configuration.
            config = settings()
            # - Required night shift staffing.
            config["nightTotal"] = 0
            config.pop("qualification")
            # - Project input and response schemas.
            from schemas import SettingsPayload

            # - Values prepared for storage.
            # - model_dump(): Convert model to Python dictionary.
            values = SettingsPayload.model_validate(config).model_dump(
                exclude={"qualification", "coverage_profiles", "limit_rules"}
            )
            # - Queue record for database saving.
            # - id=1: Record identifier.
            # - **: Pass dictionary as named arguments.
            db.add(Settings(id=1, **values))
            # - Queue record for database saving.
            db.add(
                PlanningPeriod(
                    # - month: Planning month key.
                    month=self.month,
                    # - cutoff_date: Last staff request date.
                    cutoff_date=self.month - timedelta(days=7),
                    # - from_date: Inclusive range start date.
                    from_date=self.month,
                    # - to_date: Inclusive range end date.
                    to_date=self.month + timedelta(days=2),
                    # - is_selected=True: Currently selected planning period.
                    is_selected=True,
                )
            )
            # - Send inserts; keep transaction open.
            db.flush()
            # - Queue record for database saving.
            db.add(
                Schedule(
                    # - id=1: Record identifier.
                    id=1,
                    # - period_month: Linked planning month.
                    period_month=self.month,
                    # - name='Published test': Display name.
                    name="Published test",
                    # - status='published': Current record state.
                    status="published",
                    # - created_by=1: Creating account identifier.
                    created_by=1,
                    # - published_by=1: Publishing manager identifier.
                    published_by=1,
                    # - created_at: Record creation time.
                    created_at=now,
                    # - published_at: Schedule publication time.
                    published_at=now,
                )
            )
            # - Send inserts; keep transaction open.
            db.flush()
            # - Process each item or condition.
            for offset in range(3):
                # - Queue several records for saving.
                db.add_all(
                    [
                        Shift(
                            # - id: Record identifier.
                            id=offset * 2 + 1,
                            # - schedule_id=1: Parent schedule identifier.
                            schedule_id=1,
                            # - shift_date: Calendar date of shift.
                            shift_date=self.month + timedelta(days=offset),
                            type="day",
                        ),
                        Shift(
                            # - id: Record identifier.
                            id=offset * 2 + 2,
                            # - schedule_id=1: Parent schedule identifier.
                            schedule_id=1,
                            # - shift_date: Calendar date of shift.
                            shift_date=self.month + timedelta(days=offset),
                            type="night",
                        ),
                    ]
                )
            # - Send inserts; keep transaction open.
            db.flush()
            # - Queue several records for saving.
            db.add_all(
                # - Comprehension: Build collection using loop.
                [
                    Assignment(
                        # - shift_id: Related shift identifier.
                        # - employee_id: Employee account identifier.
                        # - assigned_by=1: Assigning account identifier.
                        shift_id=offset * 2 + 1, employee_id=offset + 2, assigned_by=1
                    )
                    for offset in range(3)
                ]
            )

    # === Method: cleanup_schema ===
    # Deletes only the generated test schema and closes its database engine.
    # Input self: Test instance created by unittest.
    def cleanup_schema(self):
        # - Handle expected operation failures.
        try:
            # The name is generated here and never read from configuration/user input.
            # - Check count, size, or uniqueness.
            if not self.schema.startswith("test_shift_") or len(self.schema) != 43:
                raise RuntimeError("Unexpected test schema name.")
            # - Commit together; rollback on error.
            with self.engine.begin() as connection:
                # - Run the prepared SQL statement.
                connection.execute(
                    # - cascade=True: Delete dependent schema objects.
                    # - if_exists=True: Ignore an already missing schema.
                    DropSchema(self.schema, cascade=True, if_exists=True)
                )
        finally:
            # - Release database engine connections.
            self.engine.dispose()

    # === Method: invoke ===
    # Calls a service and skips the test only when the service is unfinished.
    # Input self: Test instance created by unittest.
    # Input function: Service method supplied by test.
    # Input args: Extra positional arguments from caller.
    def invoke(self, function, *args):
        # - Handle expected operation failures.
        try:
            # - Return the computed result.
            return function(*args)
        # - Handle unfinished service implementation.
        except NotImplementedError as error:
            self.skipTest(f"Business services pending: {error}")

    # === Method: assignments ===
    # Reads the current shift assignments and checks that no rows were lost.
    # Input self: Test instance created by unittest.
    def assignments(self):
        # - Open session from session factory.
        with self.sessions() as db:
            # - Rows returned by database.
            rows = db.execute(select(Assignment.shift_id, Assignment.employee_id)).all()
            # - Compare actual and expected values.
            self.assertEqual(
                len(rows), 3, "An exchange must not duplicate/drop assignments."
            )
            # - Return the computed result.
            return dict(rows)

    # === Method: offer ===
    # Creates a test exchange from employee 2 to employees 3 and 4.
    # Input self: Test instance created by unittest.
    def offer(self):
        # - Open session from session factory.
        with self.sessions() as db:
            # - Validate input using Pydantic schema.
            payload = SwapCreate.model_validate(
                dict(
                    # - offeredShiftId='1': Sender offered shift identifier.
                    offeredShiftId="1",
                    # - candidates: Recipient and target shift pairs.
                    candidates=[
                        # - employeeId='3': Employee account identifier.
                        # - shiftId='3': Related shift identifier.
                        dict(employeeId="3", shiftId="3"),
                        # - employeeId='4': Employee account identifier.
                        # - shiftId='5': Related shift identifier.
                        dict(employeeId="4", shiftId="5"),
                    ],
                )
            )
            self.invoke(swaps.create_swap, db, payload, db.get(User, 2))
            # - Return the computed result.
            # - scalar(): Read one scalar query result.
            return db.scalar(select(Swap.id))

    # === Method: test_staff_cannot_change_requests_after_cutoff ===
    # Checks this behavior: staff cannot change requests after cutoff.
    # Input self: Test instance created by unittest.
    def test_staff_cannot_change_requests_after_cutoff(self):
        # - Open session from session factory.
        with self.sessions() as db:
            # - Input or response data.
            data = RequestCreate.model_validate(
                {"type": "Dovolená", "employeeId": "2", "from": self.month, "to": self.month}
            )
            # - Expect and capture this exception.
            with self.assertRaises(HTTPException) as rejected:
                self.invoke(requests.create_request, db, data, db.get(User, 2))
            # - Compare actual and expected values.
            self.assertEqual(rejected.exception.status_code, 403)
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(EmployeeRequest)), 0
            )

    # === Method: test_manager_can_correct_requests_after_cutoff ===
    # Checks this behavior: manager can correct requests after cutoff.
    # Input self: Test instance created by unittest.
    def test_manager_can_correct_requests_after_cutoff(self):
        # - Open session from session factory.
        with self.sessions() as db:
            # - Input or response data.
            data = RequestCreate.model_validate(
                {
                    "type": "Dovolená",
                    # - employeeId: Employee account identifier.
                    "employeeId": "2",
                    # - status: Current record state.
                    "status": "recorded",
                    # - from: Inclusive range start date.
                    "from": self.month,
                    # - to: Inclusive range end date.
                    "to": self.month,
                }
            )
            self.invoke(requests.create_request, db, data, db.get(User, 1))
        # - Open session from session factory.
        with self.sessions() as db:
            # - Selected database record.
            # - scalar(): Read one scalar query result.
            row = db.scalar(select(EmployeeRequest))
            # - Compare actual and expected values.
            self.assertEqual((row.employee_id, row.status), (2, "recorded"))

    # === Method: test_exchange_after_cutoff_is_atomic_and_cannot_be_accepted_twice ===
    # Checks this behavior: exchange after cutoff is atomic and cannot be accepted twice.
    # Input self: Test instance created by unittest.
    def test_exchange_after_cutoff_is_atomic_and_cannot_be_accepted_twice(self):
        # - Exchange created by test helper.
        offer = self.offer()
        # - Open session from session factory.
        with self.sessions() as db:
            self.invoke(
                swaps.respond_swap,
                db,
                offer,
                # - action='accept': Requested control or exchange action.
                SwapRespond(action="accept"),
                db.get(User, 3),
            )
        # - Compare actual and expected values.
        self.assertEqual(self.assignments(), {1: 3, 3: 2, 5: 4})
        # - Expect and capture this exception.
        with self.sessions() as db, self.assertRaises(HTTPException):
            self.invoke(
                swaps.respond_swap,
                db,
                offer,
                # - action='accept': Requested control or exchange action.
                SwapRespond(action="accept"),
                db.get(User, 4),
            )
        # - Compare actual and expected values.
        self.assertEqual(self.assignments(), {1: 3, 3: 2, 5: 4})

    # === Method: test_changed_availability_rejects_exchange_without_partial_assignment ===
    # Checks this behavior: changed availability rejects exchange without partial assignment.
    # Input self: Test instance created by unittest.
    def test_changed_availability_rejects_exchange_without_partial_assignment(self):
        # - Exchange created by test helper.
        offer = self.offer()
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Queue record for database saving.
            db.add(
                EmployeeRequest(
                    # - employee_id=3: Employee account identifier.
                    employee_id=3,
                    # - kind='unavailable': Stored request category.
                    kind="unavailable",
                    # - from_date: Inclusive range start date.
                    from_date=self.month,
                    # - to_date: Inclusive range end date.
                    to_date=self.month,
                    # - shift_type='both': Day, night, or both.
                    shift_type="both",
                    # - status='approved': Current record state.
                    status="approved",
                    # - recurring=False: Repeat request by weekday.
                    recurring=False,
                    # - recurring_days: Repeated weekdays, Monday is zero.
                    recurring_days=[],
                )
            )
        # - Assignments saved before attempted exchange.
        before = self.assignments()
        # - Expect and capture this exception.
        with self.sessions() as db, self.assertRaises(HTTPException):
            self.invoke(
                swaps.respond_swap,
                db,
                offer,
                # - action='accept': Requested control or exchange action.
                SwapRespond(action="accept"),
                db.get(User, 3),
            )
        # - Compare actual and expected values.
        self.assertEqual(self.assignments(), before)

    # === Method: test_concurrent_recipients_cannot_both_win_the_exchange ===
    # Checks this behavior: concurrent recipients cannot both win the exchange.
    # Input self: Test instance created by unittest.
    def test_concurrent_recipients_cannot_both_win_the_exchange(self):
        # - Exchange created by test helper.
        offer = self.offer()
        # - Two-thread synchronization point.
        barrier = Barrier(2)

        # === Method: accept ===
        # Waits for the other test thread and tries to accept the same exchange.
        # Input identifier: ID supplied by calling test.
        def accept(identifier):
            # - Open session from session factory.
            with self.sessions() as db:
                actor = db.get(User, identifier)
                # - Wait for both test threads.
                # - timeout=10: Generation time limit.
                barrier.wait(timeout=10)
                # - Handle expected operation failures.
                try:
                    self.invoke(
                        swaps.respond_swap,
                        db,
                        offer,
                        # - action='accept': Requested control or exchange action.
                        SwapRespond(action="accept"),
                        actor,
                    )
                    # - Return this fixed result.
                    return True
                # - Handle rejected HTTP operation.
                except HTTPException:
                    # - Return this fixed result.
                    return False

        # - Run independent test threads together.
        # - max_workers=2: Maximum concurrent test threads.
        with ThreadPoolExecutor(max_workers=2) as pool:
            # - Collected solver or thread results.
            results = list(pool.map(accept, (3, 4)))
        # - Compare actual and expected values.
        self.assertEqual(results.count(True), 1)
        # - Require expected item or text.
        self.assertIn(self.assignments(), ({1: 3, 3: 2, 5: 4}, {1: 4, 3: 3, 5: 2}))
