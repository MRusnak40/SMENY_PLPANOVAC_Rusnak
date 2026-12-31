"""PostgreSQL models for the current frontend contract.

API serializers must map integer IDs to strings, full_name to name, and manager
to admin. Services must enforce permissions, cross-table planning rules and
atomic swap acceptance. Importing this module does not create database tables.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="staff",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('staff', 'manager')",
            name="ck_users_role",
        ),
        Index(
            "uq_users_email_lower",
            func.lower(email),
            unique=True,
        ),
    )


class Employee(Base):
    __tablename__ = "employees"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True,
    )

    profession: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    profession_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    min_shifts: Mapped[int | None] = mapped_column(
        nullable=True,
    )

    max_shifts: Mapped[int | None] = mapped_column(
        nullable=True,
    )

    max_hours: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "profession_type IN ('doctor', 'nurse')",
            name="ck_employees_profession_type",
        ),
        CheckConstraint(
            "min_shifts >= 0 AND max_shifts >= 0 AND max_hours >= 0",
            name="ck_employees_nonnegative_limits",
        ),
        CheckConstraint(
            "min_shifts <= max_shifts",
            name="ck_employees_shift_range",
        ),
    )


class Qualification(Base):
    __tablename__ = "qualifications"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        unique=True,
    )

    __table_args__ = (
        CheckConstraint(
            "length(btrim(name)) > 0",
            name="ck_qualifications_name_not_blank",
        ),
    )


class EmployeeQualification(Base):
    __tablename__ = "employee_qualifications"

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"),
        primary_key=True,
    )

    qualification_id: Mapped[int] = mapped_column(
        ForeignKey("qualifications.id"),
        primary_key=True,
    )


class EmployeeLink(Base):
    """Services must treat blocks symmetrically and required links as ANY, not ALL."""

    __tablename__ = "employee_links"

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"),
        primary_key=True,
    )

    colleague_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"),
        primary_key=True,
    )

    relation_type: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "employee_id <> colleague_id",
            name="ck_employee_links_distinct_employees",
        ),
        CheckConstraint(
            "relation_type IN ('blocked', 'required')",
            name="ck_employee_links_relation_type",
        ),
    )


class EmployeeRequest(Base):
    """One model covers all six request types shown by the frontend.

    The API must normalize irrelevant colleague/days fields and deduplicate
    weekdays. Which pending/recorded requests constrain generation is a service
    policy to confirm before implementing the scheduling engine.
    """

    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    from_date: Mapped[date] = mapped_column(nullable=False)
    to_date: Mapped[date] = mapped_column(nullable=False)
    shift_type: Mapped[str] = mapped_column(
        String(5), nullable=False, server_default="both"
    )
    status: Mapped[str] = mapped_column(
        String(8), nullable=False, server_default="draft"
    )
    colleague_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.user_id"), nullable=True
    )
    recurring: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    # Monday is 0 and Sunday is 6, matching Request.recurringDays.
    recurring_days: Mapped[list[int]] = mapped_column(
        MutableList.as_mutable(ARRAY(Integer)),
        nullable=False,
        default=list,
        server_default=text("'{}'::integer[]"),
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "kind IN ('vacation', 'available', 'unavailable', "
            "'prefer_day', 'prefer_night', 'prefer_colleague')",
            name="ck_requests_kind",
        ),
        CheckConstraint("from_date <= to_date", name="ck_requests_date_range"),
        CheckConstraint(
            "shift_type IN ('day', 'night', 'both')",
            name="ck_requests_shift_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'pending', 'recorded', 'approved', 'rejected')",
            name="ck_requests_status",
        ),
        CheckConstraint(
            "(kind = 'prefer_colleague' AND colleague_id IS NOT NULL) OR "
            "(kind <> 'prefer_colleague' AND colleague_id IS NULL)",
            name="ck_requests_colleague_kind",
        ),
        CheckConstraint(
            "colleague_id IS NULL OR colleague_id <> employee_id",
            name="ck_requests_distinct_colleague",
        ),
        CheckConstraint(
            "array_position(recurring_days, NULL) IS NULL AND "
            "recurring_days <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::integer[]",
            name="ck_requests_weekday_values",
        ),
        CheckConstraint(
            "(recurring AND cardinality(recurring_days) > 0) OR "
            "(NOT recurring AND cardinality(recurring_days) = 0)",
            name="ck_requests_recurrence",
        ),
    )


class Settings(Base):
    """Base settings; CoverageProfile and LimitRule store advanced configuration."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(
        primary_key=True, autoincrement=False, default=1, server_default="1"
    )
    day_total: Mapped[int] = mapped_column(nullable=False)
    night_total: Mapped[int] = mapped_column(nullable=False)
    day_doctors: Mapped[int] = mapped_column(nullable=False)
    night_doctors: Mapped[int] = mapped_column(nullable=False)
    day_nurses: Mapped[int] = mapped_column(nullable=False)
    night_nurses: Mapped[int] = mapped_column(nullable=False)
    cutoff_days: Mapped[int] = mapped_column(nullable=False)
    coverage: Mapped[str] = mapped_column(String(8), nullable=False)
    limit_scope: Mapped[str] = mapped_column(String(6), nullable=False)
    min_day: Mapped[int] = mapped_column(nullable=False)
    max_day: Mapped[int] = mapped_column(nullable=False)
    min_night: Mapped[int] = mapped_column(nullable=False)
    max_night: Mapped[int] = mapped_column(nullable=False)
    min_total: Mapped[int] = mapped_column(nullable=False)
    max_total: Mapped[int] = mapped_column(nullable=False)
    max_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    max_consecutive_days: Mapped[int] = mapped_column(nullable=False)
    max_consecutive_nights: Mapped[int] = mapped_column(nullable=False)
    rest_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    rest_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    no_double: Mapped[bool] = mapped_column(Boolean, nullable=False)
    no_day_after_night: Mapped[bool] = mapped_column(Boolean, nullable=False)
    qualification_id: Mapped[int | None] = mapped_column(
        ForeignKey("qualifications.id"), nullable=True
    )
    qualification_day: Mapped[int] = mapped_column(nullable=False)
    qualification_night: Mapped[int] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint("id = 1", name="ck_settings_singleton"),
        CheckConstraint(
            "coverage IN ('weekdays', 'weekends')", name="ck_settings_coverage"
        ),
        CheckConstraint(
            "limit_scope IN ('week', 'period')", name="ck_settings_limit_scope"
        ),
        CheckConstraint(
            "day_total BETWEEN 0 AND 100 AND night_total BETWEEN 0 AND 100 AND "
            "day_doctors BETWEEN 0 AND 100 AND night_doctors BETWEEN 0 AND 100 AND "
            "day_nurses BETWEEN 0 AND 100 AND night_nurses BETWEEN 0 AND 100",
            name="ck_settings_staffing_counts",
        ),
        CheckConstraint(
            "cutoff_days BETWEEN 0 AND 60", name="ck_settings_cutoff_days"
        ),
        CheckConstraint(
            "min_day BETWEEN 0 AND 31 AND max_day BETWEEN min_day AND 31 AND "
            "min_night BETWEEN 0 AND 31 AND max_night BETWEEN min_night AND 31 AND "
            "min_total BETWEEN 0 AND 62 AND max_total BETWEEN min_total AND 62",
            name="ck_settings_shift_limits",
        ),
        CheckConstraint(
            "max_hours BETWEEN 0 AND 744", name="ck_settings_max_hours"
        ),
        CheckConstraint(
            "max_consecutive_days BETWEEN 1 AND 31 AND "
            "max_consecutive_nights BETWEEN 1 AND 31",
            name="ck_settings_consecutive_limits",
        ),
        CheckConstraint(
            "rest_hours BETWEEN 0 AND 72 AND "
            "(NOT rest_enabled OR rest_hours >= 12)",
            name="ck_settings_rest_hours",
        ),
        CheckConstraint(
            "qualification_day BETWEEN 0 AND 100 AND "
            "qualification_night BETWEEN 0 AND 100",
            name="ck_settings_qualification_counts",
        ),
        CheckConstraint(
            "qualification_id IS NOT NULL OR "
            "(qualification_day = 0 AND qualification_night = 0)",
            name="ck_settings_qualification_selection",
        ),
    )


