"""Validated API inputs and response shapes matching the React HTTP adapter."""
# - Types: str=text; int=whole number.
# - Types: bool=True/False; float=decimal number.
# - None: No value is provided.
# - list[T]: List containing T values.
# - T | None: Optional value type.
# - Field: Input rules and defaults.
# - Literal: Accept listed values only.
# - Validators: Pydantic runs these automatically.

# - Month length and calendar helpers.
from calendar import monthrange
# - Calendar dates, timestamps, and durations.
from datetime import date
# - Type hints and validation metadata.
from typing import Annotated, Literal

# - Input validation and schema helpers.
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
# - Input validation and schema helpers.
from pydantic.alias_generators import to_camel
# - Shared planning rule validation schemas.
from planning_schemas import (
    CooperationRuleInput,
    CoverageProfileInput,
    DatedRule,
    LimitRuleInput,
)


# === Method: valid_identifier ===
# Rejects IDs above the database integer limit.
# Input value: Field value supplied by Pydantic.
# Returns: str.
def valid_identifier(value: str) -> str:
    # - Reject ID beyond database range.
    # - int(): Convert to whole number.
    if int(value) > 2147483647:
        # - Reject values breaking this rule.
        raise ValueError("ID exceeds the database integer range.")
    # - Return the prepared result.
    return value


# - String ID with integer bounds.
Identifier = Annotated[
    str,
    # - Check this string against pattern.
    # - pattern='^[1-9][0-9]{0,9}$': Required text format.
    StringConstraints(pattern=r"^[1-9][0-9]{0,9}$"),
    AfterValidator(valid_identifier),
]
# - Required year-month text format.
# - Check this string against pattern.
# - pattern='^[0-9]{4}-(0[1-9]|1[0-2])$': Required text format.
Month = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]
# - Allowed doctor or nurse values.
ProfessionType = Literal["doctor", "nurse"]
# - Allowed frontend request labels.
RequestType = Literal[
    "Dovolená",
    "Dostupnost",
    "Nedostupnost",
    "Preference denní",
    "Preference noční",
    "Preferovaná spolupráce",
]
# - Allowed employee request states.
RequestStatus = Literal["draft", "pending", "recorded", "approved", "rejected"]


