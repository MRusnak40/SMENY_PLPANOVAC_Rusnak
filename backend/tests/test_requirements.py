"""Executable input/configuration checks for DESCRIPTION sections 2, 4, 6, 9, 13."""

import sys
import os
import unittest
import logging
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from database import Base
from init_db import schema_sql
from planning_schemas import CooperationRuleInput, CoverageProfileInput, LimitRuleInput
from schemas import (
    EmployeeCreate,
    EmployeePatch,
    GenerationStart,
    PlanningInput,
    RequestCreate,
    RequestPatch,
    SettingsPayload,
    ShiftUpdate,
    SwapCreate,
)
import create_manager
import migrate_db
import logging_config
from fixtures import settings
from models import (
    User,
    Employee,
    Qualification,
    CoverageProfile,
    LimitRule,
    CooperationRule,
    CooperationMember,
)


class RequirementsTests(unittest.TestCase):
    def test_staffing_has_four_independent_profiles(self):
        profiles = [
            dict(
                dayKind=d,
                shiftType=s,
                total=2 if d == "weekdays" else 1,
                doctors=1,
                nurses=0,
            )
            for d in ("weekdays", "weekends")
            for s in ("day", "night")
        ]
        parsed = SettingsPayload.model_validate(
            {**settings(), "coverageProfiles": profiles}
        )
        self.assertEqual([p.total for p in parsed.coverage_profiles], [2, 2, 1, 1])
        for invalid in (profiles[:3], [profiles[0]] * 4):
            with self.assertRaises(ValidationError):
                SettingsPayload.model_validate(
                    {**settings(), "coverageProfiles": invalid}
                )

    def test_staffing_rejects_impossible_profession_and_qualification_counts(self):
        for changes in (
            dict(doctors=2, nurses=1),
            dict(qualificationCount=3, qualification="ICU"),
            dict(qualificationCount=1),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                CoverageProfileInput.model_validate(
                    {
                        "dayKind": "weekends",
                        "shiftType": "night",
                        "total": 2,
                        "doctors": 0,
                        "nurses": 0,
                        **changes,
                    }
                )

    def test_week_and_period_limits_coexist(self):
        data = SettingsPayload.model_validate(
            {
                **settings(),
                "limitRules": [
                    dict(scope="week", minDay=1, maxTotal=4),
                    dict(scope="period", minTotal=10, maxTotal=20),
                ],
            }
        )
        self.assertEqual([r.scope for r in data.limit_rules], ["week", "period"])

    def test_weekly_limits_and_disabled_rules(self):
        self.assertIsNone(LimitRuleInput(scope="week").max_total)
        for changes in (
            dict(maxDay=8),
            dict(maxTotal=15),
            dict(maxHours=169),
            dict(minDay=3, maxDay=2),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                LimitRuleInput.model_validate(dict(scope="week", **changes))

    def test_enabled_rest_requires_twelve_hours(self):
        for hours in (None, 0, 11.5):
            with self.subTest(hours=hours), self.assertRaises(ValidationError):
                LimitRuleInput(scope="week", rest_enabled=True, rest_hours=hours)
        self.assertEqual(
            LimitRuleInput(scope="week", rest_enabled=True, rest_hours=12).rest_hours,
            12,
        )
        self.assertFalse(
            LimitRuleInput(scope="week", rest_enabled=False, rest_hours=0).rest_enabled
        )

    def test_dated_limits_reject_partial_or_reversed_intervals(self):
        for changes in (
            {"from": "2027-01-01"},
            {"from": "2027-02-01", "to": "2027-01-01"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                LimitRuleInput.model_validate({"scope": "period", **changes})

    def test_cooperation_any_of_group_and_bounded_suspension(self):
        row = CooperationRuleInput.model_validate(
            dict(
                relationType="required",
                colleagueIds=["2", "3"],
                weekdays=[0, 4],
                shiftType="night",
            )
        )
        self.assertEqual(row.colleague_ids, ["2", "3"])
        for invalid in (
            dict(enabled=False),
            dict(colleagueIds=["2", "2"]),
            dict(weekdays=[7]),
            dict(weekdays=[0, 0]),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                CooperationRuleInput.model_validate(
                    {"relationType": "blocked", "colleagueIds": ["2"], **invalid}
                )

    def test_individual_rules_are_not_discarded(self):
        row = EmployeePatch.model_validate(
            dict(
                limitRules=[
                    dict(scope="week", minDay=2),
                    dict(scope="period", maxTotal=15),
                ],
                cooperationRules=[
                    dict(relationType="required", colleagueIds=["3", "4"])
                ],
            )
        )
        self.assertEqual(len(row.limit_rules), 2)
        self.assertEqual(len(row.cooperation_rules[0].colleague_ids), 2)

    def test_month_and_custom_period_cover_leap_year_and_year_boundary(self):
        self.assertEqual(PlanningInput(month="2028-02").to_date, date(2028, 2, 29))
        row = PlanningInput.model_validate(
            {"month": "2027-12", "from": "2027-12-29", "to": "2028-01-05"}
        )
        self.assertEqual(row.to_date, date(2028, 1, 5))
        for body in (
            {"month": "0000-01"},
            {"month": "2027-02", "from": "2027-03-01", "to": "2027-03-02"},
            {"month": "2027-01", "from": "2027-01-01", "to": "2028-02-01"},
        ):
            with self.subTest(body=body), self.assertRaises(ValidationError):
                PlanningInput.model_validate(body)

    def test_generation_modes_require_the_correct_parameter(self):
        self.assertEqual(
            GenerationStart(month="2027-02", processes=2, mode="LIMIT", limit=1).limit,
            1,
        )
        for body in (
            dict(mode="LIMIT"),
            dict(mode="TIMEOUT"),
            dict(mode="LIMIT", limit=0),
            dict(mode="TIMEOUT", timeout=0),
        ):
            with self.subTest(body=body), self.assertRaises(ValidationError):
                GenerationStart(month="2027-02", processes=2, **body)
        result = GenerationStart(
            month="2027-02", processes=1, mode="UNLIMITED", limit=1, timeout=1
        )
        self.assertIsNone(result.limit)
        self.assertIsNone(result.timeout)

    def test_recurring_availability_keeps_shift_permission_separate_from_preference(
        self,
    ):
        row = RequestCreate.model_validate(
            {
                "type": "Dostupnost",
                "from": "2027-02-01",
                "to": "2027-02-28",
                "shiftType": "night",
                "recurring": True,
                "recurringDays": [0, 2],
            }
        )
        self.assertEqual(row.request_type, "Dostupnost")
        self.assertEqual(row.recurring_days, [0, 2])
        self.assertEqual(row.shift_type, "night")
        for days in ([], [1, 1], [7]):
            with self.subTest(days=days), self.assertRaises(ValidationError):
                RequestCreate.model_validate(
                    {**row.model_dump(by_alias=True), "recurringDays": days}
                )

    def test_recorded_is_distinct_from_approved(self):
        body = {"type": "Dovolená", "from": "2027-02-01", "to": "2027-02-02"}
        self.assertEqual(
            RequestCreate.model_validate({**body, "status": "recorded"}).status,
            "recorded",
        )
        self.assertNotEqual(
            RequestCreate.model_validate({**body, "status": "recorded"}).status,
            "approved",
        )

    def test_partial_updates_preserve_omission_and_clear_overrides(self):
        self.assertEqual(
            EmployeePatch.model_validate(
                {"minShifts": None, "password": ""}
            ).model_dump(exclude_unset=True),
            {"min_shifts": None, "password": None},
        )
        with self.assertRaises(ValidationError):
            RequestPatch.model_validate({"from": None})

    def test_empty_shift_can_be_submitted_for_server_rule_validation(self):
        self.assertEqual(ShiftUpdate(employee_ids=[]).employee_ids, [])
        for ids in (["2", "2"], ["2147483648"], ["0"]):
            with self.subTest(ids=ids), self.assertRaises(ValidationError):
                ShiftUpdate(employee_ids=ids)

    def test_swap_pairs_preserve_order_and_reject_duplicates(self):
        body = dict(
            offeredShiftId="1",
            candidates=[
                dict(employeeId="2", shiftId="3"),
                dict(employeeId="4", shiftId="5"),
            ],
        )
        self.assertEqual(
            [p.employee_id for p in SwapCreate.model_validate(body).candidates],
            ["2", "4"],
        )
        with self.assertRaises(ValidationError):
            SwapCreate.model_validate(
                {**body, "candidates": [body["candidates"][0]] * 2}
            )

    def test_postgresql_schema_compiles_without_a_database(self):
        sql = schema_sql()
        self.assertEqual(len(Base.metadata.tables), 21)
        for name in (
            "coverage_profiles",
            "limit_rules",
            "cooperation_rules",
            "cooperation_members",
            "refresh_tokens",
        ):
            self.assertIn(f"CREATE TABLE {name}", sql)
        self.assertIn("WHERE is_selected", sql)
        self.assertIn("WHERE status = 'published'", sql)
        self.assertIn("WHERE used_at IS NULL", sql)
        self.assertTrue(sql.rstrip().endswith("COMMIT;"))

    def test_additive_migration_does_not_run_on_current_schema(self):
        connection = MagicMock()
        with patch.object(migrate_db, "inspect") as inspect:
            inspect.return_value.get_columns.return_value = [
                {"name": n} for n in ("month", "from_date", "to_date", "is_selected")
            ]
            self.assertFalse(migrate_db.upgrade(connection))
            connection.exec_driver_sql.assert_not_called()
            inspect.return_value.get_columns.return_value = [{"name": "month"}]
            self.assertTrue(migrate_db.upgrade(connection))
            statement = connection.exec_driver_sql.call_args.args[0]
            self.assertIn("ADD COLUMN IF NOT EXISTS", statement)
            self.assertNotIn("DROP TABLE", statement)

    def test_database_rejects_bad_limits_counts_and_missing_colleagues(self):
        engine = create_engine("sqlite://")

        @event.listens_for(engine, "connect")
        def functions(connection, record):
            connection.create_function("btrim", 1, lambda s: s.strip())
            connection.execute("PRAGMA foreign_keys = ON")

        tables = [
            m.__table__
            for m in (
                User,
                Employee,
                Qualification,
                CoverageProfile,
                LimitRule,
                CooperationRule,
                CooperationMember,
            )
        ]
        try:
            Base.metadata.create_all(engine, tables=tables)
            invalid = [
                (
                    CoverageProfile.__table__,
                    dict(
                        day_kind="weekdays",
                        shift_type="day",
                        total=2,
                        doctors=3,
                        nurses=0,
                    ),
                ),
                (LimitRule.__table__, dict(scope="week", max_hours=169)),
                (LimitRule.__table__, dict(scope="week", min_day=3, max_day=2)),
                (
                    CooperationRule.__table__,
                    dict(employee_id=999, relation_type="blocked"),
                ),
            ]
            for table, row in invalid:
                with (
                    self.subTest(table=table.name),
                    self.assertRaises(IntegrityError),
                    engine.begin() as connection,
                ):
                    connection.execute(table.insert().values(**row))
        finally:
            engine.dispose()

    def test_manager_creation_accepts_eight_characters_and_hashes_password(self):
        with (
            patch(
                "builtins.input", side_effect=["Test Manager", "manager@example.com"]
            ),
            patch.object(
                create_manager, "getpass", side_effect=["12345678", "12345678"]
            ),
            patch.object(create_manager, "SessionLocal") as session,
            patch.object(
                create_manager, "hash_password", return_value="encoded-password"
            ),
            patch("builtins.print"),
        ):
            create_manager.main()
            row = session.begin.return_value.__enter__.return_value.add.call_args.args[
                0
            ]
            self.assertEqual(row.password_hash, "encoded-password")
            self.assertEqual(row.role, "manager")

    def test_persistent_logging_is_idempotent_and_separates_worker_files(self):
        logger = logging.Logger("isolated-test")
        with tempfile.TemporaryDirectory() as directory:
            try:
                with (
                    patch.object(
                        logging_config.logging, "getLogger", return_value=logger
                    ),
                    patch.object(logging_config.os, "getpid", return_value=10001),
                ):
                    logging_config.configure_logging(directory)
                    logging_config.configure_logging(directory)
                    self.assertEqual(len(logger.handlers), 1)
                    logger.info("Parent event")
                with (
                    patch.object(
                        logging_config.logging, "getLogger", return_value=logger
                    ),
                    patch.object(logging_config.os, "getpid", return_value=10002),
                ):
                    logging_config.configure_logging(directory)
                    logger.info("Worker event")
                self.assertEqual(len(logger.handlers), 1)
                parent = (Path(directory) / "backend-10001.log").read_text(
                    encoding="utf-8"
                )
                worker = (Path(directory) / "backend-10002.log").read_text(
                    encoding="utf-8"
                )
                self.assertIn("Parent event", parent)
                self.assertNotIn("Worker event", parent)
                self.assertIn("Worker event", worker)
            finally:
                for handler in list(logger.handlers):
                    handler.close()
                    logger.removeHandler(handler)

    def test_manager_creation_rejects_bad_email_and_short_password_before_database(
        self,
    ):
        for email, password in (
            ("not-an-email", "12345678"),
            ("manager@example.com", "1234567"),
        ):
            with (
                self.subTest(email=email),
                patch("builtins.input", side_effect=["Test Manager", email]),
                patch.object(
                    create_manager, "getpass", side_effect=[password, password]
                ),
                patch.object(create_manager, "SessionLocal") as session,
                self.assertRaises(SystemExit),
            ):
                create_manager.main()
            session.begin.assert_not_called()


if __name__ == "__main__":
    unittest.main()