class PlanningPeriod(Base):
    """The API must derive planning.closed from cutoff_date in Europe/Prague.

    Confirm later whether changing cutoff_days recalculates existing periods.
    """

    __tablename__ = "planning_periods"

    month: Mapped[date] = mapped_column(primary_key=True)
    cutoff_date: Mapped[date] = mapped_column(nullable=False)
    from_date: Mapped[date | None] = mapped_column(nullable=True)
    to_date: Mapped[date | None] = mapped_column(nullable=True)
    is_selected: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "(from_date IS NULL AND to_date IS NULL) OR "
            "(from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date "
            "AND to_date - from_date < 366 AND date_trunc('month', from_date)::date = month)",
            name="ck_planning_periods_custom_range",
        ),
        CheckConstraint(
            "EXTRACT(DAY FROM month) = 1", name="ck_planning_periods_month_start"
        ),
        CheckConstraint(
            "cutoff_date <= COALESCE(from_date, month)",
            name="ck_planning_periods_cutoff_date",
        ),
        Index(
            "uq_planning_periods_selected",
            "is_selected",
            unique=True,
            postgresql_where=text("is_selected"),
        ),
    )


class GenerationJob(Base):
    """A job retains its original inputs while services mark changed inputs stale.

    Job.found is the sum of worker counters. Job.target is solution_limit for
    LIMIT mode and null otherwise. Neither derived value needs another column.
    """

    __tablename__ = "generation_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    period_month: Mapped[date] = mapped_column(
        ForeignKey("planning_periods.month"), nullable=False, index=True
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    processes: Mapped[int] = mapped_column(nullable=False)
    solution_limit: Mapped[int | None] = mapped_column(nullable=True)
    timeout_seconds: Mapped[int | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="running"
    )
    stale: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB(none_as_null=True), nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    elapsed_ms: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0"
    )
    resumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "mode IN ('UNLIMITED', 'LIMIT', 'TIMEOUT')", name="ck_generation_jobs_mode"
        ),
        CheckConstraint(
            "processes BETWEEN 1 AND 32", name="ck_generation_jobs_processes"
        ),
        CheckConstraint(
            "(mode = 'UNLIMITED' AND solution_limit IS NULL AND timeout_seconds IS NULL) OR "
            "(mode = 'LIMIT' AND solution_limit IS NOT NULL AND "
            "solution_limit BETWEEN 1 AND 100 AND timeout_seconds IS NULL) OR "
            "(mode = 'TIMEOUT' AND timeout_seconds IS NOT NULL AND "
            "timeout_seconds BETWEEN 1 AND 3600 AND solution_limit IS NULL)",
            name="ck_generation_jobs_mode_configuration",
        ),
        CheckConstraint(
            "status IN ('running', 'paused', 'completed', 'stopped', 'failed')",
            name="ck_generation_jobs_status",
        ),
        CheckConstraint(
            "jsonb_typeof(input_snapshot) = 'object'",
            name="ck_generation_jobs_snapshot_object",
        ),
        CheckConstraint("elapsed_ms >= 0", name="ck_generation_jobs_elapsed"),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at",
            name="ck_generation_jobs_finish_time",
        ),
        Index(
            "uq_generation_jobs_active",
            text("(true)"),
            unique=True,
            postgresql_where=text("status IN ('running', 'paused')"),
        ),
    )


