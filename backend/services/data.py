"""Shared database projections and transaction guards for business services."""

from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import delete, or_, select, text, update

from models import (
    Assignment, CooperationMember, CooperationRule, CoverageProfile, Employee,
    EmployeeLink, EmployeeQualification, EmployeeRequest, GenerationJob,
    GenerationWorker, LimitRule, PlanningPeriod, Qualification, Schedule,
    Settings, Shift, Swap, SwapCandidate, User,
)
from planning_schemas import CooperationRuleInput, CoverageProfileInput, LimitRuleInput
from schemas import (
    EmployeeResponse, JobResponse, PublicEmployeeResponse, RequestResponse,
    ScheduleResponse, SettingsPayload, ShiftResponse, SwapResponse,
)

# - Frontend labels and database categories.
REQUEST_KINDS = {
    "Dovolená": "vacation", "Dostupnost": "available",
    "Nedostupnost": "unavailable", "Preference denní": "prefer_day",
    "Preference noční": "prefer_night", "Preferovaná spolupráce": "prefer_colleague",
}


# === Method: lock_inputs ===
# Serializes business mutations before reading data used for validation.
# Input db: Open session from caller.
def lock_inputs(db):
    # - PostgreSQL releases lock on transaction end.
    if db.get_bind().dialect.name == "postgresql":
        # - Execute prepared SQL statement.
        db.execute(text("SELECT pg_advisory_xact_lock(2026010101)"))


# === Method: today ===
# Returns the current calendar date in the application's timezone.
# Inputs: No caller arguments.
def today():
    # - Use Prague calendar boundaries.
    return datetime.now(ZoneInfo("Europe/Prague")).date()


# === Method: manager ===
# Checks the authenticated account supplied by the calling router.
# Input actor: Authenticated User from caller.
def manager(actor):
    # - Reject inactive or unauthorized accounts.
    if not actor.is_active or actor.role != "manager":
        # - Reject invalid operation or input.
        raise HTTPException(403, "Tato akce je dostupná jen vedení.")


# === Method: staff ===
# Checks the authenticated employee supplied by the calling router.
# Input actor: Authenticated User from caller.
def staff(actor):
    # - Reject inactive or unauthorized accounts.
    if not actor.is_active or actor.role != "staff":
        # - Reject invalid operation or input.
        raise HTTPException(403, "Tato akce je dostupná jen zaměstnancům.")


# === Method: stale ===
# Marks active calculations without changing their saved input snapshots.
# Input db: Open session from caller.
def stale(db):
    # - Include paused calculations too.
    db.execute(update(GenerationJob).where(
        GenerationJob.status.in_(("running", "paused"))
    ).values(stale=True))


# === Method: validated ===
# Converts merged service data into a schema or an HTTP validation error.
# Inputs schema/values: Schema and data from caller.
def validated(schema, values):
    try:
        # - Revalidate complete merged input.
        return schema.model_validate(values)
    except ValidationError:
        # - Avoid echoing passwords or input.
        raise HTTPException(422, "Neplatná nebo rozporná vstupní data.") from None


# === Method: qualification_id ===
# Finds or creates a qualification within the caller's transaction.
# Inputs db/name: Open session and qualification text.
def qualification_id(db, name):
    if not name:
        # - Return the prepared result.
        return None
    # - Resolve stored qualification name.
    record = db.scalar(select(Qualification).where(Qualification.name == name))
    # - Check whether data is missing.
    if record is None:
        record = Qualification(name=name)
        # - Queue record for database saving.
        db.add(record)
        # - Obtain identifier without committing.
        db.flush()
    # - Return the prepared result.
    return record.id


# === Method: limit_dto ===
# Converts a stored limit row into the existing API schema.
# Input row: LimitRule loaded by caller.
def limit_dto(row):
    # - Return the prepared result.
    # - Comprehension: Build collection using loop.
    return LimitRuleInput(**{
        key: getattr(row, key) for key in LimitRuleInput.model_fields
    })