# === Class: ApiModel ===
# Defines typed fields that Pydantic reads and validates.
class ApiModel(BaseModel):
    # - Pydantic parsing and naming settings.
    model_config = ConfigDict(
        # - alias_generator: Generate external field names.
        # - populate_by_name=True: Accept Python field names too.
        # - extra='forbid': Handling of unknown input fields.
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


# === Class: ApiResponse ===
# Defines typed fields that Pydantic reads and validates.
class ApiResponse(ApiModel):
    # - Pydantic parsing and naming settings.
    model_config = ConfigDict(
        # - alias_generator: Generate external field names.
        # - populate_by_name=True: Accept Python field names too.
        # - extra='ignore': Handling of unknown input fields.
        alias_generator=to_camel, populate_by_name=True, extra="ignore"
    )


# === Class: LoginAccountResponse ===
# Defines typed fields that Pydantic reads and validates.
class LoginAccountResponse(ApiResponse):
    # - Record identifier.
    id: str
    # - Display name.
    name: str
    # - Account email address.
    email: str
    # - Account permission role.
    role: Literal["admin", "staff"]
    # - Account activation flag.
    active: bool
    # - Submitted account password.
    password: str | None = None


# === Class: LoginAccountsResponse ===
# Defines typed fields that Pydantic reads and validates.
class LoginAccountsResponse(ApiResponse):
    # - Rule activation or suspension.
    enabled: bool
    accounts: list[LoginAccountResponse]


# === Class: LoginRequest ===
# Defines typed fields that Pydantic reads and validates.
class LoginRequest(ApiModel):
    # - Account email address.
    email: EmailStr
    # - Submitted account password.
    # - Apply Pydantic field validation settings.
    # - min_length=1: Minimum text or list length.
    # - max_length=1024: Maximum text or list length.
    password: SecretStr = Field(min_length=1, max_length=1024)


# === Class: UserResponse ===
# Defines typed fields that Pydantic reads and validates.
class UserResponse(ApiResponse):
    # - Record identifier.
    id: Identifier
    # - Display name.
    name: str
    # - Account email address.
    email: EmailStr
    # - Account permission role.
    role: Literal["admin", "staff"]
    # - Displayed profession name.
    profession: str
    # - Doctor or nurse category.
    profession_type: ProfessionType | None = None
    # - Employee qualification names.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    qualifications: list[str] = Field(default_factory=list)


# === Class: PublicEmployeeResponse ===
# Defines typed fields that Pydantic reads and validates.
class PublicEmployeeResponse(ApiResponse):
    # - Record identifier.
    id: Identifier
    # - Display name.
    name: str
    # - Displayed profession name.
    profession: str
    # - Doctor or nurse category.
    profession_type: ProfessionType
    # - Employee qualification names.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    qualifications: list[str] = Field(default_factory=list)
    # - Account activation flag.
    active: bool


# === Class: EmployeeResponse ===
# Defines typed fields that Pydantic reads and validates.
class EmployeeResponse(PublicEmployeeResponse):
    # - Account email address.
    email: EmailStr
    # - Account permission role.
    role: Literal["staff"] = "staff"
    # - Blocked colleague identifiers.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    blocked_ids: list[Identifier] = Field(default_factory=list)
    # - Required colleague alternatives.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    required_ids: list[Identifier] = Field(default_factory=list)
    # - Minimum weekly shift count.
    min_shifts: int | None = None
    # - Maximum weekly shift count.
    max_shifts: int | None = None
    # - Maximum working hours.
    max_hours: float | None = None
    # - Advanced working limit rules.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    limit_rules: list[LimitRuleInput] = Field(default_factory=list)
    # - Advanced colleague relation rules.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    cooperation_rules: list[CooperationRuleInput] = Field(default_factory=list)


# === Class: EmployeeCreate ===
# Defines typed fields that Pydantic reads and validates.
class EmployeeCreate(ApiModel):
    # - Display name.
    # - Apply Pydantic field validation settings.
    # - min_length=1: Minimum text or list length.
    # - max_length=150: Maximum text or list length.
    name: str = Field(min_length=1, max_length=150)
    # - Account email address.
    email: EmailStr
    # - Submitted account password.
    # - Apply Pydantic field validation settings.
    # - min_length=8: Minimum text or list length.
    # - max_length=1024: Maximum text or list length.
    password: SecretStr = Field(min_length=8, max_length=1024)
    # - Account permission role.
    role: Literal["staff"] = "staff"
    # - Displayed profession name.
    # - Apply Pydantic field validation settings.
    # - min_length=1: Minimum text or list length.
    # - max_length=100: Maximum text or list length.
    profession: str = Field(min_length=1, max_length=100)
    # - Doctor or nurse category.
    profession_type: ProfessionType
    # - Employee qualification names.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    # - max_length=200: Maximum text or list length.
    qualifications: list[str] = Field(default_factory=list, max_length=200)
    # - Account activation flag.
    active: bool = True
    # - Blocked colleague identifiers.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    # - max_length=1000: Maximum text or list length.
    blocked_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    # - Required colleague alternatives.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    # - max_length=1000: Maximum text or list length.
    required_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    # - Minimum weekly shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=7: Maximum allowed value, included.
    min_shifts: int | None = Field(default=None, ge=0, le=7)
    # - Maximum weekly shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=7: Maximum allowed value, included.
    max_shifts: int | None = Field(default=None, ge=0, le=7)
    # - Maximum working hours.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=168: Maximum allowed value, included.
    # - allow_inf_nan=False: Reject infinity and NaN.
    max_hours: float | None = Field(default=None, ge=0, le=168, allow_inf_nan=False)
    # - Advanced working limit rules.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    # - max_length=200: Maximum text or list length.
    limit_rules: list[LimitRuleInput] = Field(default_factory=list, max_length=200)
    # - Advanced colleague relation rules.
    # - Apply Pydantic field validation settings.
    cooperation_rules: list[CooperationRuleInput] = Field(
        # - default_factory: Create a fresh default value.
        # - max_length=200: Maximum text or list length.
        default_factory=list, max_length=200
    )

    # === Method: strip_nonempty ===
    # Removes outer spaces and rejects an empty required value.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # Returns: str.
    # - Pydantic validates these named fields.
    @field_validator("name", "profession")
    # - Python supplies cls, not self.
    @classmethod
    def strip_nonempty(cls, value: str) -> str:
        # - Reject empty or whitespace-only text.
        if not value.strip():
            # - Reject values breaking this rule.
            raise ValueError("Value must not be blank.")
        # - Return the computed result.
        return value.strip()

    # === Method: clean_qualifications ===
    # Removes empty names, extra spaces, and repeated qualification names.
    # Input cls: Current class supplied by Python.
    # Input values: Field value supplied by Pydantic.
    # Returns: list[str].
    # - Pydantic validates these named fields.
    @field_validator("qualifications")
    # - Python supplies cls, not self.
    @classmethod
    def clean_qualifications(cls, values: list[str]) -> list[str]:
        # - Unique trimmed qualification names.
        cleaned = list(
            # - fromkeys(): Remove duplicates while preserving order.
            dict.fromkeys(value.strip() for value in values if value.strip())
        )
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        if any(len(value) > 150 for value in cleaned):
            # - Reject values breaking this rule.
            raise ValueError("Qualification names must have at most 150 characters.")
        # - Return the prepared result.
        return cleaned

    # === Method: valid_limits ===
    # Checks that minimums, maximums, and related limit values agree.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_limits(self):
        # - Check minimum and maximum consistency.
        if (
            self.min_shifts is not None
            and self.max_shifts is not None
            and self.min_shifts > self.max_shifts
        ):
            # - Reject values breaking this rule.
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        # - Reject conflicting colleague relation rules.
        # - set(): Build collection without duplicate values.
        if set(self.blocked_ids) & set(self.required_ids):
            # - Reject values breaking this rule.
            raise ValueError("A colleague cannot be both blocked and required.")
        # - Return the validated model instance.
        return self


# === Class: EmployeePatch ===
# Defines typed fields that Pydantic reads and validates.
class EmployeePatch(ApiModel):
    # - Display name.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - min_length=1: Minimum text or list length.
    # - max_length=150: Maximum text or list length.
    name: str | None = Field(default=None, min_length=1, max_length=150)
    # - Account email address.
    email: EmailStr | None = None
    # - Submitted account password.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - min_length=8: Minimum text or list length.
    # - max_length=1024: Maximum text or list length.
    password: SecretStr | None = Field(default=None, min_length=8, max_length=1024)
    # - Account permission role.
    role: Literal["staff"] | None = None
    # - Displayed profession name.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - min_length=1: Minimum text or list length.
    # - max_length=100: Maximum text or list length.
    profession: str | None = Field(default=None, min_length=1, max_length=100)
    # - Doctor or nurse category.
    profession_type: ProfessionType | None = None
    # - Employee qualification names.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - max_length=200: Maximum text or list length.
    qualifications: list[str] | None = Field(default=None, max_length=200)
    # - Account activation flag.
    active: bool | None = None
    # - Blocked colleague identifiers.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - max_length=1000: Maximum text or list length.
    blocked_ids: list[Identifier] | None = Field(default=None, max_length=1000)
    # - Required colleague alternatives.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - max_length=1000: Maximum text or list length.
    required_ids: list[Identifier] | None = Field(default=None, max_length=1000)
    # - Minimum weekly shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=7: Maximum allowed value, included.
    min_shifts: int | None = Field(default=None, ge=0, le=7)
    # - Maximum weekly shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=7: Maximum allowed value, included.
    max_shifts: int | None = Field(default=None, ge=0, le=7)
    # - Maximum working hours.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=168: Maximum allowed value, included.
    # - allow_inf_nan=False: Reject infinity and NaN.
    max_hours: float | None = Field(default=None, ge=0, le=168, allow_inf_nan=False)
    # - Advanced working limit rules.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - max_length=200: Maximum text or list length.
    limit_rules: list[LimitRuleInput] | None = Field(default=None, max_length=200)
    # - Advanced colleague relation rules.
    # - Apply Pydantic field validation settings.
    cooperation_rules: list[CooperationRuleInput] | None = Field(
        # - default=None: Value when field is omitted.
        # - max_length=200: Maximum text or list length.
        default=None, max_length=200
    )

    # === Method: empty_password ===
    # Treats an empty password as no password change.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    # - mode='before': Run before field parsing.
    @field_validator("password", mode="before")
    # - Python supplies cls, not self.
    @classmethod
    def empty_password(cls, value):
        # - Return the computed result.
        return None if value == "" else value

    # === Method: strip_nonempty ===
    # Removes outer spaces and rejects an empty required value.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    @field_validator("name", "profession")
    # - Python supplies cls, not self.
    @classmethod
    def strip_nonempty(cls, value):
        # - Return the computed result.
        return EmployeeCreate.strip_nonempty(value) if value is not None else value

    # === Method: clean_qualifications ===
    # Removes empty names, extra spaces, and repeated qualification names.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    @field_validator("qualifications")
    # - Python supplies cls, not self.
    @classmethod
    def clean_qualifications(cls, value):
        # - Return the computed result.
        return (
            EmployeeCreate.clean_qualifications(value) if value is not None else value
        )

    # === Method: valid_changes ===
    # Checks the supplied update fields and rejects conflicting values.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_changes(self):
        # - Process each item or condition.
        for name in self.model_fields_set - {
            "password",
            "min_shifts",
            "max_shifts",
            "max_hours",
        }:
            # - Check whether value is missing.
            # - getattr(): Read attribute using its name.
            if getattr(self, name) is None:
                # - Reject values breaking this rule.
                raise ValueError(f"{name} cannot be null.")
        # - Check minimum and maximum consistency.
        if (
            self.min_shifts is not None
            and self.max_shifts is not None
            and self.min_shifts > self.max_shifts
        ):
            # - Reject values breaking this rule.
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        # - Reject conflicting colleague relation rules.
        # - set(): Build collection without duplicate values.
        if set(self.blocked_ids or []) & set(self.required_ids or []):
            # - Reject values breaking this rule.
            raise ValueError("A colleague cannot be both blocked and required.")
        # - Return the validated model instance.
        return self


# === Class: RequestCreate ===
# Defines typed fields that Pydantic reads and validates.
class RequestCreate(ApiModel):
    # - Employee account identifier.
    employee_id: Identifier | None = None
    # - Request label from frontend.
    # - Apply Pydantic field validation settings.
    # - alias='type': External JSON or header name.
    request_type: RequestType = Field(alias="type")
    # - Inclusive range start date.
    # - Apply Pydantic field validation settings.
    # - alias='from': External JSON or header name.
    from_date: date = Field(alias="from")
    # - Inclusive range end date.
    # - Apply Pydantic field validation settings.
    # - alias='to': External JSON or header name.
    to_date: date = Field(alias="to")
    # - Day, night, or both.
    shift_type: Literal["day", "night", "both"] = "both"
    # - Current record state.
    status: RequestStatus = "draft"
    # - Related employee identifier.
    colleague_id: Identifier | None = None
    # - Repeat request by weekday.
    recurring: bool = False
    # - Repeated weekdays, Monday is zero.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=6: Maximum allowed value, included.
    recurring_days: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        # - default_factory: Create a fresh default value.
        # - max_length=7: Maximum text or list length.
        default_factory=list, max_length=7
    )

    # === Method: empty_colleague ===
    # Converts an empty colleague ID into None.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    # - mode='before': Run before field parsing.
    @field_validator("colleague_id", mode="before")
    # - Python supplies cls, not self.
    @classmethod
    def empty_colleague(cls, value):
        # - Return the computed result.
        return None if value == "" else value

    # === Method: valid_request ===
    # Checks request dates, colleagues, and repeated weekday settings.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_request(self):
        # - Check date range validity.
        if self.from_date > self.to_date:
            # - Reject values breaking this rule.
            raise ValueError("Start date cannot be after end date.")
        # - Apply colleague-request validation rules.
        if self.request_type == "Preferovaná spolupráce":
            # - Check selected colleague and ownership.
            if self.colleague_id is None or self.colleague_id == self.employee_id:
                # - Reject values breaking this rule.
                raise ValueError("Select another employee as the colleague.")
        else:
            # - Related employee identifier.
            self.colleague_id = None
        # - Check repeated request weekday rules.
        # - len(): Count text characters or items.
        # - set(): Build collection without duplicate values.
        if len(set(self.recurring_days)) != len(self.recurring_days):
            # - Reject values breaking this rule.
            raise ValueError("Weekdays must not repeat.")
        # - Check repeated request weekday rules.
        if self.recurring and not self.recurring_days:
            # - Reject values breaking this rule.
            raise ValueError("Recurring requests need at least one weekday.")
        # - Check repeated request weekday rules.
        if not self.recurring:
            # - Repeated weekdays, Monday is zero.
            self.recurring_days = []
        # - Return the validated model instance.
        return self