class GenerationWorker(Base):
    __tablename__ = "generation_workers"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("generation_jobs.id"), nullable=False
    )
    worker_no: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, server_default="queued"
    )
    found: Mapped[int] = mapped_column(nullable=False, server_default="0")

    __table_args__ = (
        UniqueConstraint("job_id", "worker_no", name="uq_generation_workers_job_number"),
        CheckConstraint(
            "worker_no BETWEEN 1 AND 32", name="ck_generation_workers_number"
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'paused', 'completed', 'stopped', 'failed')",
            name="ck_generation_workers_status",
        ),
        CheckConstraint("found >= 0", name="ck_generation_workers_found"),
    )


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    period_month: Mapped[date] = mapped_column(
        ForeignKey("planning_periods.month"), nullable=False, index=True
    )
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("generation_jobs.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(
        String(9), nullable=False, server_default="draft"
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    published_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_schedules_name_not_blank"),
        CheckConstraint("status IN ('draft', 'published')", name="ck_schedules_status"),
        CheckConstraint(
            "(status = 'draft' AND published_by IS NULL AND published_at IS NULL) OR "
            "(status = 'published' AND published_by IS NOT NULL AND published_at IS NOT NULL)",
            name="ck_schedules_publication_metadata",
        ),
        CheckConstraint(
            "published_at IS NULL OR published_at >= created_at",
            name="ck_schedules_publication_time",
        ),
        Index(
            "uq_schedules_published_period",
            "period_month",
            unique=True,
            postgresql_where=text("status = 'published'"),
        ),
    )


