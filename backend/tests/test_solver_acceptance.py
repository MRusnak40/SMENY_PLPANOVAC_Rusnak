"""DESCRIPTION sections 3-6: real solver acceptance checks, pending services/.

Snapshot contract: JSON-compatible period {from,to}, dates [ISO date], employees
(frontend private DTOs), settings (frontend DTO), requests (frontend DTOs).
Every output maps (datetime.date, 'day'/'night') to integer employee IDs and
includes empty shifts. No mock solver or demo schedules count as a result.
Only NotImplementedError causes a skip; implemented but incorrect solvers fail.
"""

import copy
import os
import sys
import unittest
from datetime import date
from pathlib import Path

os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.solver import generate_schedules
from fixtures import employee, settings


class SolverAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = dict(
            period={"from": "2027-02-01", "to": "2027-02-01"},
            dates=["2027-02-01"],
            employees=[employee("1"), employee("2")],
            settings=settings(),
            requests=[],
        )

    def solve(self):
        original = copy.deepcopy(self.snapshot)
        try:
            results = list(generate_schedules(self.snapshot))
        except NotImplementedError as error:
            self.skipTest(f"Business services pending: {error}")
        self.assertEqual(
            self.snapshot, original, "The input snapshot must stay immutable."
        )
        keys = {
            (date.fromisoformat(d), kind)
            for d in self.snapshot["dates"]
            for kind in ("day", "night")
        }
        unique = set()
        for result in results:
            self.assertEqual(set(result), keys)
            for ids in result.values():
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(isinstance(i, int) for i in ids))
            canonical = tuple(
                (d.isoformat(), kind, tuple(sorted(result[d, kind])))
                for d, kind in sorted(keys)
            )
            self.assertNotIn(canonical, unique, "A schedule was emitted twice.")
            unique.add(canonical)
        return results

    def test_unlimited_enumerates_all_four_small_solutions(self):
        self.assertEqual(len(self.solve()), 4)

    def test_no_double_shift_leaves_two_solutions(self):
        self.snapshot["settings"]["noDouble"] = True
        self.assertEqual(len(self.solve()), 2)

    def test_no_preferences_still_yields_all_solutions(self):
        self.snapshot["requests"] = []
        self.assertEqual(len(self.solve()), 4)

    def test_preferences_do_not_remove_valid_schedules(self):
        self.snapshot["requests"] = [
            dict(
                id="1",
                employeeId="1",
                type="Preference denní",
                status="approved",
                **{"from": "2027-02-01", "to": "2027-02-01"},
                shiftType="day",
                recurring=False,
                recurringDays=[],
            )
        ]
        self.assertEqual(len(self.solve()), 4)

    def test_binding_unavailability_removes_day_assignments(self):
        self.snapshot["requests"] = [
            dict(
                id="1",
                employeeId="1",
                type="Nedostupnost",
                status="approved",
                **{"from": "2027-02-01", "to": "2027-02-01"},
                shiftType="day",
                recurring=False,
                recurringDays=[],
            )
        ]
        self.assertEqual(len(self.solve()), 2)

    def test_qualification_minimum_selects_the_qualified_doctor(self):
        self.snapshot["employees"][0]["qualifications"] = ["ICU"]
        self.snapshot["settings"].update(qualification="ICU", qualificationDay=1)
        results = self.solve()
        self.assertEqual(len(results), 2)
        self.assertTrue(all(r[date(2027, 2, 1), "day"] == [1] for r in results))

    def test_hour_cap_is_binding(self):
        self.snapshot["settings"]["maxHours"] = 12
        self.assertEqual(len(self.solve()), 2)

    def test_proven_unsatisfiable_returns_no_schedule(self):
        self.snapshot["settings"]["dayTotal"] = 3
        self.assertEqual(self.solve(), [])

    def test_blocked_cooperation_is_symmetric(self):
        self.snapshot["settings"].update(dayTotal=2, nightTotal=0)
        self.snapshot["employees"][0]["blockedIds"] = ["2"]
        self.assertEqual(self.solve(), [])

    def test_required_cooperation_means_any_not_all(self):
        self.snapshot["settings"].update(dayTotal=2, nightTotal=0)
        self.snapshot["employees"].append(employee("3"))
        self.snapshot["employees"][0]["requiredIds"] = ["2", "3"]
        self.assertEqual(len(self.solve()), 3)

    def test_weekend_profile_overrides_weekday_coverage(self):
        self.snapshot["dates"] = ["2027-02-06"]
        self.snapshot["period"] = {"from": "2027-02-06", "to": "2027-02-06"}
        self.snapshot["settings"]["coverageProfiles"] = [
            dict(
                dayKind=d,
                shiftType=s,
                total=0 if d == "weekends" else 1,
                doctors=0,
                nurses=0,
                qualificationCount=0,
            )
            for d in ("weekdays", "weekends")
            for s in ("day", "night")
        ]
        results = self.solve()
        self.assertEqual(len(results), 1)
        self.assertTrue(all(not ids for ids in results[0].values()))

    def test_individual_weekly_minimum_is_applied(self):
        self.snapshot["employees"][0]["limitRules"] = [dict(scope="week", minDay=1)]
        self.assertEqual(len(self.solve()), 2)

    def test_rest_checks_previous_night_across_days(self):
        self.snapshot["dates"].append("2027-02-02")
        self.snapshot["period"]["to"] = "2027-02-02"
        self.snapshot["settings"].update(restEnabled=True, restHours=12)
        self.assertEqual(len(self.solve()), 2)


if __name__ == "__main__":
    unittest.main()