# === Class: RequestPatch ===
# Defines typed fields that Pydantic reads and validates.
class RequestPatch(ApiModel):
    # - Employee account identifier.
    employee_id: Identifier | None = None
    # - Request label from frontend.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='type': External JSON or header name.
    request_type: RequestType | None = Field(default=None, alias="type")
    # - Inclusive range start date.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='from': External JSON or header name.
    from_date: date | None = Field(default=None, alias="from")
    # - Inclusive range end date.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='to': External JSON or header name.
    to_date: date | None = Field(default=None, alias="to")
    # - Day, night, or both.
    shift_type: Literal["day", "night", "both"] | None = None
    # - Current record state.
    status: RequestStatus | None = None
    # - Related employee identifier.
    colleague_id: Identifier | None = None
    # - Repeat request by weekday.
    recurring: bool | None = None
    # - Repeated weekdays, Monday is zero.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=6: Maximum allowed value, included.
    recurring_days: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(
        # - default=None: Value when field is omitted.
        # - max_length=7: Maximum text or list length.
        default=None, max_length=7
    )

    # === Method: empty_colleague ===
    # Converts an empty colleague ID into None.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    # - mode='before': Run before field parsing.
    @field_validator("colleague_id", mode="before")
    # - Python supplies cls, not self.
    @classmethod
    def empty_colleague(cls, value):
        # - Return the computed result.
        return None if value == "" else value

    # === Method: valid_changes ===
    # Checks the supplied update fields and rejects conflicting values.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_changes(self):
        # - Process each item or condition.
        for name in self.model_fields_set - {"colleague_id"}:
            # - Check whether value is missing.
            # - getattr(): Read attribute using its name.
            if getattr(self, name) is None:
                # - Reject values breaking this rule.
                raise ValueError(f"{name} cannot be null.")
        # - Check date range validity.
        if (
            self.from_date is not None
            and self.to_date is not None
            and self.from_date > self.to_date
        ):
            # - Reject values breaking this rule.
            raise ValueError("Start date cannot be after end date.")
        # - Check repeated request weekday rules.
        # - len(): Count text characters or items.
        # - set(): Build collection without duplicate values.
        if self.recurring_days is not None and len(set(self.recurring_days)) != len(
            self.recurring_days
        ):
            # - Reject values breaking this rule.
            raise ValueError("Weekdays must not repeat.")
        # - Check repeated request weekday rules.
        if self.recurring is True and self.recurring_days == []:
            # - Reject values breaking this rule.
            raise ValueError("Recurring requests need at least one weekday.")
        # - Return the validated model instance.
        return self