class Shift(Base):
    """Shift times are derived from date/type using the current frontend hours."""

    __tablename__ = "shifts"

    id: Mapped[int] = mapped_column(primary_key=True)
    schedule_id: Mapped[int] = mapped_column(
        ForeignKey("schedules.id"), nullable=False
    )
    shift_date: Mapped[date] = mapped_column(nullable=False)
    type: Mapped[str] = mapped_column(String(5), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "schedule_id", "shift_date", "type", name="uq_shifts_schedule_date_type"
        ),
        CheckConstraint("type IN ('day', 'night')", name="ck_shifts_type"),
    )


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"), nullable=False)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    assigned_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("shift_id", "employee_id", name="uq_assignments_shift_employee"),
    )


class Swap(Base):
    """Ownership is recorded separately from assignments changed by acceptance."""

    __tablename__ = "swaps"

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    offered_shift_id: Mapped[int] = mapped_column(
        ForeignKey("shifts.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(9), nullable=False, server_default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'cancelled')",
            name="ck_swaps_status",
        ),
        CheckConstraint(
            "(status = 'pending' AND resolved_at IS NULL) OR "
            "(status <> 'pending' AND resolved_at IS NOT NULL)",
            name="ck_swaps_resolution_metadata",
        ),
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= created_at",
            name="ck_swaps_resolution_time",
        ),
    )


class SwapCandidate(Base):
    """Keep each recipient and target shift together, including declined offers.

    Serializers must build both ID arrays in position order. Management's
    accepted-swap history must project only the winning pair; staff history
    retains all candidates.
    """

    __tablename__ = "swap_candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    swap_id: Mapped[int] = mapped_column(ForeignKey("swaps.id"), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    target_shift_id: Mapped[int] = mapped_column(
        ForeignKey("shifts.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(9), nullable=False, server_default="pending"
    )
    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("swap_id", "recipient_id", name="uq_swap_candidates_recipient"),
        UniqueConstraint("swap_id", "position", name="uq_swap_candidates_position"),
        CheckConstraint("position >= 0", name="ck_swap_candidates_position"),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'cancelled')",
            name="ck_swap_candidates_status",
        ),
        CheckConstraint(
            "status NOT IN ('accepted', 'rejected') OR responded_at IS NOT NULL",
            name="ck_swap_candidates_response_time",
        ),
        CheckConstraint(
            "status <> 'pending' OR responded_at IS NULL",
            name="ck_swap_candidates_pending_response",
        ),
        Index(
            "uq_swap_candidates_accepted",
            "swap_id",
            unique=True,
            postgresql_where=text("status = 'accepted'"),
        ),
    )


