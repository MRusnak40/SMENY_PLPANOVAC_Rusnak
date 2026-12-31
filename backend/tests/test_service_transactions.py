"""DESCRIPTION 9-10: opt-in real PostgreSQL service/transaction acceptance.

TEST_DATABASE_URL must point to a disposable PostgreSQL test database. Each test
creates and drops only its own randomly named schema. No application database,
demo adapter or mocked transaction is used. Services may still be unimplemented.
"""

import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import uuid4

os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema, DropSchema
from database import Base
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
from schemas import RequestCreate, SwapCreate, SwapRespond
from services import requests, swaps
from fixtures import settings


@unittest.skipUnless(
    os.getenv("TEST_DATABASE_URL"),
    "Requires an explicit disposable TEST_DATABASE_URL and implemented services.",
)
class ServiceTransactionTests(unittest.TestCase):
    def setUp(self):
        self.schema = "test_shift_" + uuid4().hex
        self.engine = create_engine(
            os.environ["TEST_DATABASE_URL"],
            execution_options={"schema_translate_map": {None: self.schema}},
            connect_args={
                "options": f"-csearch_path={self.schema} -clock_timeout=5000 -cstatement_timeout=10000"
            },
        )
        self.addCleanup(self.cleanup_schema)
        with self.engine.begin() as connection:
            connection.execute(CreateSchema(self.schema))
            Base.metadata.create_all(connection)
        self.sessions = sessionmaker(self.engine)
        # A past month makes the cutoff check independent of a frozen clock.
        last_month = date.today().replace(day=1) - timedelta(days=1)
        self.month = last_month.replace(day=1)
        now = datetime.now(UTC)
        with self.sessions.begin() as db:
            db.add_all(
                [
                    User(
                        id=i,
                        email=f"test{i}@example.com",
                        full_name=f"Test {i}",
                        password_hash="unused-test-hash",
                        role="manager" if i == 1 else "staff",
                        is_active=True,
                    )
                    for i in range(1, 5)
                ]
            )
            db.flush()
            db.add_all(
                [
                    Employee(user_id=i, profession="Doctor", profession_type="doctor")
                    for i in (2, 3, 4)
                ]
            )
            config = settings()
            config["nightTotal"] = 0
            config.pop("qualification")
            from schemas import SettingsPayload

            values = SettingsPayload.model_validate(config).model_dump(
                exclude={"qualification", "coverage_profiles", "limit_rules"}
            )
            db.add(Settings(id=1, **values))
            db.add(
                PlanningPeriod(
                    month=self.month,
                    cutoff_date=self.month - timedelta(days=7),
                    from_date=self.month,
                    to_date=self.month + timedelta(days=2),
                    is_selected=True,
                )
            )
            db.flush()
            db.add(
                Schedule(
                    id=1,
                    period_month=self.month,
                    name="Published test",
                    status="published",
                    created_by=1,
                    published_by=1,
                    created_at=now,
                    published_at=now,
                )
            )
            db.flush()
            for offset in range(3):
                db.add_all(
                    [
                        Shift(
                            id=offset * 2 + 1,
                            schedule_id=1,
                            shift_date=self.month + timedelta(days=offset),
                            type="day",
                        ),
                        Shift(
                            id=offset * 2 + 2,
                            schedule_id=1,
                            shift_date=self.month + timedelta(days=offset),
                            type="night",
                        ),
                    ]
                )
            db.flush()
            db.add_all(
                [
                    Assignment(
                        shift_id=offset * 2 + 1, employee_id=offset + 2, assigned_by=1
                    )
                    for offset in range(3)
                ]
            )

    def cleanup_schema(self):
        try:
            # The name is generated here and never read from configuration/user input.
            if not self.schema.startswith("test_shift_") or len(self.schema) != 43:
                raise RuntimeError("Unexpected test schema name.")
            with self.engine.begin() as connection:
                connection.execute(
                    DropSchema(self.schema, cascade=True, if_exists=True)
                )
        finally:
            self.engine.dispose()

    def invoke(self, function, *args):
        try:
            return function(*args)
        except NotImplementedError as error:
            self.skipTest(f"Business services pending: {error}")

    def assignments(self):
        with self.sessions() as db:
            rows = db.execute(select(Assignment.shift_id, Assignment.employee_id)).all()
            self.assertEqual(
                len(rows), 3, "An exchange must not duplicate/drop assignments."
            )
            return dict(rows)

    def offer(self):
        with self.sessions() as db:
            payload = SwapCreate.model_validate(
                dict(
                    offeredShiftId="1",
                    candidates=[
                        dict(employeeId="3", shiftId="3"),
                        dict(employeeId="4", shiftId="5"),
                    ],
                )
            )
            self.invoke(swaps.create_swap, db, payload, db.get(User, 2))
            return db.scalar(select(Swap.id))

    def test_staff_cannot_change_requests_after_cutoff(self):
        with self.sessions() as db:
            data = RequestCreate.model_validate(
                {"type": "Dovolená", "employeeId": "2", "from": self.month, "to": self.month}
            )
            with self.assertRaises(HTTPException) as rejected:
                self.invoke(requests.create_request, db, data, db.get(User, 2))
            self.assertEqual(rejected.exception.status_code, 403)
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(func.count()).select_from(EmployeeRequest)), 0
            )

    def test_manager_can_correct_requests_after_cutoff(self):
        with self.sessions() as db:
            data = RequestCreate.model_validate(
                {
                    "type": "Dovolená",
                    "employeeId": "2",
                    "status": "recorded",
                    "from": self.month,
                    "to": self.month,
                }
            )
            self.invoke(requests.create_request, db, data, db.get(User, 1))
        with self.sessions() as db:
            row = db.scalar(select(EmployeeRequest))
            self.assertEqual((row.employee_id, row.status), (2, "recorded"))

    def test_exchange_after_cutoff_is_atomic_and_cannot_be_accepted_twice(self):
        offer = self.offer()
        with self.sessions() as db:
            self.invoke(
                swaps.respond_swap,
                db,
                offer,
                SwapRespond(action="accept"),
                db.get(User, 3),
            )
        self.assertEqual(self.assignments(), {1: 3, 3: 2, 5: 4})
        with self.sessions() as db, self.assertRaises(HTTPException):
            self.invoke(
                swaps.respond_swap,
                db,
                offer,
                SwapRespond(action="accept"),
                db.get(User, 4),
            )
        self.assertEqual(self.assignments(), {1: 3, 3: 2, 5: 4})

    def test_changed_availability_rejects_exchange_without_partial_assignment(self):
        offer = self.offer()
        with self.sessions.begin() as db:
            db.add(
                EmployeeRequest(
                    employee_id=3,
                    kind="unavailable",
                    from_date=self.month,
                    to_date=self.month,
                    shift_type="both",
                    status="approved",
                    recurring=False,
                    recurring_days=[],
                )
            )
        before = self.assignments()
        with self.sessions() as db, self.assertRaises(HTTPException):
            self.invoke(
                swaps.respond_swap,
                db,
                offer,
                SwapRespond(action="accept"),
                db.get(User, 3),
            )
        self.assertEqual(self.assignments(), before)

    def test_concurrent_recipients_cannot_both_win_the_exchange(self):
        offer = self.offer()
        barrier = Barrier(2)

        def accept(identifier):
            with self.sessions() as db:
                actor = db.get(User, identifier)
                barrier.wait(timeout=10)
                try:
                    self.invoke(
                        swaps.respond_swap,
                        db,
                        offer,
                        SwapRespond(action="accept"),
                        actor,
                    )
                    return True
                except HTTPException:
                    return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(accept, (3, 4)))
        self.assertEqual(results.count(True), 1)
        self.assertIn(self.assignments(), ({1: 3, 3: 2, 5: 4}, {1: 4, 3: 3, 5: 2}))