# === Class: RequestDecision ===
# Defines typed fields that Pydantic reads and validates.
class RequestDecision(ApiModel):
    # - Current record state.
    status: Literal["approved", "rejected"]


# === Class: RequestResponse ===
# Defines typed fields that Pydantic reads and validates.
class RequestResponse(RequestCreate, ApiResponse):
    # - Record identifier.
    id: Identifier
    # - Employee account identifier.
    employee_id: Identifier


# === Class: SettingsPayload ===
# Defines typed fields that Pydantic reads and validates.
class SettingsPayload(ApiModel):
    # - Required day shift staffing.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    day_total: int = Field(ge=0, le=100)
    # - Required night shift staffing.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    night_total: int = Field(ge=0, le=100)
    # - Required daytime doctor count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    day_doctors: int = Field(ge=0, le=100)
    # - Required nighttime doctor count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    night_doctors: int = Field(ge=0, le=100)
    # - Required daytime nurse count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    day_nurses: int = Field(ge=0, le=100)
    # - Required nighttime nurse count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    night_nurses: int = Field(ge=0, le=100)
    # - Days before planning starts.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=60: Maximum allowed value, included.
    cutoff_days: int = Field(ge=0, le=60)
    # - Shared staffing day category.
    coverage: Literal["weekdays", "weekends"]
    # - Weekly or period limits.
    limit_scope: Literal["week", "period"]
    # - Minimum day shift count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=31: Maximum allowed value, included.
    min_day: int = Field(ge=0, le=31)
    # - Maximum day shift count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=31: Maximum allowed value, included.
    max_day: int = Field(ge=0, le=31)
    # - Minimum night shift count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=31: Maximum allowed value, included.
    min_night: int = Field(ge=0, le=31)
    # - Maximum night shift count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=31: Maximum allowed value, included.
    max_night: int = Field(ge=0, le=31)
    # - Minimum total shift count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=62: Maximum allowed value, included.
    min_total: int = Field(ge=0, le=62)
    # - Maximum total shift count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=62: Maximum allowed value, included.
    max_total: int = Field(ge=0, le=62)
    # - Maximum working hours.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=744: Maximum allowed value, included.
    # - allow_inf_nan=False: Reject infinity and NaN.
    max_hours: float = Field(ge=0, le=744, allow_inf_nan=False)
    # - Maximum consecutive day shifts.
    # - Apply Pydantic field validation settings.
    # - ge=1: Minimum allowed value, included.
    # - le=31: Maximum allowed value, included.
    max_consecutive_days: int = Field(ge=1, le=31)
    # - Maximum consecutive night shifts.
    # - Apply Pydantic field validation settings.
    # - ge=1: Minimum allowed value, included.
    # - le=31: Maximum allowed value, included.
    max_consecutive_nights: int = Field(ge=1, le=31)
    # - Enable minimum rest rule.
    rest_enabled: bool
    # - Minimum rest in hours.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=72: Maximum allowed value, included.
    # - allow_inf_nan=False: Reject infinity and NaN.
    rest_hours: float = Field(ge=0, le=72, allow_inf_nan=False)
    # - Prevent same-day double shifts.
    no_double: bool
    # - Prevent day after night.
    no_day_after_night: bool
    # - Required qualification name.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - max_length=150: Maximum text or list length.
    qualification: str | None = Field(default=None, max_length=150)
    # - Qualified doctors required daytime.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    qualification_day: int = Field(ge=0, le=100)
    # - Qualified doctors required nighttime.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    qualification_night: int = Field(ge=0, le=100)
    # - Four staffing profile combinations.
    # - Apply Pydantic field validation settings.
    coverage_profiles: list[CoverageProfileInput] = Field(
        # - default_factory: Create a fresh default value.
        # - max_length=4: Maximum text or list length.
        default_factory=list, max_length=4
    )
    # - Advanced working limit rules.
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    # - max_length=200: Maximum text or list length.
    limit_rules: list[LimitRuleInput] = Field(default_factory=list, max_length=200)

    # === Method: valid_settings ===
    # Checks staffing profiles, shift limits, rest, and qualification settings.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_settings(self):
        # - Validate all four staffing combinations.
        if self.coverage_profiles:
            # - Required keys for validation.
            # - Comprehension: Build collection using loop.
            keys = {(p.day_kind, p.shift_type) for p in self.coverage_profiles}
            # - Require four unique staffing combinations.
            # - Comprehension: Build collection using loop.
            if keys != {
                (d, s) for d in ("weekdays", "weekends") for s in ("day", "night")
            }:
                # - Reject values breaking this rule.
                raise ValueError("Supply all four distinct staffing profiles.")
        # - Check minimum and maximum consistency.
        if (
            self.min_day > self.max_day
            or self.min_night > self.max_night
            or self.min_total > self.max_total
        ):
            # - Reject values breaking this rule.
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        # - Check required rest duration.
        if self.rest_enabled and self.rest_hours < 12:
            # - Reject values breaking this rule.
            raise ValueError("Enabled rest must be at least 12 hours.")
        # - Required qualification name.
        self.qualification = self.qualification.strip() if self.qualification else None
        # - Require qualification for nonzero staffing.
        if not self.qualification and (
            self.qualification_day or self.qualification_night
        ):
            # - Reject values breaking this rule.
            raise ValueError("Choose a qualification for nonzero qualification counts.")
        # - Return the validated model instance.
        return self


