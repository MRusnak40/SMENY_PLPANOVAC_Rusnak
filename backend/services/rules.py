"""Pure planning rules shared by search, publication, edits, and exchanges."""

from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations
from math import comb

# - Drafts and rejected requests are inactive.
BINDING_STATUSES = frozenset({"pending", "recorded", "approved"})
# - Numeric limits may be disabled individually.
NUMERIC = ("minDay", "maxDay", "minNight", "maxNight", "minTotal", "maxTotal", "maxHours", "maxConsecutiveDays", "maxConsecutiveNights")
FLAGS = ("restEnabled", "restHours", "noDouble", "noDayAfterNight")


# === Method: in_range ===
# Checks whether a date belongs to an optional inclusive rule interval.
# Inputs row/day: Snapshot rule and calendar date.
def in_range(row, day):
    # - Return the prepared result.
    return (not row.get("from") or row["from"] <= day.isoformat()) and (not row.get("to") or day.isoformat() <= row["to"])


# === Class: Rules ===
# Reads an immutable JSON-compatible snapshot and validates candidate assignments.
class Rules:
    # === Method: __init__ ===
    # Checks the snapshot structure and prepares its dates and employee lookup.
    # Input snapshot: Saved generation data from caller.
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.settings = snapshot["settings"]
        # - Comprehension: Build collection using loop.
        self.dates = [date.fromisoformat(value) for value in snapshot["dates"]]
        # - Check date or interval conditions.
        if not self.dates or self.dates != sorted(set(self.dates)):
            # - Reject invalid operation or input.
            raise ValueError("Období musí obsahovat seřazené unikátní dny.")
        # - Check date or interval conditions.
        if any(b - a != timedelta(days=1) for a, b in zip(self.dates, self.dates[1:])):
            # - Reject invalid operation or input.
            raise ValueError("Plánovací období nesmí mít mezery.")
        # - Comprehension: Build collection using loop.
        self.employees = {int(row["id"]): row for row in snapshot["employees"] if row.get("active", True)}
        # - Comprehension: Build collection using loop.
        if len({int(row["id"]) for row in snapshot["employees"]}) != len(snapshot["employees"]):
            # - Reject invalid operation or input.
            raise ValueError("Duplicitní identifikátor zaměstnance.")
        # - Comprehension: Build collection using loop.
        self.requests = [row for row in snapshot["requests"] if row.get("status") in BINDING_STATUSES]
        # - Comprehension: Build collection using loop.
        self.keys = [(day, kind) for day in self.dates for kind in ("day", "night")]
        # - Sets keep membership checks constant-time.
        self.date_set, self.key_set = set(self.dates), set(self.keys)
        # - Context contains existing outside-period assignments.
        self.context = [(date.fromisoformat(row["date"]), row["type"], int(identifier))
                        for row in snapshot.get("context", []) for identifier in row["employeeIds"]]

    # === Method: available ===
    # Applies binding availability while allowing dated exceptions to standing rules.
    # Inputs identifier/day/kind: Employee ID, date, shift type.
    def available(self, identifier, day, kind):
        # - Rows returned by database.
        # - Comprehension: Build collection using loop.
        rows = [r for r in self.requests if int(r["employeeId"]) == identifier and in_range(r, day)
                and r["type"] in {"Dovolená", "Nedostupnost", "Dostupnost"}]
        # - Comprehension: Build collection using loop.
        explicit = [r for r in rows if not r.get("recurring")]
        # - Specific dates override repeated availability.
        if explicit:
            # - Rows returned by database.
            rows = explicit
        # - Comprehension: Build collection using loop.
        matching = [r for r in rows if not r.get("recurring") or day.weekday() in r.get("recurringDays", [])]
        for row in matching:
            if row["type"] in {"Dovolená", "Nedostupnost"} and row.get("shiftType", "both") in {kind, "both"}:
                # - Return the prepared result.
                return False
        # - Comprehension: Build collection using loop.
        allowed = [r for r in rows if r["type"] == "Dostupnost"]
        # - Return the prepared result.
        return not allowed or any(r in matching and r.get("shiftType", "both") in {kind, "both"} for r in allowed)

    # === Method: coverage ===
    # Resolves weekday/weekend staffing or the shared base profile.
    # Inputs day/kind: Calendar date and shift type.
    def coverage(self, day, kind):
        category = "weekends" if day.weekday() >= 5 else "weekdays"
        profiles = self.settings.get("coverageProfiles", [])
        if profiles:
            # - Return the prepared result.
            return next(row for row in profiles if row["dayKind"] == category and row["shiftType"] == kind)
        # - Return the prepared result.
        return dict(total=self.settings[kind + "Total"], doctors=self.settings[kind + "Doctors"],
                    nurses=self.settings[kind + "Nurses"], qualification=self.settings.get("qualification"),
                    qualificationCount=self.settings.get("qualification" + kind.title(), 0))

    # === Method: effective ===
    # Combines global and employee limits without losing explicit zero or False.
    # Inputs employee/day/scope: Employee DTO, date, week/period.
    def effective(self, employee, day, scope):
        settings = self.settings
        # - Prepared output for caller.
        # - Comprehension: Build collection using loop.
        result = {key: settings.get(key) for key in FLAGS}
        # - Merge the selected mapping values.
        # - Comprehension: Build collection using loop.
        result.update({key: None for key in NUMERIC})
        global_rules = settings.get("limitRules", [])
        # - Check the applicable configured limit.
        if not global_rules and settings.get("limitScope", "week") == scope:
            # - Merge the selected mapping values.
            # - Comprehension: Build collection using loop.
            result.update({key: settings.get(key) for key in NUMERIC})
        # - Rules matching the current date.
        # - Comprehension: Build collection using loop.
        active = [r for r in global_rules if r["scope"] == scope and in_range(r, day)]
        active.sort(key=lambda r: bool(r.get("from")))
        # - Effective inclusive rule interval.
        bounds = (None, None)
        for rule in active:
            # - Merge the selected mapping values.
            # - Comprehension: Build collection using loop.
            result.update({key: rule.get(key) for key in NUMERIC})
            # - Merge the selected mapping values.
            # - Comprehension: Build collection using loop.
            result.update({key: rule[key] for key in FLAGS if rule.get(key) is not None})
            if rule.get("from"):
                # - Effective inclusive rule interval.
                bounds = (rule["from"], rule["to"])
        if scope == "week":
            for source, target in (("minShifts", "minTotal"), ("maxShifts", "maxTotal"), ("maxHours", "maxHours")):
                # - Check whether data is missing.
                if employee.get(source) is not None:
                    result[target] = employee[source]
        # - Active employee-specific limit rules.
        # - Comprehension: Build collection using loop.
        individual = [r for r in employee.get("limitRules", []) if r["scope"] == scope and in_range(r, day)]
        individual.sort(key=lambda r: bool(r.get("from")))
        for rule in individual:
            # - Merge the selected mapping values.
            # - Comprehension: Build collection using loop.
            result.update({key: rule[key] for key in (*NUMERIC, *FLAGS) if rule.get(key) is not None})
            if rule.get("from"):
                # - Effective inclusive rule interval.
                bounds = (rule["from"], rule["to"])
        # - Return the prepared result.
        return result, bounds

    # === Method: relations ===
    # Resolves active colleague groups and temporary suspensions for one shift.
    # Inputs employee/day/kind: Employee DTO, date, shift type.
    def relations(self, employee, day, kind):
        # - Counters grouped by active limits.
        # - Comprehension: Build collection using loop.
        groups = {("blocked", (int(identifier),)) for identifier in employee.get("blockedIds", [])}
        required = tuple(sorted(map(int, employee.get("requiredIds", []))))
        if required:
            # - Queue record for database saving.
            groups.add(("required", required))
        # - Comprehension: Build collection using loop.
        rules = [r for r in employee.get("cooperationRules", []) if in_range(r, day)
                 and day.weekday() in r.get("weekdays", list(range(7))) and r.get("shiftType", "both") in {kind, "both"}]
        rules.sort(key=lambda r: bool(r.get("from")))
        for rule in rules:
            colleagues = tuple(sorted(map(int, rule["colleagueIds"])))
            # - Comprehension: Build collection using loop.
            keys = [("blocked", (identifier,)) for identifier in colleagues] if rule["relationType"] == "blocked" else [("required", colleagues)]
            for key in keys:
                if rule.get("enabled", True):
                    # - Queue record for database saving.
                    groups.add(key)
                else:
                    # - Remove this relation when present.
                    groups.discard(key)
        # - Return the prepared result.
        return groups

    # === Method: valid_shift ===
    # Checks exact staffing, availability, profession minima, and cooperation.
    # Inputs day/kind/identifiers: Date, shift type, candidate employee IDs.
    def valid_shift(self, day, kind, identifiers):
        # - Unique assigned employee identifiers.
        members = set(identifiers)
        # - Resolved staffing requirements.
        profile = self.coverage(day, kind)
        if len(members) != len(identifiers) or len(members) != profile["total"]:
            # - Return the prepared result.
            return False
        # - Check date or interval conditions.
        if any(identifier not in self.employees or not self.available(identifier, day, kind) for identifier in members):
            # - Return the prepared result.
            return False
        # - Comprehension: Build collection using loop.
        doctors = [self.employees[i] for i in members if self.employees[i]["professionType"] == "doctor"]
        # - Comprehension: Build collection using loop.
        nurses = [self.employees[i] for i in members if self.employees[i]["professionType"] == "nurse"]
        if len(doctors) < profile["doctors"] or len(nurses) < profile["nurses"]:
            # - Return the prepared result.
            return False
        if sum(profile.get("qualification") in row.get("qualifications", []) for row in doctors) < profile.get("qualificationCount", 0):
            # - Return the prepared result.
            return False
        for identifier in members:
            for relation, colleagues in self.relations(self.employees[identifier], day, kind):
                if relation == "blocked":
                    for colleague in members.intersection(colleagues):
                        # - A suspension affects both endpoints.
                        suspended = any(not rule.get("enabled", True) and rule["relationType"] == "blocked"
                            and str(other) in rule["colleagueIds"] and in_range(rule, day)
                            and day.weekday() in rule.get("weekdays", list(range(7)))
                            and rule.get("shiftType", "both") in {kind, "both"}
                            for owner, other in ((identifier, colleague), (colleague, identifier))
                            for rule in self.employees[owner].get("cooperationRules", []))
                        if not suspended:
                            # - Return the prepared result.
                            return False
                if relation == "required" and not members.intersection(colleagues):
                    # - Return the prepared result.
                    return False
        # - Return the prepared result.
        return True

    # === Method: valid ===
    # Applies identical limits to complete schedules and partial search branches.
    # Inputs candidate/complete: Assignments and final-minimum-check flag.
    def valid(self, candidate, complete=True):
        # - Check date or interval conditions.
        if complete and set(candidate) != self.key_set:
            # - Return the prepared result.
            return False
        # - Check date or interval conditions.
        if any(key not in self.key_set or not self.valid_shift(*key, ids) for key, ids in candidate.items()):
            # - Return the prepared result.
            return False
        for identifier, employee in self.employees.items():
            # - Assigned employee shift timeline.
            events = sorted([(day, kind) for (day, kind), ids in candidate.items() if identifier in ids]
                            + [(day, kind) for day, kind, person in self.context if person == identifier])
            # - Counters grouped by active limits.
            groups = {}
            for day in self.dates:
                # - Comprehension: Build collection using loop.
                worked = [kind for d, kind in events if d == day]
                for scope in ("week", "period"):
                    limits, bounds = self.effective(employee, day, scope)
                    week = day.isocalendar()[:2] if scope == "week" else None
                    # - Lookup key for grouped values.
                    key = (scope, week, bounds)
                    if key not in groups:
                        groups[key] = [limits, 0, 0]
                    group = groups[key]
                    group[1] += worked.count("day")
                    group[2] += worked.count("night")
                    # - Check the applicable configured limit.
                    if limits.get("noDouble") and len(worked) > 1:
                        # - Return the prepared result.
                        return False
                    # - Check the applicable configured limit.
                    if limits.get("noDayAfterNight") and "day" in worked and (day - timedelta(days=1), "night") in events:
                        # - Return the prepared result.
                        return False
            for (scope, week, bounds), (limits, days, nights) in groups.items():
                # - Calendar weeks cross month boundaries.
                if scope == "week":
                    neighboring = [(day, kind) for day, kind, person in self.context
                        if person == identifier and day.isocalendar()[:2] == week
                        and (not bounds[0] or bounds[0] <= day.isoformat() <= bounds[1])]
                    days += sum(kind == "day" for day, kind in neighboring)
                    nights += sum(kind == "night" for day, kind in neighboring)
                for kind, count in (("Day", days), ("Night", nights), ("Total", days + nights)):
                    # - Check whether data is missing.
                    if limits.get("max" + kind) is not None and count > limits["max" + kind]:
                        # - Return the prepared result.
                        return False
                    # - Check whether data is missing.
                    if complete and limits.get("min" + kind) is not None and count < limits["min" + kind]:
                        # - Return the prepared result.
                        return False
                # - Check whether data is missing.
                if limits.get("maxHours") is not None and (days + nights) * 12 > limits["maxHours"]:
                    # - Return the prepared result.
                    return False
            previous_end, previous_day = None, None
            # - Comprehension: Build collection using loop.
            worked_days = sorted({day for day, kind in events})
            # - Comprehension: Build collection using loop.
            night_days = sorted({day for day, kind in events if kind == "night"})
            for day, kind in events:
                start = day.toordinal() * 24 + (7 if kind == "day" else 19)
                for scope in ("week", "period"):
                    limits, _ = self.effective(employee, day, scope)
                    # - Check whether data is missing.
                    relevant = day in self.date_set or previous_day in self.date_set
                    if relevant and previous_end is not None and limits.get("restEnabled") and start - previous_end < limits.get("restHours", 12):
                        # - Return the prepared result.
                        return False
                    if kind == "day" and limits.get("noDayAfterNight") and (day - timedelta(days=1), "night") in events and (day in self.date_set or day - timedelta(days=1) in self.date_set):
                        return False
                previous_end = start + 12
                previous_day = day
            for days, field in ((worked_days, "maxConsecutiveDays"), (night_days, "maxConsecutiveNights")):
                run, previous, changed = 0, None, False
                for day in days:
                    continues = previous and day - previous == timedelta(days=1)
                    run = run + 1 if continues else 1
                    changed = (changed if continues else False) or day in self.date_set
                    for scope in ("week", "period"):
                        limits, _ = self.effective(employee, day, scope)
                        # - Check whether data is missing.
                        if changed and limits.get(field) is not None and run > limits[field]:
                            # - Return the prepared result.
                            return False
                    previous = day
        # - Return the prepared result.
        return True

    # === Method: choices ===
    # Generates combinations in preference order without excluding valid alternatives.
    # Inputs day/kind: Date and shift type.
    def choices(self, day, kind):
        # === Method: score ===
        # Orders candidates using non-binding employee preferences.
        # Input identifier: Value supplied by caller.
        def score(identifier):
            # - Return the prepared result.
            return sum(1 for r in self.requests if int(r["employeeId"]) == identifier and in_range(r, day)
                       and (not r.get("recurring") or day.weekday() in r.get("recurringDays", []))
                       and r["type"] == ("Preference denní" if kind == "day" else "Preference noční")) + sum(
                           1 for r in self.requests if r["type"] == "Preferovaná spolupráce"
                           and r.get("colleagueId") == str(identifier) and in_range(r, day)
                           and (not r.get("recurring") or day.weekday() in r.get("recurringDays", [])))
        # - Selected employee identifiers.
        ids = sorted((i for i in self.employees if self.available(i, day, kind)), key=lambda i: (-score(i), i))
        # - Return the prepared result.
        return combinations(ids, self.coverage(day, kind)["total"])


