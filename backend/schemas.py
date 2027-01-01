"""Validated API inputs and response shapes matching the React HTTP adapter."""

from calendar import monthrange
from datetime import date
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    AfterValidator,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel
from planning_schemas import (
    CooperationRuleInput,
    CoverageProfileInput,
    DatedRule,
    LimitRuleInput,
)


def valid_identifier(value: str) -> str:
    if int(value) > 2147483647:
        raise ValueError("ID exceeds the database integer range.")
    return value


Identifier = Annotated[
    str,
    StringConstraints(pattern=r"^[1-9][0-9]{0,9}$"),
    AfterValidator(valid_identifier),
]
Month = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]
ProfessionType = Literal["doctor", "nurse"]
RequestType = Literal[
    "Dovolená",
    "Dostupnost",
    "Nedostupnost",
    "Preference denní",
    "Preference noční",
    "Preferovaná spolupráce",
]
RequestStatus = Literal["draft", "pending", "recorded", "approved", "rejected"]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


class ApiResponse(ApiModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="ignore"
    )


class LoginAccountResponse(ApiResponse):
    id: str
    name: str
    email: str
    role: Literal["admin", "staff"]
    active: bool
    password: str | None = None


class LoginAccountsResponse(ApiResponse):
    enabled: bool
    accounts: list[LoginAccountResponse]


class LoginRequest(ApiModel):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=1024)


class UserResponse(ApiResponse):
    id: Identifier
    name: str
    email: EmailStr
    role: Literal["admin", "staff"]
    profession: str
    profession_type: ProfessionType | None = None
    qualifications: list[str] = Field(default_factory=list)


class PublicEmployeeResponse(ApiResponse):
    id: Identifier
    name: str
    profession: str
    profession_type: ProfessionType
    qualifications: list[str] = Field(default_factory=list)
    active: bool


class EmployeeResponse(PublicEmployeeResponse):
    email: EmailStr
    role: Literal["staff"] = "staff"
    blocked_ids: list[Identifier] = Field(default_factory=list)
    required_ids: list[Identifier] = Field(default_factory=list)
    min_shifts: int | None = None
    max_shifts: int | None = None
    max_hours: float | None = None
    limit_rules: list[LimitRuleInput] = Field(default_factory=list)
    cooperation_rules: list[CooperationRuleInput] = Field(default_factory=list)


class EmployeeCreate(ApiModel):
    name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=1024)
    role: Literal["staff"] = "staff"
    profession: str = Field(min_length=1, max_length=100)
    profession_type: ProfessionType
    qualifications: list[str] = Field(default_factory=list, max_length=200)
    active: bool = True
    blocked_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    required_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    min_shifts: int | None = Field(default=None, ge=0, le=7)
    max_shifts: int | None = Field(default=None, ge=0, le=7)
    max_hours: float | None = Field(default=None, ge=0, le=168, allow_inf_nan=False)
    limit_rules: list[LimitRuleInput] = Field(default_factory=list, max_length=200)
    cooperation_rules: list[CooperationRuleInput] = Field(
        default_factory=list, max_length=200
    )

    @field_validator("name", "profession")
    @classmethod
    def strip_nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value must not be blank.")
        return value.strip()

    @field_validator("qualifications")
    @classmethod
    def clean_qualifications(cls, values: list[str]) -> list[str]:
        cleaned = list(
            dict.fromkeys(value.strip() for value in values if value.strip())
        )
        if any(len(value) > 150 for value in cleaned):
            raise ValueError("Qualification names must have at most 150 characters.")
        return cleaned

    @model_validator(mode="after")
    def valid_limits(self):
        if (
            self.min_shifts is not None
            and self.max_shifts is not None
            and self.min_shifts > self.max_shifts
        ):
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        if set(self.blocked_ids) & set(self.required_ids):
            raise ValueError("A colleague cannot be both blocked and required.")
        return self