# === Class: PlanningInput ===
# Defines typed fields that Pydantic reads and validates.
class PlanningInput(DatedRule):
    # - Planning month key.
    month: Month

    # === Method: planning_range ===
    # Fills missing month dates and checks the planning range.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def planning_range(self):
        # - Starting date or file offset.
        start = date.fromisoformat(self.month + "-01")
        # - Check date range validity.
        if self.from_date is None:
            # - Inclusive range start date.
            self.from_date = start
            # - Inclusive range end date.
            self.to_date = start.replace(day=monthrange(start.year, start.month)[1])
        # - Check date range validity.
        if self.from_date.strftime("%Y-%m") != self.month:
            # - Reject values breaking this rule.
            raise ValueError("The month must match the period start.")
        # - Check date range validity.
        if (self.to_date - self.from_date).days >= 366:
            # - Reject values breaking this rule.
            raise ValueError("Planning periods may contain at most 366 days.")
        # - Return the validated model instance.
        return self


# === Class: GenerationStart ===
# Defines typed fields that Pydantic reads and validates.
class GenerationStart(PlanningInput):
    # - Planning month key.
    month: Month
    # - Requested worker process count.
    # - Apply Pydantic field validation settings.
    # - ge=1: Minimum allowed value, included.
    # - le=32: Maximum allowed value, included.
    processes: int = Field(ge=1, le=32)
    # - Processing or generation mode.
    mode: Literal["UNLIMITED", "LIMIT", "TIMEOUT"]
    # - Maximum requested solution count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=1: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    limit: int | None = Field(default=None, ge=1, le=100)
    # - Generation time limit.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=1: Minimum allowed value, included.
    # - le=3600: Maximum allowed value, included.
    timeout: int | None = Field(default=None, ge=1, le=3600)

    # === Method: real_month ===
    # Checks that the supplied year and month exist.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    @field_validator("month")
    # - Python supplies cls, not self.
    @classmethod
    def real_month(cls, value):
        date.fromisoformat(value + "-01")
        # - Return the prepared result.
        return value

    # === Method: mode_configuration ===
    # Requires the active generation limit and clears unused options.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def mode_configuration(self):
        # - Check selected generation stopping mode.
        if self.mode == "LIMIT" and self.limit is None:
            # - Reject values breaking this rule.
            raise ValueError("LIMIT mode requires limit.")
        # - Check selected generation stopping mode.
        if self.mode == "TIMEOUT" and self.timeout is None:
            # - Reject values breaking this rule.
            raise ValueError("TIMEOUT mode requires timeout.")
        # - Check selected generation stopping mode.
        if self.mode != "LIMIT":
            # - Maximum requested solution count.
            self.limit = None
        # - Check selected generation stopping mode.
        if self.mode != "TIMEOUT":
            # - Generation time limit.
            self.timeout = None
        # - Return the validated model instance.
        return self