# === Method: search ===
# Enumerates disjoint search branches for one real worker process.
# Inputs snapshot/partition/checkpoint: Saved data, worker tuple, control callback.
def search(snapshot, partition=(0, 1), checkpoint=None):
    rules = Rules(snapshot)
    worker, count = partition
    split, branches = 0, 1
    for day, kind in rules.keys:
        available = sum(rules.available(i, day, kind) for i in rules.employees)
        total = rules.coverage(day, kind)["total"]
        branches *= comb(available, total) if available >= total else 0
        split += 1
        if branches >= count * 4 or split >= 8:
            break
    # - Candidate employee assignments.
    candidate = {}

    # === Method: visit ===
    # Walks one search tree and prunes invalid partial schedules.
    # Inputs index/rank: Shift position and unique prefix rank.
    def visit(index, rank):
        if checkpoint:
            checkpoint()
        if index == split and rank % count != worker:
            # - Return the prepared result.
            return
        if index == len(rules.keys):
            # - Check date or interval conditions.
            if rules.valid(candidate):
                # - Yield one complete valid schedule.
                # - Comprehension: Build collection using loop.
                yield {key: list(ids) for key, ids in candidate.items()}
            # - Return the prepared result.
            return
        day, kind = rules.keys[index]
        available = sum(rules.available(i, day, kind) for i in rules.employees)
        radix = comb(available, rules.coverage(day, kind)["total"]) if available >= rules.coverage(day, kind)["total"] else 1
        for number, ids in enumerate(rules.choices(day, kind)):
            if checkpoint:
                checkpoint()
            candidate[day, kind] = ids
            # - Check date or interval conditions.
            if rules.valid(candidate, False):
                yield from visit(index + 1, rank * max(radix, 1) + number)
            del candidate[day, kind]
    yield from visit(0, 0)