# === Method: employees ===
# Loads employee data and includes private fields only for management.
# Inputs db/private: Session and explicit visibility flag.
def employees(db, private=False):
    # - Read shared account/employee identifiers.
    rows = db.execute(select(User, Employee).join(
        Employee, Employee.user_id == User.id
    ).where(User.role == "staff").order_by(User.full_name, User.id)).all()
    qualifications = defaultdict(list)
    for identifier, name in db.execute(select(
        EmployeeQualification.employee_id, Qualification.name
    ).join(Qualification, Qualification.id == EmployeeQualification.qualification_id)
      .order_by(Qualification.name)):
        # - Append one item to list.
        qualifications[identifier].append(name)
    links = defaultdict(lambda: {"blocked": set(), "required": set()})
    # - Effective limits for this date.
    limits = defaultdict(list)
    cooperation = defaultdict(list)
    if private:
        for row in db.scalars(select(EmployeeLink)):
            # - Queue record for database saving.
            links[row.employee_id][row.relation_type].add(str(row.colleague_id))
        for row in db.scalars(select(LimitRule).where(LimitRule.employee_id.is_not(None)).order_by(LimitRule.id)):
            # - Append one item to list.
            limits[row.employee_id].append(limit_dto(row))
        # - Unique assigned employee identifiers.
        members = defaultdict(list)
        for row in db.scalars(select(CooperationMember).order_by(CooperationMember.colleague_id)):
            # - Append one item to list.
            members[row.rule_id].append(str(row.colleague_id))
        for row in db.scalars(select(CooperationRule).order_by(CooperationRule.id)):
            # - Append one item to list.
            cooperation[row.employee_id].append(CooperationRuleInput(
                relation_type=row.relation_type, enabled=row.enabled,
                from_date=row.from_date, to_date=row.to_date,
                colleague_ids=members[row.id], shift_type=row.shift_type,
                # - Comprehension: Build collection using loop.
                weekdays=[day for day in range(7) if row.weekdays_mask & (1 << day)],
            ))
    # - Prepared output for caller.
    result = []
    for user, employee in rows:
        public = PublicEmployeeResponse(
            id=str(user.id), name=user.full_name, profession=employee.profession,
            profession_type=employee.profession_type, active=user.is_active,
            qualifications=qualifications[user.id],
        )
        if private:
            # - Append one item to list.
            result.append(EmployeeResponse(
                **public.model_dump(), email=user.email,
                min_shifts=employee.min_shifts, max_shifts=employee.max_shifts,
                max_hours=employee.max_hours,
                blocked_ids=sorted(links[user.id]["blocked"], key=int),
                required_ids=sorted(links[user.id]["required"], key=int),
                limit_rules=limits[user.id], cooperation_rules=cooperation[user.id],
            ))
        else:
            # - Append one item to list.
            result.append(public)
    # - Return the prepared result.
    return result


# === Method: settings ===
# Loads actual saved settings; absent configuration stays absent.
# Input db: Open session from caller.
def settings(db):
    # - Selected database record.
    row = db.get(Settings, 1)
    # - Check whether data is missing.
    if row is None:
        # - Return the prepared result.
        return None
    excluded = {"qualification", "coverage_profiles", "limit_rules"}
    # - Validated values for persistence.
    # - Comprehension: Build collection using loop.
    values = {key: getattr(row, key) for key in SettingsPayload.model_fields if key not in excluded}
    values["qualification"] = db.scalar(select(Qualification.name).where(Qualification.id == row.qualification_id)) if row.qualification_id else None
    profiles = []
    for profile in db.scalars(select(CoverageProfile).order_by(CoverageProfile.day_kind, CoverageProfile.shift_type)):
        # - Append one item to list.
        profiles.append(CoverageProfileInput(
            day_kind=profile.day_kind, shift_type=profile.shift_type,
            total=profile.total, doctors=profile.doctors, nurses=profile.nurses,
            qualification_count=profile.qualification_count,
            qualification=db.scalar(select(Qualification.name).where(Qualification.id == profile.qualification_id)) if profile.qualification_id else None,
        ))
    # - Return the prepared result.
    # - Comprehension: Build collection using loop.
    return SettingsPayload(**values, coverage_profiles=profiles, limit_rules=[
        limit_dto(rule) for rule in db.scalars(select(LimitRule).where(LimitRule.employee_id.is_(None)).order_by(LimitRule.id))
    ])


# === Method: request_dto ===
# Maps one stored request back to its frontend label and string IDs.
# Input row: EmployeeRequest loaded by caller.
def request_dto(row):
    # - Return the prepared result.
    return RequestResponse(
        id=str(row.id), employee_id=str(row.employee_id),
        request_type=next(label for label, kind in REQUEST_KINDS.items() if kind == row.kind),
        from_date=row.from_date, to_date=row.to_date, shift_type=row.shift_type,
        status=row.status, colleague_id=str(row.colleague_id) if row.colleague_id else None,
        recurring=row.recurring, recurring_days=row.recurring_days,
        reviewed_by=str(row.reviewed_by) if row.reviewed_by else None,
        reviewed_at=row.reviewed_at,
    )