# === Class: GenerationControl ===
# Defines typed fields that Pydantic reads and validates.
class GenerationControl(ApiModel):
    # - Requested control or exchange action.
    action: Literal["pause", "resume", "stop"]


# === Class: ShiftUpdate ===
# Defines typed fields that Pydantic reads and validates.
class ShiftUpdate(ApiModel):
    # - Assigned employee identifiers.
    # - Apply Pydantic field validation settings.
    # - max_length=1000: Maximum text or list length.
    employee_ids: list[Identifier] = Field(max_length=1000)

    # === Method: unique_employees ===
    # Rejects repeated employee IDs in one shift.
    # Input cls: Current class supplied by Python.
    # Input value: Field value supplied by Pydantic.
    # - Pydantic validates these named fields.
    @field_validator("employee_ids")
    # - Python supplies cls, not self.
    @classmethod
    def unique_employees(cls, value):
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        # - set(): Build collection without duplicate values.
        if len(value) != len(set(value)):
            # - Reject values breaking this rule.
            raise ValueError("Employee IDs must not repeat.")
        # - Return the prepared result.
        return value


# === Class: SwapSelection ===
# Defines typed fields that Pydantic reads and validates.
class SwapSelection(ApiModel):
    # - Employee account identifier.
    employee_id: Identifier
    # - Related shift identifier.
    shift_id: Identifier


