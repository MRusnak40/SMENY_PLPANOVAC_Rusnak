"""Executable input/configuration checks for DESCRIPTION sections 2, 4, 6, 9, 13."""
# - Inputs: Artificial values from tests.
# - self: Test instance created by unittest.
# - fixtures: Shared data from fixtures.py.
# - patch: Temporary method or value replacement.
# - Assertions: Actual value, then expected value.

# - Python import path helpers.
import sys
# - Operating system and environment helpers.
import os
# - Python test framework and replacements.
import unittest
# - Python log messages and writers.
import logging
# - Automatically cleaned temporary test folders.
import tempfile
# - Calendar dates, timestamps, and durations.
from datetime import date
# - Filesystem path objects.
from pathlib import Path
# - Python test framework and replacements.
from unittest.mock import MagicMock, patch

# - Set isolated test database configuration.
os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
# - Make backend modules importable here.
# - Read and validate URL identifier.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# - Input validation and schema helpers.
from pydantic import ValidationError
# - Database models, sessions, and queries.
from sqlalchemy import create_engine, event
# - Database models, sessions, and queries.
from sqlalchemy.exc import IntegrityError
# - Project database connection and sessions.
from database import Base
# - Table creation and SQL export.
from init_db import schema_sql
# - Shared planning rule validation schemas.
from planning_schemas import CooperationRuleInput, CoverageProfileInput, LimitRuleInput
# - Project input and response schemas.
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
# - Interactive manager account creation.
import create_manager
# - Additive database schema upgrade.
import migrate_db
# - Shared persistent logging setup.
import logging_config
# - Artificial data from tests/fixtures.py.
from fixtures import settings
# - Project database table classes.
from models import (
    User,
    Employee,
    Qualification,
    CoverageProfile,
    LimitRule,
    CooperationRule,
    CooperationMember,
)