# === Method: schedule_dto ===
# Builds a schedule response with its dates and actual assignments.
# Inputs db/row: Session and stored Schedule.
def schedule_dto(db, row):
    assigned = defaultdict(list)
    for shift_id, employee_id in db.execute(select(Assignment.shift_id, Assignment.employee_id).join(Shift, Shift.id == Assignment.shift_id).where(Shift.schedule_id == row.id).order_by(Assignment.employee_id)):
        # - Append one item to list.
        assigned[shift_id].append(str(employee_id))
    # - Selected database planning period.
    period = db.get(PlanningPeriod, row.period_month)
    # - Return the prepared result.
    return ScheduleResponse(
        id=str(row.id), month=row.period_month.strftime("%Y-%m"), name=row.name,
        status=row.status, from_date=period.from_date, to_date=period.to_date,
        # - Comprehension: Build collection using loop.
        shifts=[ShiftResponse(id=str(shift.id), date=shift.shift_date, type=shift.type,
                              employee_ids=assigned[shift.id]) for shift in db.scalars(
            select(Shift).where(Shift.schedule_id == row.id).order_by(Shift.shift_date, Shift.type))],
    )


# === Method: job_dto ===
# Calculates progress from committed worker counters.
# Inputs db/row: Session and stored GenerationJob.
def job_dto(db, row):
    # - Persisted progress for all workers.
    workers = list(db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == row.id).order_by(GenerationWorker.worker_no)))
    # - Return the prepared result.
    return JobResponse(
        id=str(row.id), month=row.period_month.strftime("%Y-%m"), mode=row.mode,
        processes=row.processes, status=row.status, found=sum(w.found for w in workers),
        target=row.solution_limit if row.mode == "LIMIT" else None,
        # - Restore the persisted timeout option.
        timeout=row.timeout_seconds if row.mode == "TIMEOUT" else None,
        stale=row.stale, reason=row.reason,
        # - Comprehension: Build collection using loop.
        workers=[dict(id=w.worker_no, status=w.status, found=w.found) for w in workers],
    )


# === Method: swap_dto ===
# Preserves recipient/shift pairing and limits management history to accepted pairs.
# Inputs db/row/private: Session, exchange, management flag.
def swap_dto(db, row, private):
    candidates = list(db.scalars(select(SwapCandidate).where(SwapCandidate.swap_id == row.id).order_by(SwapCandidate.position)))
    # - Comprehension: Build collection using loop.
    visible = [c for c in candidates if c.status == "accepted"] if private else candidates
    # - Return the prepared result.
    return SwapResponse(
        id=str(row.id), sender_id=str(row.sender_id), offered_shift_id=str(row.offered_shift_id),
        # - Comprehension: Build collection using loop.
        recipient_ids=[str(c.recipient_id) for c in visible],
        # - Comprehension: Build collection using loop.
        target_shift_ids=[str(c.target_shift_id) for c in visible],
        # - Comprehension: Build collection using loop.
        declined_ids=[str(c.recipient_id) for c in visible if c.status == "rejected"], status=row.status,
    )


# === Method: check_rules ===
# Rejects conflicting dated limits before replacing stored rules.
# Input rules: Validated limits from caller.
def check_rules(rules, global_rules=False):
    for index, first in enumerate(rules):
        for second in rules[index + 1:]:
            # - Dated overrides may replace standing rules.
            if first.scope != second.scope or bool(first.from_date) != bool(second.from_date):
                continue
            # - Check date or interval conditions.
            if first.from_date and (first.to_date < second.from_date or second.to_date < first.from_date):
                continue
            # - Check date or interval conditions.
            if first.from_date and (first.from_date, first.to_date) != (second.from_date, second.to_date):
                # - Reject invalid operation or input.
                raise HTTPException(422, "Datované limity stejného rozsahu se nesmí překrývat.")
            if global_rules and first.model_dump() != second.model_dump():
                # - Reject invalid operation or input.
                raise HTTPException(422, "Slouč překrývající se globální limity do jednoho pravidla.")
            shared = set(first.model_dump(exclude_none=True)) & set(second.model_dump(exclude_none=True)) - {"scope", "from_date", "to_date"}
            if any(getattr(first, key) != getattr(second, key) for key in shared):
                # - Reject invalid operation or input.
                raise HTTPException(422, "Překrývající se limity mají rozporné hodnoty.")