class AuthSession(Base):
    """Short-lived opaque access tokens; raw values exist only in HttpOnly cookies."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    credential_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expiry"),
    )


class RefreshToken(Base):
    """Rotating refresh history, retained until the original family expiry.

    access_token_hash is historical: the referenced access row is removed during
    rotation, so it intentionally has no FK to auth_sessions.
    """

    __tablename__ = "refresh_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    family_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    access_token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    credential_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="ck_refresh_tokens_expiry"),
        CheckConstraint(
            "used_at IS NULL OR used_at >= created_at",
            name="ck_refresh_tokens_use_time",
        ),
        Index(
            "uq_refresh_tokens_active_family",
            "family_id",
            unique=True,
            postgresql_where=text("used_at IS NULL"),
            sqlite_where=text("used_at IS NULL"),
        ),
    )


class CoverageProfile(Base):
    """Independent staffing for weekday/weekend and day/night combinations."""

    __tablename__ = "coverage_profiles"
    day_kind: Mapped[str] = mapped_column(String(8), primary_key=True)
    shift_type: Mapped[str] = mapped_column(String(5), primary_key=True)
    total: Mapped[int] = mapped_column(nullable=False)
    doctors: Mapped[int] = mapped_column(nullable=False)
    nurses: Mapped[int] = mapped_column(nullable=False)
    qualification_id: Mapped[int | None] = mapped_column(
        ForeignKey("qualifications.id"), nullable=True
    )
    qualification_count: Mapped[int] = mapped_column(nullable=False, server_default="0")
    __table_args__ = (
        CheckConstraint(
            "day_kind IN ('weekdays', 'weekends') AND shift_type IN ('day', 'night')",
            name="ck_coverage_profiles_kind",
        ),
        CheckConstraint(
            "total BETWEEN 0 AND 100 AND doctors >= 0 AND nurses >= 0 AND doctors + nurses <= total AND qualification_count BETWEEN 0 AND total AND qualification_count + nurses <= total",
            name="ck_coverage_profiles_counts",
        ),
        CheckConstraint(
            "qualification_id IS NOT NULL OR qualification_count = 0",
            name="ck_coverage_profiles_qualification",
        ),
    )


class LimitRule(Base):
    """Global (employee_id NULL) or individual limits, optionally date bounded."""

    __tablename__ = "limit_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.user_id"), nullable=True, index=True
    )
    scope: Mapped[str] = mapped_column(String(6), nullable=False)
    from_date: Mapped[date | None] = mapped_column(nullable=True)
    to_date: Mapped[date | None] = mapped_column(nullable=True)
    min_day: Mapped[int | None] = mapped_column(nullable=True)
    max_day: Mapped[int | None] = mapped_column(nullable=True)
    min_night: Mapped[int | None] = mapped_column(nullable=True)
    max_night: Mapped[int | None] = mapped_column(nullable=True)
    min_total: Mapped[int | None] = mapped_column(nullable=True)
    max_total: Mapped[int | None] = mapped_column(nullable=True)
    max_consecutive_days: Mapped[int | None] = mapped_column(nullable=True)
    max_consecutive_nights: Mapped[int | None] = mapped_column(nullable=True)
    max_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    rest_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    rest_enabled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    no_double: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    no_day_after_night: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    __table_args__ = (
        CheckConstraint("scope IN ('week', 'period')", name="ck_limit_rules_scope"),
        CheckConstraint(
            "(from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)",
            name="ck_limit_rules_dates",
        ),
        CheckConstraint(
            "min_day >= 0 AND max_day >= 0 AND min_night >= 0 AND max_night >= 0 AND min_total >= 0 AND max_total >= 0 AND max_hours >= 0",
            name="ck_limit_rules_nonnegative",
        ),
        CheckConstraint(
            "min_day <= max_day AND min_night <= max_night AND min_total <= max_total",
            name="ck_limit_rules_ranges",
        ),
        CheckConstraint(
            "COALESCE(min_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_hours, 0) <= CASE WHEN scope = 'week' THEN 168 ELSE 8784 END",
            name="ck_limit_rules_scope_bounds",
        ),
        CheckConstraint(
            "max_consecutive_days BETWEEN 1 AND 366 AND max_consecutive_nights BETWEEN 1 AND 366",
            name="ck_limit_rules_consecutive",
        ),
        CheckConstraint(
            "rest_hours BETWEEN 0 AND 72 AND (rest_enabled IS NOT TRUE OR (rest_hours IS NOT NULL AND rest_hours >= 12))",
            name="ck_limit_rules_rest",
        ),
    )


class CooperationRule(Base):
    """Dated/weekday/shift-scoped blocks, ANY-of groups, or bounded suspensions."""

    __tablename__ = "cooperation_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    relation_type: Mapped[str] = mapped_column(String(8), nullable=False)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    from_date: Mapped[date | None] = mapped_column(nullable=True)
    to_date: Mapped[date | None] = mapped_column(nullable=True)
    shift_type: Mapped[str] = mapped_column(
        String(5), nullable=False, server_default="both"
    )
    # Monday is bit 0; all seven days = 127. No database array is needed.
    weekdays_mask: Mapped[int] = mapped_column(nullable=False, server_default="127")
    __table_args__ = (
        CheckConstraint(
            "relation_type IN ('blocked', 'required') AND shift_type IN ('day', 'night', 'both')",
            name="ck_cooperation_rules_kind",
        ),
        CheckConstraint(
            "weekdays_mask BETWEEN 1 AND 127", name="ck_cooperation_rules_weekdays"
        ),
        CheckConstraint(
            "(from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)",
            name="ck_cooperation_rules_dates",
        ),
        CheckConstraint(
            "enabled OR from_date IS NOT NULL", name="ck_cooperation_rules_suspension"
        ),
    )


class CooperationMember(Base):
    __tablename__ = "cooperation_members"
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("cooperation_rules.id", ondelete="CASCADE"), primary_key=True
    )
    colleague_id: Mapped[int] = mapped_column(
        ForeignKey("employees.user_id"), primary_key=True
    )