class EmployeePatch(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    password: SecretStr | None = Field(default=None, min_length=8, max_length=1024)
    role: Literal["staff"] | None = None
    profession: str | None = Field(default=None, min_length=1, max_length=100)
    profession_type: ProfessionType | None = None
    qualifications: list[str] | None = Field(default=None, max_length=200)
    active: bool | None = None
    blocked_ids: list[Identifier] | None = Field(default=None, max_length=1000)
    required_ids: list[Identifier] | None = Field(default=None, max_length=1000)
    min_shifts: int | None = Field(default=None, ge=0, le=7)
    max_shifts: int | None = Field(default=None, ge=0, le=7)
    max_hours: float | None = Field(default=None, ge=0, le=168, allow_inf_nan=False)
    limit_rules: list[LimitRuleInput] | None = Field(default=None, max_length=200)
    cooperation_rules: list[CooperationRuleInput] | None = Field(
        default=None, max_length=200
    )

    @field_validator("password", mode="before")
    @classmethod
    def empty_password(cls, value):
        return None if value == "" else value

    @field_validator("name", "profession")
    @classmethod
    def strip_nonempty(cls, value):
        return EmployeeCreate.strip_nonempty(value) if value is not None else value

    @field_validator("qualifications")
    @classmethod
    def clean_qualifications(cls, value):
        return (
            EmployeeCreate.clean_qualifications(value) if value is not None else value
        )

    @model_validator(mode="after")
    def valid_changes(self):
        for name in self.model_fields_set - {
            "password",
            "min_shifts",
            "max_shifts",
            "max_hours",
        }:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        if (
            self.min_shifts is not None
            and self.max_shifts is not None
            and self.min_shifts > self.max_shifts
        ):
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        if set(self.blocked_ids or []) & set(self.required_ids or []):
            raise ValueError("A colleague cannot be both blocked and required.")
        return self


class RequestCreate(ApiModel):
    employee_id: Identifier | None = None
    request_type: RequestType = Field(alias="type")
    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")
    shift_type: Literal["day", "night", "both"] = "both"
    status: RequestStatus = "draft"
    colleague_id: Identifier | None = None
    recurring: bool = False
    recurring_days: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        default_factory=list, max_length=7
    )

    @field_validator("colleague_id", mode="before")
    @classmethod
    def empty_colleague(cls, value):
        return None if value == "" else value

    @model_validator(mode="after")
    def valid_request(self):
        if self.from_date > self.to_date:
            raise ValueError("Start date cannot be after end date.")
        if self.request_type == "Preferovaná spolupráce":
            if self.colleague_id is None or self.colleague_id == self.employee_id:
                raise ValueError("Select another employee as the colleague.")
        else:
            self.colleague_id = None
        if len(set(self.recurring_days)) != len(self.recurring_days):
            raise ValueError("Weekdays must not repeat.")
        if self.recurring and not self.recurring_days:
            raise ValueError("Recurring requests need at least one weekday.")
        if not self.recurring:
            self.recurring_days = []
        return self