# === Method: replace_limits ===
# Replaces one owner's limit rules inside the caller's transaction.
# Inputs db/rules/employee_id: Session, validated rules, optional owner.
def replace_limits(db, rules, employee_id=None):
    # - Reject conflicting overlapping limit rules.
    check_rules(rules, employee_id is None)
    # - SQL condition selecting rule owner.
    condition = LimitRule.employee_id.is_(None) if employee_id is None else LimitRule.employee_id == employee_id
    # - Execute prepared SQL statement.
    db.execute(delete(LimitRule).where(condition))
    for rule in rules:
        # - Queue record for database saving.
        db.add(LimitRule(employee_id=employee_id, **rule.model_dump()))


# === Method: replace_employee_relations ===
# Replaces qualification and cooperation links after validating colleague IDs.
# Inputs db/identifier/data: Session, employee ID, complete EmployeeCreate.
def replace_employee_relations(db, identifier, data):
    identifiers = set(map(int, data.blocked_ids + data.required_ids))
    for rule in data.cooperation_rules:
        # - Merge the selected mapping values.
        identifiers.update(map(int, rule.colleague_ids))
    if identifier in identifiers:
        # - Reject invalid operation or input.
        raise HTTPException(422, "Zaměstnanec nemůže odkazovat sám na sebe.")
    # - Previously stored linked identifiers.
    existing = set(db.scalars(select(Employee.user_id).where(Employee.user_id.in_(identifiers))))
    if existing != identifiers:
        # - Reject invalid operation or input.
        raise HTTPException(422, "Vybraný kolega neexistuje.")
    # - Validate limits before deleting data.
    check_rules(data.limit_rules)
    for index, first in enumerate(data.cooperation_rules):
        for second in data.cooperation_rules[index + 1:]:
            # - Standing relations allow dated overrides.
            if bool(first.from_date) != bool(second.from_date):
                continue
            # - Check date or interval conditions.
            if first.from_date and (first.to_date < second.from_date or second.to_date < first.from_date):
                continue
            # - Check date or interval conditions.
            if not set(first.weekdays).intersection(second.weekdays) or first.shift_type != second.shift_type and "both" not in {first.shift_type, second.shift_type}:
                continue
            same = first.relation_type == second.relation_type and set(first.colleague_ids) == set(second.colleague_ids)
            blocked = set(first.colleague_ids if first.relation_type == "blocked" else second.colleague_ids)
            required = set(first.colleague_ids if first.relation_type == "required" else second.colleague_ids)
            conflict = first.enabled and second.enabled and first.relation_type != second.relation_type and required.issubset(blocked)
            if same and first.enabled != second.enabled or conflict:
                # - Reject invalid operation or input.
                raise HTTPException(422, "Překrývající se pravidla spolupráce si odporují.")
    # - Execute prepared SQL statement.
    db.execute(delete(EmployeeQualification).where(EmployeeQualification.employee_id == identifier))
    for name in data.qualifications:
        # - Queue record for database saving.
        db.add(EmployeeQualification(employee_id=identifier, qualification_id=qualification_id(db, name)))
    # - Execute prepared SQL statement.
    db.execute(delete(EmployeeLink).where(EmployeeLink.employee_id == identifier))
    for relation, colleagues in (("blocked", data.blocked_ids), ("required", data.required_ids)):
        for colleague in colleagues:
            # - Queue record for database saving.
            db.add(EmployeeLink(employee_id=identifier, colleague_id=int(colleague), relation_type=relation))
    # - Replace validated stored limit rules.
    replace_limits(db, data.limit_rules, identifier)
    rule_ids = select(CooperationRule.id).where(CooperationRule.employee_id == identifier)
    # - Execute prepared SQL statement.
    db.execute(delete(CooperationMember).where(CooperationMember.rule_id.in_(rule_ids)))
    # - Execute prepared SQL statement.
    db.execute(delete(CooperationRule).where(CooperationRule.employee_id == identifier))
    for rule in data.cooperation_rules:
        # - Database row prepared for saving.
        stored = CooperationRule(
            employee_id=identifier, **rule.model_dump(exclude={"colleague_ids", "weekdays"}),
            weekdays_mask=sum(1 << day for day in rule.weekdays),
        )
        # - Queue record for database saving.
        db.add(stored)
        # - Send changes; keep transaction open.
        db.flush()
        for colleague in rule.colleague_ids:
            # - Queue record for database saving.
            db.add(CooperationMember(rule_id=stored.id, colleague_id=int(colleague)))