# === Class: SwapCreate ===
# Defines typed fields that Pydantic reads and validates.
class SwapCreate(ApiModel):
    # - Sender offered shift identifier.
    offered_shift_id: Identifier
    # - Recipient and target shift pairs.
    # - Apply Pydantic field validation settings.
    # - min_length=1: Minimum text or list length.
    # - max_length=1000: Maximum text or list length.
    candidates: list[SwapSelection] = Field(min_length=1, max_length=1000)

    # === Method: unique_candidates ===
    # Rejects repeated recipients and duplicate swap selections.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def unique_candidates(self):
        # - Comprehension: Build collection using loop.
        ids = [candidate.employee_id for candidate in self.candidates]
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        # - set(): Build collection without duplicate values.
        if len(ids) != len(set(ids)):
            # - Reject values breaking this rule.
            raise ValueError("Each recipient can appear only once.")
        # - Reject exchange with same shift.
        if any(
            candidate.shift_id == self.offered_shift_id for candidate in self.candidates
        ):
            # - Reject values breaking this rule.
            raise ValueError("Offered and target shifts must differ.")
        # - Return the validated model instance.
        return self


# === Class: SwapRespond ===
# Defines typed fields that Pydantic reads and validates.
class SwapRespond(ApiModel):
    # - Requested control or exchange action.
    action: Literal["accept", "reject", "cancel"]