# === Class: RequirementsTests ===
# Groups tests that Python unittest discovers and runs.
class RequirementsTests(unittest.TestCase):
    # === Method: test_staffing_has_four_independent_profiles ===
    # Checks this behavior: staffing has four independent profiles.
    # Input self: Test instance created by unittest.
    def test_staffing_has_four_independent_profiles(self):
        # - Test-defined staffing profile combinations.
        # - Comprehension: Build collection using loop.
        profiles = [
            dict(
                # - dayKind: Weekday or weekend category.
                dayKind=d,
                # - shiftType: Day, night, or both.
                shiftType=s,
                # - total: Required total staffing.
                total=2 if d == "weekdays" else 1,
                # - doctors=1: Required doctor count.
                doctors=1,
                # - nurses=0: Required nurse count.
                nurses=0,
            )
            for d in ("weekdays", "weekends")
            for s in ("day", "night")
        ]
        # - Validated input or parsed URL.
        parsed = SettingsPayload.model_validate(
            # - **mapping: Merge existing dictionary values.
            {**settings(), "coverageProfiles": profiles}
        )
        # - Compare actual and expected values.
        # - Comprehension: Build collection using loop.
        self.assertEqual([p.total for p in parsed.coverage_profiles], [2, 2, 1, 1])
        # - Process each test-defined input case.
        for invalid in (profiles[:3], [profiles[0]] * 4):
            # - Expect and capture this exception.
            with self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                SettingsPayload.model_validate(
                    # - **mapping: Merge existing dictionary values.
                    {**settings(), "coverageProfiles": invalid}
                )

    # === Method: test_staffing_rejects_impossible_profession_and_qualification_counts ===
    # Checks this behavior: staffing rejects impossible profession and qualification counts.
    # Input self: Test instance created by unittest.
    def test_staffing_rejects_impossible_profession_and_qualification_counts(self):
        # - Process each test-defined input case.
        for changes in (
            # - doctors=2: Required doctor count.
            # - nurses=1: Required nurse count.
            dict(doctors=2, nurses=1),
            # - qualificationCount=3: Required qualified doctor count.
            # - qualification='ICU': Required qualification name.
            dict(qualificationCount=3, qualification="ICU"),
            # - qualificationCount=1: Required qualified doctor count.
            dict(qualificationCount=1),
        ):
            # - Expect and capture this exception.
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                CoverageProfileInput.model_validate(
                    # - **mapping: Merge existing dictionary values.
                    {
                        # - dayKind: Weekday or weekend category.
                        "dayKind": "weekends",
                        # - shiftType: Day, night, or both.
                        "shiftType": "night",
                        # - total: Required total staffing.
                        "total": 2,
                        # - doctors: Required doctor count.
                        "doctors": 0,
                        # - nurses: Required nurse count.
                        "nurses": 0,
                        **changes,
                    }
                )

    # === Method: test_week_and_period_limits_coexist ===
    # Checks this behavior: week and period limits coexist.
    # Input self: Test instance created by unittest.
    def test_week_and_period_limits_coexist(self):
        # - Input or response data.
        data = SettingsPayload.model_validate(
            # - **mapping: Merge existing dictionary values.
            {
                **settings(),
                # - limitRules: Advanced working limit rules.
                "limitRules": [
                    # - scope='week': Weekly or period limits.
                    # - minDay=1: Minimum day shift count.
                    # - maxTotal=4: Maximum total shift count.
                    dict(scope="week", minDay=1, maxTotal=4),
                    # - scope='period': Weekly or period limits.
                    # - minTotal=10: Minimum total shift count.
                    # - maxTotal=20: Maximum total shift count.
                    dict(scope="period", minTotal=10, maxTotal=20),
                ],
            }
        )
        # - Compare actual and expected values.
        # - Comprehension: Build collection using loop.
        self.assertEqual([r.scope for r in data.limit_rules], ["week", "period"])

    # === Method: test_weekly_limits_and_disabled_rules ===
    # Checks this behavior: weekly limits and disabled rules.
    # Input self: Test instance created by unittest.
    def test_weekly_limits_and_disabled_rules(self):
        # - Require no stored value.
        # - scope='week': Weekly or period limits.
        self.assertIsNone(LimitRuleInput(scope="week").max_total)
        # - Process each test-defined input case.
        for changes in (
            # - maxDay=8: Maximum day shift count.
            dict(maxDay=8),
            # - maxTotal=15: Maximum total shift count.
            dict(maxTotal=15),
            # - maxHours=169: Maximum working hours.
            dict(maxHours=169),
            # - minDay=3: Minimum day shift count.
            # - maxDay=2: Maximum day shift count.
            dict(minDay=3, maxDay=2),
        ):
            # - Expect and capture this exception.
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                # - scope='week': Weekly or period limits.
                # - **: Pass dictionary as named arguments.
                LimitRuleInput.model_validate(dict(scope="week", **changes))

    # === Method: test_enabled_rest_requires_twelve_hours ===
    # Checks this behavior: enabled rest requires twelve hours.
    # Input self: Test instance created by unittest.
    def test_enabled_rest_requires_twelve_hours(self):
        # - Process each test-defined input case.
        for hours in (None, 0, 11.5):
            # - Expect and capture this exception.
            with self.subTest(hours=hours), self.assertRaises(ValidationError):
                # - scope='week': Weekly or period limits.
                # - rest_enabled=True: Enable minimum rest rule.
                # - rest_hours: Minimum rest in hours.
                LimitRuleInput(scope="week", rest_enabled=True, rest_hours=hours)
        # - Compare actual and expected values.
        self.assertEqual(
            # - scope='week': Weekly or period limits.
            # - rest_enabled=True: Enable minimum rest rule.
            # - rest_hours=12: Minimum rest in hours.
            LimitRuleInput(scope="week", rest_enabled=True, rest_hours=12).rest_hours,
            12,
        )
        # - Require a false condition.
        self.assertFalse(
            # - scope='week': Weekly or period limits.
            # - rest_enabled=False: Enable minimum rest rule.
            # - rest_hours=0: Minimum rest in hours.
            LimitRuleInput(scope="week", rest_enabled=False, rest_hours=0).rest_enabled
        )

    # === Method: test_dated_limits_reject_partial_or_reversed_intervals ===
    # Checks this behavior: dated limits reject partial or reversed intervals.
    # Input self: Test instance created by unittest.
    def test_dated_limits_reject_partial_or_reversed_intervals(self):
        # - Process each test-defined input case.
        for changes in (
            {"from": "2027-01-01"},
            {"from": "2027-02-01", "to": "2027-01-01"},
        ):
            # - Expect and capture this exception.
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                # - **mapping: Merge existing dictionary values.
                LimitRuleInput.model_validate({"scope": "period", **changes})

    # === Method: test_cooperation_any_of_group_and_bounded_suspension ===
    # Checks this behavior: cooperation any of group and bounded suspension.
    # Input self: Test instance created by unittest.
    def test_cooperation_any_of_group_and_bounded_suspension(self):
        # - Selected database record.
        row = CooperationRuleInput.model_validate(
            dict(
                # - relationType='required': Blocked or required relation.
                relationType="required",
                # - colleagueIds: Related employee identifiers.
                colleagueIds=["2", "3"],
                # - weekdays: Weekday numbers, Monday first.
                weekdays=[0, 4],
                # - shiftType='night': Day, night, or both.
                shiftType="night",
            )
        )
        # - Compare actual and expected values.
        self.assertEqual(row.colleague_ids, ["2", "3"])
        # - Process each test-defined input case.
        for invalid in (
            # - enabled=False: Rule activation or suspension.
            dict(enabled=False),
            # - colleagueIds: Related employee identifiers.
            dict(colleagueIds=["2", "2"]),
            # - weekdays: Weekday numbers, Monday first.
            dict(weekdays=[7]),
            # - weekdays: Weekday numbers, Monday first.
            dict(weekdays=[0, 0]),
        ):
            # - Expect and capture this exception.
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                CooperationRuleInput.model_validate(
                    # - **mapping: Merge existing dictionary values.
                    {"relationType": "blocked", "colleagueIds": ["2"], **invalid}
                )

    # === Method: test_individual_rules_are_not_discarded ===
    # Checks this behavior: individual rules are not discarded.
    # Input self: Test instance created by unittest.
    def test_individual_rules_are_not_discarded(self):
        # - Selected database record.
        row = EmployeePatch.model_validate(
            dict(
                # - limitRules: Advanced working limit rules.
                limitRules=[
                    # - scope='week': Weekly or period limits.
                    # - minDay=2: Minimum day shift count.
                    dict(scope="week", minDay=2),
                    # - scope='period': Weekly or period limits.
                    # - maxTotal=15: Maximum total shift count.
                    dict(scope="period", maxTotal=15),
                ],
                # - cooperationRules: Advanced colleague relation rules.
                cooperationRules=[
                    # - relationType='required': Blocked or required relation.
                    # - colleagueIds: Related employee identifiers.
                    dict(relationType="required", colleagueIds=["3", "4"])
                ],
            )
        )
        # - Compare actual and expected values.
        self.assertEqual(len(row.limit_rules), 2)
        # - Compare actual and expected values.
        self.assertEqual(len(row.cooperation_rules[0].colleague_ids), 2)

    # === Method: test_month_and_custom_period_cover_leap_year_and_year_boundary ===
    # Checks this behavior: month and custom period cover leap year and year boundary.
    # Input self: Test instance created by unittest.
    def test_month_and_custom_period_cover_leap_year_and_year_boundary(self):
        # - Compare actual and expected values.
        # - month='2028-02': Planning month key.
        self.assertEqual(PlanningInput(month="2028-02").to_date, date(2028, 2, 29))
        # - Selected database record.
        row = PlanningInput.model_validate(
            {"month": "2027-12", "from": "2027-12-29", "to": "2028-01-05"}
        )
        # - Compare actual and expected values.
        self.assertEqual(row.to_date, date(2028, 1, 5))
        # - Process each test-defined input case.
        for body in (
            {"month": "0000-01"},
            {"month": "2027-02", "from": "2027-03-01", "to": "2027-03-02"},
            {"month": "2027-01", "from": "2027-01-01", "to": "2028-02-01"},
        ):
            # - Expect and capture this exception.
            with self.subTest(body=body), self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                PlanningInput.model_validate(body)

    # === Method: test_generation_modes_require_the_correct_parameter ===
    # Checks this behavior: generation modes require the correct parameter.
    # Input self: Test instance created by unittest.
    def test_generation_modes_require_the_correct_parameter(self):
        # - Compare actual and expected values.
        self.assertEqual(
            # - month='2027-02': Planning month key.
            # - processes=2: Requested worker process count.
            # - mode='LIMIT': Processing or generation mode.
            # - limit=1: Maximum requested solution count.
            GenerationStart(month="2027-02", processes=2, mode="LIMIT", limit=1).limit,
            1,
        )
        # - Process each test-defined input case.
        for body in (
            # - mode='LIMIT': Processing or generation mode.
            dict(mode="LIMIT"),
            # - mode='TIMEOUT': Processing or generation mode.
            dict(mode="TIMEOUT"),
            # - mode='LIMIT': Processing or generation mode.
            # - limit=0: Maximum requested solution count.
            dict(mode="LIMIT", limit=0),
            # - mode='TIMEOUT': Processing or generation mode.
            # - timeout=0: Generation time limit.
            dict(mode="TIMEOUT", timeout=0),
        ):
            # - Expect and capture this exception.
            with self.subTest(body=body), self.assertRaises(ValidationError):
                # - month='2027-02': Planning month key.
                # - processes=2: Requested worker process count.
                # - **: Pass dictionary as named arguments.
                GenerationStart(month="2027-02", processes=2, **body)
        # - Operation output for further checks.
        result = GenerationStart(
            # - month='2027-02': Planning month key.
            # - processes=1: Requested worker process count.
            # - mode='UNLIMITED': Processing or generation mode.
            # - limit=1: Maximum requested solution count.
            # - timeout=1: Generation time limit.
            month="2027-02", processes=1, mode="UNLIMITED", limit=1, timeout=1
        )
        # - Require no stored value.
        self.assertIsNone(result.limit)
        # - Require no stored value.
        self.assertIsNone(result.timeout)

    # === Method: test_recurring_availability_keeps_shift_permission_separate_from_preference ===
    # Checks this behavior: recurring availability keeps shift permission separate from preference.
    # Input self: Test instance created by unittest.
    def test_recurring_availability_keeps_shift_permission_separate_from_preference(
        self,
    ):
        # - Selected database record.
        row = RequestCreate.model_validate(
            {
                "type": "Dostupnost",
                # - from: Inclusive range start date.
                "from": "2027-02-01",
                # - to: Inclusive range end date.
                "to": "2027-02-28",
                # - shiftType: Day, night, or both.
                "shiftType": "night",
                # - recurring: Repeat request by weekday.
                "recurring": True,
                # - recurringDays: Repeated weekdays, Monday is zero.
                "recurringDays": [0, 2],
            }
        )
        # - Compare actual and expected values.
        self.assertEqual(row.request_type, "Dostupnost")
        # - Compare actual and expected values.
        self.assertEqual(row.recurring_days, [0, 2])
        # - Compare actual and expected values.
        self.assertEqual(row.shift_type, "night")
        # - Process each test-defined input case.
        for days in ([], [1, 1], [7]):
            # - Expect and capture this exception.
            with self.subTest(days=days), self.assertRaises(ValidationError):
                # - Validate input using Pydantic schema.
                RequestCreate.model_validate(
                    # - **mapping: Merge existing dictionary values.
                    # - model_dump(): Convert model to Python dictionary.
                    {**row.model_dump(by_alias=True), "recurringDays": days}
                )

    # === Method: test_recorded_is_distinct_from_approved ===
    # Checks this behavior: recorded is distinct from approved.
    # Input self: Test instance created by unittest.
    def test_recorded_is_distinct_from_approved(self):
        # - Request data or parsed response.
        body = {"type": "Dovolená", "from": "2027-02-01", "to": "2027-02-02"}
        # - Compare actual and expected values.
        self.assertEqual(
            # - **mapping: Merge existing dictionary values.
            RequestCreate.model_validate({**body, "status": "recorded"}).status,
            "recorded",
        )
        # - Require different actual values.
        self.assertNotEqual(
            # - **mapping: Merge existing dictionary values.
            RequestCreate.model_validate({**body, "status": "recorded"}).status,
            "approved",
        )

    # === Method: test_partial_updates_preserve_omission_and_clear_overrides ===
    # Checks this behavior: partial updates preserve omission and clear overrides.
    # Input self: Test instance created by unittest.
    def test_partial_updates_preserve_omission_and_clear_overrides(self):
        # - Compare actual and expected values.
        self.assertEqual(
            # - model_dump(): Convert model to Python dictionary.
            EmployeePatch.model_validate(
                {"minShifts": None, "password": ""}
            ).model_dump(exclude_unset=True),
            {"min_shifts": None, "password": None},
        )
        # - Expect and capture this exception.
        with self.assertRaises(ValidationError):
            # - Validate input using Pydantic schema.
            RequestPatch.model_validate({"from": None})

    # === Method: test_empty_shift_can_be_submitted_for_server_rule_validation ===
    # Checks this behavior: empty shift can be submitted for server rule validation.
    # Input self: Test instance created by unittest.
    def test_empty_shift_can_be_submitted_for_server_rule_validation(self):
        # - Compare actual and expected values.
        # - employee_ids: Assigned employee identifiers.
        self.assertEqual(ShiftUpdate(employee_ids=[]).employee_ids, [])
        # - Process each test-defined input case.
        for ids in (["2", "2"], ["2147483648"], ["0"]):
            # - Expect and capture this exception.
            with self.subTest(ids=ids), self.assertRaises(ValidationError):
                # - employee_ids: Assigned employee identifiers.
                ShiftUpdate(employee_ids=ids)

    # === Method: test_swap_pairs_preserve_order_and_reject_duplicates ===
    # Checks this behavior: swap pairs preserve order and reject duplicates.
    # Input self: Test instance created by unittest.
    def test_swap_pairs_preserve_order_and_reject_duplicates(self):
        # - Request data or parsed response.
        body = dict(
            # - offeredShiftId='1': Sender offered shift identifier.
            offeredShiftId="1",
            # - candidates: Recipient and target shift pairs.
            candidates=[
                # - employeeId='2': Employee account identifier.
                # - shiftId='3': Related shift identifier.
                dict(employeeId="2", shiftId="3"),
                # - employeeId='4': Employee account identifier.
                # - shiftId='5': Related shift identifier.
                dict(employeeId="4", shiftId="5"),
            ],
        )
        # - Compare actual and expected values.
        self.assertEqual(
            # - Comprehension: Build collection using loop.
            [p.employee_id for p in SwapCreate.model_validate(body).candidates],
            ["2", "4"],
        )
        # - Expect and capture this exception.
        with self.assertRaises(ValidationError):
            # - Validate input using Pydantic schema.
            SwapCreate.model_validate(
                # - **mapping: Merge existing dictionary values.
                {**body, "candidates": [body["candidates"][0]] * 2}
            )

    # === Method: test_postgresql_schema_compiles_without_a_database ===
    # Checks this behavior: PostgreSQL schema compiles without a database.
    # Input self: Test instance created by unittest.
    def test_postgresql_schema_compiles_without_a_database(self):
        # - SQL text generated from models.
        sql = schema_sql()
        # - Compare actual and expected values.
        self.assertEqual(len(Base.metadata.tables), 21)
        # - Process each test-defined input case.
        for name in (
            "coverage_profiles",
            "limit_rules",
            "cooperation_rules",
            "cooperation_members",
            "refresh_tokens",
        ):
            # - Require expected item or text.
            self.assertIn(f"CREATE TABLE {name}", sql)
        # - Require expected item or text.
        self.assertIn("WHERE is_selected", sql)
        # - Require expected item or text.
        self.assertIn("WHERE status = 'published'", sql)
        # - Require expected item or text.
        self.assertIn("WHERE used_at IS NULL", sql)
        # - Require a true condition.
        self.assertTrue(sql.rstrip().endswith("COMMIT;"))

    # === Method: test_additive_migration_does_not_run_on_current_schema ===
    # Checks this behavior: additive migration does not run on current schema.
    # Input self: Test instance created by unittest.
    def test_additive_migration_does_not_run_on_current_schema(self):
        # - SQLAlchemy connection or test replacement.
        connection = MagicMock()
        # - Temporarily replace selected method behavior.
        with patch.object(migrate_db, "inspect") as inspect:
            # - Replacement method return value.
            # - Comprehension: Build collection using loop.
            inspect.return_value.get_columns.return_value = [
                {"name": n} for n in ("month", "from_date", "to_date", "is_selected")
            ]
            # - Require a false condition.
            self.assertFalse(migrate_db.upgrade(connection))
            # - Require no replacement calls.
            connection.exec_driver_sql.assert_not_called()
            # - Replacement method return value.
            inspect.return_value.get_columns.return_value = [{"name": "month"}]
            # - Require a true condition.
            self.assertTrue(migrate_db.upgrade(connection))
            # - SQL captured by test replacement.
            statement = connection.exec_driver_sql.call_args.args[0]
            # - Require expected item or text.
            self.assertIn("ADD COLUMN IF NOT EXISTS", statement)
            # - Reject unexpected item or text.
            self.assertNotIn("DROP TABLE", statement)

    # === Method: test_database_rejects_bad_limits_counts_and_missing_colleagues ===
    # Checks this behavior: database rejects bad limits counts and missing colleagues.
    # Input self: Test instance created by unittest.
    def test_database_rejects_bad_limits_counts_and_missing_colleagues(self):
        # - Database connection manager.
        engine = create_engine("sqlite://")

        # === Method: functions ===
        # Adds the SQL functions and foreign key checks required by SQLite tests.
        # Input connection: Open connection supplied by SQLAlchemy.
        # Input record: Connection record supplied by SQLAlchemy.
        # - SQLAlchemy calls this event handler.
        @event.listens_for(engine, "connect")
        def functions(connection, record):
            # - Register SQLite-compatible SQL helper.
            # - lambda: Small unnamed callback function.
            connection.create_function("btrim", 1, lambda s: s.strip())
            # - Run the prepared SQL statement.
            connection.execute("PRAGMA foreign_keys = ON")

        # - Selected SQLAlchemy table definitions.
        # - Comprehension: Build collection using loop.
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
        # - Handle expected operation failures.
        try:
            # - Create missing model tables.
            Base.metadata.create_all(engine, tables=tables)
            # - Input deliberately breaking a rule.
            invalid = [
                (
                    CoverageProfile.__table__,
                    dict(
                        # - day_kind='weekdays': Weekday or weekend category.
                        day_kind="weekdays",
                        # - shift_type='day': Day, night, or both.
                        shift_type="day",
                        # - total=2: Required total staffing.
                        total=2,
                        # - doctors=3: Required doctor count.
                        doctors=3,
                        # - nurses=0: Required nurse count.
                        nurses=0,
                    ),
                ),
                # - scope='week': Weekly or period limits.
                # - max_hours=169: Maximum working hours.
                (LimitRule.__table__, dict(scope="week", max_hours=169)),
                # - scope='week': Weekly or period limits.
                # - min_day=3: Minimum day shift count.
                # - max_day=2: Maximum day shift count.
                (LimitRule.__table__, dict(scope="week", min_day=3, max_day=2)),
                (
                    CooperationRule.__table__,
                    # - employee_id=999: Employee account identifier.
                    # - relation_type='blocked': Blocked or required relation.
                    dict(employee_id=999, relation_type="blocked"),
                ),
            ]
            # - Process each item or condition.
            for table, row in invalid:
                # - Expect and capture this exception.
                with (
                    self.subTest(table=table.name),
                    self.assertRaises(IntegrityError),
                    engine.begin() as connection,
                ):
                    # - Run the prepared SQL statement.
                    # - **: Pass dictionary as named arguments.
                    connection.execute(table.insert().values(**row))
        finally:
            # - Release database engine connections.
            engine.dispose()

    # === Method: test_manager_creation_accepts_eight_characters_and_hashes_password ===
    # Checks this behavior: manager creation accepts eight characters and hashes password.
    # Input self: Test instance created by unittest.
    def test_manager_creation_accepts_eight_characters_and_hashes_password(self):
        # - Temporarily replace selected method behavior.
        with (
            patch(
                # - side_effect: Replacement behavior for this test.
                "builtins.input", side_effect=["Test Manager", "manager@example.com"]
            ),
            patch.object(
                # - side_effect: Replacement behavior for this test.
                create_manager, "getpass", side_effect=["12345678", "12345678"]
            ),
            patch.object(create_manager, "SessionLocal") as session,
            patch.object(
                # - return_value='encoded-password': Replacement method return value.
                create_manager, "hash_password", return_value="encoded-password"
            ),
            patch("builtins.print"),
        ):
            create_manager.main()
            # - Selected database record.
            row = session.begin.return_value.__enter__.return_value.add.call_args.args[
                0
            ]
            # - Compare actual and expected values.
            self.assertEqual(row.password_hash, "encoded-password")
            # - Compare actual and expected values.
            self.assertEqual(row.role, "manager")

    # === Method: test_persistent_logging_is_idempotent_and_separates_worker_files ===
    # Checks this behavior: persistent logging is idempotent and separates worker files.
    # Input self: Test instance created by unittest.
    def test_persistent_logging_is_idempotent_and_separates_worker_files(self):
        # - Logger used by this test.
        logger = logging.Logger("isolated-test")
        # - Automatically remove temporary test folder.
        with tempfile.TemporaryDirectory() as directory:
            # - Handle expected operation failures.
            try:
                # - Temporarily replace selected method behavior.
                with (
                    patch.object(
                        # - return_value: Replacement method return value.
                        logging_config.logging, "getLogger", return_value=logger
                    ),
                    # - return_value=10001: Replacement method return value.
                    patch.object(logging_config.os, "getpid", return_value=10001),
                ):
                    logging_config.configure_logging(directory)
                    logging_config.configure_logging(directory)
                    # - Compare actual and expected values.
                    self.assertEqual(len(logger.handlers), 1)
                    # - Write an informational log message.
                    logger.info("Parent event")
                # - Temporarily replace selected method behavior.
                with (
                    patch.object(
                        # - return_value: Replacement method return value.
                        logging_config.logging, "getLogger", return_value=logger
                    ),
                    # - return_value=10002: Replacement method return value.
                    patch.object(logging_config.os, "getpid", return_value=10002),
                ):
                    logging_config.configure_logging(directory)
                    # - Write an informational log message.
                    logger.info("Worker event")
                # - Compare actual and expected values.
                self.assertEqual(len(logger.handlers), 1)
                # - Parent process log text.
                # - Read and validate URL identifier.
                parent = (Path(directory) / "backend-10001.log").read_text(
                    # - encoding='utf-8': Text file character encoding.
                    encoding="utf-8"
                )
                # - Worker process log text.
                # - Read and validate URL identifier.
                worker = (Path(directory) / "backend-10002.log").read_text(
                    # - encoding='utf-8': Text file character encoding.
                    encoding="utf-8"
                )
                # - Require expected item or text.
                self.assertIn("Parent event", parent)
                # - Reject unexpected item or text.
                self.assertNotIn("Worker event", parent)
                # - Require expected item or text.
                self.assertIn("Worker event", worker)
            finally:
                # - Process each item or condition.
                for handler in list(logger.handlers):
                    # - Close this resource.
                    handler.close()
                    # - Detach an old log writer.
                    logger.removeHandler(handler)

    # === Method: test_manager_creation_rejects_bad_email_and_short_password_before_database ===
    # Checks this behavior: manager creation rejects bad email and short password before database.
    # Input self: Test instance created by unittest.
    def test_manager_creation_rejects_bad_email_and_short_password_before_database(
        self,
    ):
        # - Process each test-defined input case.
        for email, password in (
            ("not-an-email", "12345678"),
            ("manager@example.com", "1234567"),
        ):
            # - Expect and capture this exception.
            with (
                # - email: Account email address.
                self.subTest(email=email),
                # - side_effect: Replacement behavior for this test.
                patch("builtins.input", side_effect=["Test Manager", email]),
                patch.object(
                    # - side_effect: Replacement behavior for this test.
                    create_manager, "getpass", side_effect=[password, password]
                ),
                patch.object(create_manager, "SessionLocal") as session,
                self.assertRaises(SystemExit),
            ):
                create_manager.main()
            # - Require no replacement calls.
            session.begin.assert_not_called()


# - Run only when launched directly.
if __name__ == "__main__":
    # - Run tests when launched directly.
    unittest.main()