class RequestPatch(ApiModel):
    employee_id: Identifier | None = None
    request_type: RequestType | None = Field(default=None, alias="type")
    from_date: date | None = Field(default=None, alias="from")
    to_date: date | None = Field(default=None, alias="to")
    shift_type: Literal["day", "night", "both"] | None = None
    status: RequestStatus | None = None
    colleague_id: Identifier | None = None
    recurring: bool | None = None
    recurring_days: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(
        default=None, max_length=7
    )

    @field_validator("colleague_id", mode="before")
    @classmethod
    def empty_colleague(cls, value):
        return None if value == "" else value

    @model_validator(mode="after")
    def valid_changes(self):
        for name in self.model_fields_set - {"colleague_id"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        if (
            self.from_date is not None
            and self.to_date is not None
            and self.from_date > self.to_date
        ):
            raise ValueError("Start date cannot be after end date.")
        if self.recurring_days is not None and len(set(self.recurring_days)) != len(
            self.recurring_days
        ):
            raise ValueError("Weekdays must not repeat.")
        if self.recurring is True and self.recurring_days == []:
            raise ValueError("Recurring requests need at least one weekday.")
        return self


class RequestDecision(ApiModel):
    status: Literal["approved", "rejected"]


class RequestResponse(RequestCreate, ApiResponse):
    id: Identifier
    employee_id: Identifier


class SettingsPayload(ApiModel):
    day_total: int = Field(ge=0, le=100)
    night_total: int = Field(ge=0, le=100)
    day_doctors: int = Field(ge=0, le=100)
    night_doctors: int = Field(ge=0, le=100)
    day_nurses: int = Field(ge=0, le=100)
    night_nurses: int = Field(ge=0, le=100)
    cutoff_days: int = Field(ge=0, le=60)
    coverage: Literal["weekdays", "weekends"]
    limit_scope: Literal["week", "period"]
    min_day: int = Field(ge=0, le=31)
    max_day: int = Field(ge=0, le=31)
    min_night: int = Field(ge=0, le=31)
    max_night: int = Field(ge=0, le=31)
    min_total: int = Field(ge=0, le=62)
    max_total: int = Field(ge=0, le=62)
    max_hours: float = Field(ge=0, le=744, allow_inf_nan=False)
    max_consecutive_days: int = Field(ge=1, le=31)
    max_consecutive_nights: int = Field(ge=1, le=31)
    rest_enabled: bool
    rest_hours: float = Field(ge=0, le=72, allow_inf_nan=False)
    no_double: bool
    no_day_after_night: bool
    qualification: str | None = Field(default=None, max_length=150)
    qualification_day: int = Field(ge=0, le=100)
    qualification_night: int = Field(ge=0, le=100)
    coverage_profiles: list[CoverageProfileInput] = Field(
        default_factory=list, max_length=4
    )
    limit_rules: list[LimitRuleInput] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def valid_settings(self):
        if self.coverage_profiles:
            keys = {(p.day_kind, p.shift_type) for p in self.coverage_profiles}
            if keys != {
                (d, s) for d in ("weekdays", "weekends") for s in ("day", "night")
            }:
                raise ValueError("Supply all four distinct staffing profiles.")
        if (
            self.min_day > self.max_day
            or self.min_night > self.max_night
            or self.min_total > self.max_total
        ):
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        if self.rest_enabled and self.rest_hours < 12:
            raise ValueError("Enabled rest must be at least 12 hours.")
        self.qualification = self.qualification.strip() if self.qualification else None
        if not self.qualification and (
            self.qualification_day or self.qualification_night
        ):
            raise ValueError("Choose a qualification for nonzero qualification counts.")
        return self


class PlanningInput(DatedRule):
    month: Month

    @model_validator(mode="after")
    def planning_range(self):
        start = date.fromisoformat(self.month + "-01")
        if self.from_date is None:
            self.from_date = start
            self.to_date = start.replace(day=monthrange(start.year, start.month)[1])
        if self.from_date.strftime("%Y-%m") != self.month:
            raise ValueError("The month must match the period start.")
        if (self.to_date - self.from_date).days >= 366:
            raise ValueError("Planning periods may contain at most 366 days.")
        return self


class GenerationStart(PlanningInput):
    month: Month
    processes: int = Field(ge=1, le=32)
    mode: Literal["UNLIMITED", "LIMIT", "TIMEOUT"]
    limit: int | None = Field(default=None, ge=1, le=100)
    timeout: int | None = Field(default=None, ge=1, le=3600)

    @field_validator("month")
    @classmethod
    def real_month(cls, value):
        date.fromisoformat(value + "-01")
        return value

    @model_validator(mode="after")
    def mode_configuration(self):
        if self.mode == "LIMIT" and self.limit is None:
            raise ValueError("LIMIT mode requires limit.")
        if self.mode == "TIMEOUT" and self.timeout is None:
            raise ValueError("TIMEOUT mode requires timeout.")
        if self.mode != "LIMIT":
            self.limit = None
        if self.mode != "TIMEOUT":
            self.timeout = None
        return self


class GenerationControl(ApiModel):
    action: Literal["pause", "resume", "stop"]


class ShiftUpdate(ApiModel):
    employee_ids: list[Identifier] = Field(max_length=1000)

    @field_validator("employee_ids")
    @classmethod
    def unique_employees(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Employee IDs must not repeat.")
        return value


class SwapSelection(ApiModel):
    employee_id: Identifier
    shift_id: Identifier


class SwapCreate(ApiModel):
    offered_shift_id: Identifier
    candidates: list[SwapSelection] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique_candidates(self):
        ids = [candidate.employee_id for candidate in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("Each recipient can appear only once.")
        if any(
            candidate.shift_id == self.offered_shift_id for candidate in self.candidates
        ):
            raise ValueError("Offered and target shifts must differ.")
        return self


class SwapRespond(ApiModel):
    action: Literal["accept", "reject", "cancel"]


class ShiftResponse(ApiResponse):
    id: Identifier
    date: date
    type: Literal["day", "night"]
    employee_ids: list[Identifier]


class ScheduleResponse(ApiResponse):
    id: Identifier
    month: Month
    name: str
    status: Literal["draft", "published"]
    shifts: list[ShiftResponse]
    from_date: date | None = Field(default=None, alias="from")
    to_date: date | None = Field(default=None, alias="to")


class SwapResponse(ApiResponse):
    id: Identifier
    sender_id: Identifier
    recipient_ids: list[Identifier]
    offered_shift_id: Identifier
    target_shift_ids: list[Identifier]
    declined_ids: list[Identifier] = Field(default_factory=list)
    status: Literal["pending", "accepted", "rejected", "cancelled"]

    @model_validator(mode="after")
    def aligned_candidates(self):
        if len(self.recipient_ids) != len(self.target_shift_ids):
            raise ValueError("Recipient and target arrays must stay aligned.")
        return self


class WorkerResponse(ApiResponse):
    id: str | int
    status: str
    found: int = Field(ge=0)


class JobResponse(ApiResponse):
    id: Identifier
    month: Month
    mode: Literal["UNLIMITED", "LIMIT", "TIMEOUT"]
    processes: int
    status: Literal["running", "paused", "completed", "stopped", "failed"]
    found: int = Field(ge=0)
    target: int | None
    stale: bool
    reason: str | None = None
    workers: list[WorkerResponse]


class PlanningResponse(ApiResponse):
    month: Month
    cutoff: date
    closed: bool
    from_date: date | None = Field(default=None, alias="from")
    to_date: date | None = Field(default=None, alias="to")


class WorkspaceResponse(ApiResponse):
    employees: list[EmployeeResponse | PublicEmployeeResponse]
    schedules: list[ScheduleResponse]
    requests: list[RequestResponse]
    swaps: list[SwapResponse]
    settings: SettingsPayload | None
    job: JobResponse | None
    planning: PlanningResponse


class SwapCandidateResponse(ApiResponse):
    employee: PublicEmployeeResponse
    shift: ShiftResponse