# === Class: ShiftResponse ===
# Defines typed fields that Pydantic reads and validates.
class ShiftResponse(ApiResponse):
    # - Record identifier.
    id: Identifier
    date: date
    type: Literal["day", "night"]
    # - Assigned employee identifiers.
    employee_ids: list[Identifier]


# === Class: ScheduleResponse ===
# Defines typed fields that Pydantic reads and validates.
class ScheduleResponse(ApiResponse):
    # - Record identifier.
    id: Identifier
    # - Planning month key.
    month: Month
    # - Display name.
    name: str
    # - Current record state.
    status: Literal["draft", "published"]
    shifts: list[ShiftResponse]
    # - Inclusive range start date.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='from': External JSON or header name.
    from_date: date | None = Field(default=None, alias="from")
    # - Inclusive range end date.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='to': External JSON or header name.
    to_date: date | None = Field(default=None, alias="to")


# === Class: SwapResponse ===
# Defines typed fields that Pydantic reads and validates.
class SwapResponse(ApiResponse):
    # - Record identifier.
    id: Identifier
    # - Exchange sender identifier.
    sender_id: Identifier
    # - Ordered recipient identifiers.
    recipient_ids: list[Identifier]
    # - Sender offered shift identifier.
    offered_shift_id: Identifier
    # - Matching target shift identifiers.
    target_shift_ids: list[Identifier]
    # - Apply Pydantic field validation settings.
    # - default_factory: Create a fresh default value.
    declined_ids: list[Identifier] = Field(default_factory=list)
    # - Current record state.
    status: Literal["pending", "accepted", "rejected", "cancelled"]

    # === Method: aligned_candidates ===
    # Checks that each recipient has one matching target shift.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def aligned_candidates(self):
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        if len(self.recipient_ids) != len(self.target_shift_ids):
            # - Reject values breaking this rule.
            raise ValueError("Recipient and target arrays must stay aligned.")
        # - Return the validated model instance.
        return self


# === Class: WorkerResponse ===
# Defines typed fields that Pydantic reads and validates.
class WorkerResponse(ApiResponse):
    # - Record identifier.
    id: str | int
    # - Current record state.
    status: str
    # - Number of saved solutions.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    found: int = Field(ge=0)


# === Class: JobResponse ===
# Defines typed fields that Pydantic reads and validates.
class JobResponse(ApiResponse):
    # - Record identifier.
    id: Identifier
    # - Planning month key.
    month: Month
    # - Processing or generation mode.
    mode: Literal["UNLIMITED", "LIMIT", "TIMEOUT"]
    # - Requested worker process count.
    processes: int
    # - Current record state.
    status: Literal["running", "paused", "completed", "stopped", "failed"]
    # - Number of saved solutions.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    found: int = Field(ge=0)
    # - LIMIT mode solution target.
    target: int | None
    # - Saved TIMEOUT duration in seconds.
    timeout: int | None = Field(default=None, ge=1, le=3600)
    # - Inputs changed after generation started.
    stale: bool
    reason: str | None = None
    # - Generation worker progress records.
    workers: list[WorkerResponse]


# === Class: PlanningResponse ===
# Defines typed fields that Pydantic reads and validates.
class PlanningResponse(ApiResponse):
    # - Planning month key.
    month: Month
    # - Last staff request date.
    cutoff: date
    # - Staff request cutoff passed.
    closed: bool
    # - Inclusive range start date.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='from': External JSON or header name.
    from_date: date | None = Field(default=None, alias="from")
    # - Inclusive range end date.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - alias='to': External JSON or header name.
    to_date: date | None = Field(default=None, alias="to")


# === Class: WorkspaceResponse ===
# Defines typed fields that Pydantic reads and validates.
class WorkspaceResponse(ApiResponse):
    # - Employee response records.
    employees: list[EmployeeResponse | PublicEmployeeResponse]
    # - Schedule response records.
    schedules: list[ScheduleResponse]
    # - Employee planning requests.
    requests: list[RequestResponse]
    # - Shift exchange offers.
    swaps: list[SwapResponse]
    # - Shared planning configuration.
    settings: SettingsPayload | None
    # - Current generation job.
    job: JobResponse | None
    # - Selected period and cutoff.
    planning: PlanningResponse


# === Class: SwapCandidateResponse ===
# Defines typed fields that Pydantic reads and validates.
class SwapCandidateResponse(ApiResponse):
    # - Employee loaded or being built.
    employee: PublicEmployeeResponse
    shift: ShiftResponse
