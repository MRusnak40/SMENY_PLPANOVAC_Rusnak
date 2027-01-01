"""Configuration contracts from DESCRIPTION; evaluation belongs to services/."""
# - Types: str=text; int=whole number.
# - Types: bool=True/False; float=decimal number.
# - None: No value is provided.
# - list[T]: List containing T values.
# - T | None: Optional value type.
# - Field: Input rules and defaults.
# - Literal: Accept listed values only.
# - Validators: Pydantic runs these automatically.

# - Calendar dates, timestamps, and durations.
from datetime import date
# - Type hints and validation metadata.
from typing import Annotated, Literal

# - Input validation and schema helpers.
from pydantic import BaseModel, ConfigDict, Field, model_validator
# - Input validation and schema helpers.
from pydantic.alias_generators import to_camel


# === Class: RuleInput ===
# Defines typed fields that Pydantic reads and validates.
class RuleInput(BaseModel):
    # - Pydantic parsing and naming settings.
    model_config = ConfigDict(
        # - alias_generator: Generate external field names.
        # - populate_by_name=True: Accept Python field names too.
        # - extra='forbid': Handling of unknown input fields.
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


# === Class: DatedRule ===
# Defines typed fields that Pydantic reads and validates.
class DatedRule(RuleInput):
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

    # === Method: valid_dates ===
    # Requires both dates together and checks their order.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_dates(self):
        # - Check date range validity.
        if (self.from_date is None) != (self.to_date is None):
            # - Reject values breaking this rule.
            raise ValueError("Supply both dates or leave both empty.")
        # - Check date range validity.
        if self.from_date and self.from_date > self.to_date:
            # - Reject values breaking this rule.
            raise ValueError("Start date cannot be after end date.")
        # - Return the validated model instance.
        return self


# === Class: LimitRuleInput ===
# Defines typed fields that Pydantic reads and validates.
class LimitRuleInput(DatedRule):
    # - Weekly or period limits.
    scope: Literal["week", "period"]
    # - Minimum day shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=366: Maximum allowed value, included.
    min_day: int | None = Field(default=None, ge=0, le=366)
    # - Maximum day shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=366: Maximum allowed value, included.
    max_day: int | None = Field(default=None, ge=0, le=366)
    # - Minimum night shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=366: Maximum allowed value, included.
    min_night: int | None = Field(default=None, ge=0, le=366)
    # - Maximum night shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=366: Maximum allowed value, included.
    max_night: int | None = Field(default=None, ge=0, le=366)
    # - Minimum total shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=732: Maximum allowed value, included.
    min_total: int | None = Field(default=None, ge=0, le=732)
    # - Maximum total shift count.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=732: Maximum allowed value, included.
    max_total: int | None = Field(default=None, ge=0, le=732)
    # - Maximum working hours.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=8784: Maximum allowed value, included.
    # - allow_inf_nan=False: Reject infinity and NaN.
    max_hours: float | None = Field(default=None, ge=0, le=8784, allow_inf_nan=False)
    # - Maximum consecutive day shifts.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=1: Minimum allowed value, included.
    # - le=366: Maximum allowed value, included.
    max_consecutive_days: int | None = Field(default=None, ge=1, le=366)
    # - Maximum consecutive night shifts.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=1: Minimum allowed value, included.
    # - le=366: Maximum allowed value, included.
    max_consecutive_nights: int | None = Field(default=None, ge=1, le=366)
    # - Enable minimum rest rule.
    rest_enabled: bool | None = None
    # - Minimum rest in hours.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=72: Maximum allowed value, included.
    # - allow_inf_nan=False: Reject infinity and NaN.
    rest_hours: float | None = Field(default=None, ge=0, le=72, allow_inf_nan=False)
    # - Prevent same-day double shifts.
    no_double: bool | None = None
    # - Prevent day after night.
    no_day_after_night: bool | None = None

    # === Method: valid_limits ===
    # Checks that minimums, maximums, and related limit values agree.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def valid_limits(self):
        # - Process each listed option.
        for kind in ("day", "night", "total"):
            # - Unpack values into separate variables.
            # - getattr(): Read attribute using its name.
            low, high = getattr(self, f"min_{kind}"), getattr(self, f"max_{kind}")
            # - Check whether value is missing.
            if low is not None and high is not None and low > high:
                # - Reject values breaking this rule.
                raise ValueError("Minimum cannot exceed maximum.")
            bound = (
                (14 if kind == "total" else 7)
                if self.scope == "week"
                else (732 if kind == "total" else 366)
            )
            # - Check whether value is missing.
            if any(value is not None and value > bound for value in (low, high)):
                # - Reject values breaking this rule.
                raise ValueError("Limit exceeds the selected scope.")
        # - Check whether value is missing.
        if self.scope == "week" and self.max_hours is not None and self.max_hours > 168:
            # - Reject values breaking this rule.
            raise ValueError("A week has at most 168 hours.")
        # - Check required rest duration.
        if self.rest_enabled is True and (
            self.rest_hours is None or self.rest_hours < 12
        ):
            # - Reject values breaking this rule.
            raise ValueError("Enabled rest needs at least 12 hours.")
        # - Return the validated model instance.
        return self


# === Class: CoverageProfileInput ===
# Defines typed fields that Pydantic reads and validates.
class CoverageProfileInput(RuleInput):
    # - Weekday or weekend category.
    day_kind: Literal["weekdays", "weekends"]
    # - Day, night, or both.
    shift_type: Literal["day", "night"]
    # - Required total staffing.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    total: int = Field(ge=0, le=100)
    # - Required doctor count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    doctors: int = Field(ge=0, le=100)
    # - Required nurse count.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    nurses: int = Field(ge=0, le=100)
    # - Required qualification name.
    # - Apply Pydantic field validation settings.
    # - default=None: Value when field is omitted.
    # - max_length=150: Maximum text or list length.
    qualification: str | None = Field(default=None, max_length=150)
    # - Required qualified doctor count.
    # - Apply Pydantic field validation settings.
    # - default=0: Value when field is omitted.
    # - ge=0: Minimum allowed value, included.
    # - le=100: Maximum allowed value, included.
    qualification_count: int = Field(default=0, ge=0, le=100)

    # === Method: feasible_counts ===
    # Checks that staffing and qualification counts fit the total.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def feasible_counts(self):
        # - Required qualification name.
        self.qualification = (self.qualification or "").strip() or None
        # - Require staffing counts within total.
        if (
            self.doctors + self.nurses > self.total
            or self.qualification_count > self.total
            or self.qualification_count + self.nurses > self.total
        ):
            # - Reject values breaking this rule.
            raise ValueError("Staffing minima cannot exceed the total staffing count.")
        # - Require qualification for nonzero count.
        if self.qualification_count and not self.qualification:
            # - Reject values breaking this rule.
            raise ValueError("Choose a qualification for nonzero qualification counts.")
        # - Return the validated model instance.
        return self


# === Class: CooperationRuleInput ===
# Defines typed fields that Pydantic reads and validates.
class CooperationRuleInput(DatedRule):
    # - Blocked or required relation.
    relation_type: Literal["blocked", "required"]
    # False suspends the matching standing relation during this interval.
    # - Rule activation or suspension.
    enabled: bool = True
    # - Related employee identifiers.
    # - Apply Pydantic field validation settings.
    # - pattern='^[1-9][0-9]{0,9}$': Required text format.
    colleague_ids: list[Annotated[str, Field(pattern=r"^[1-9][0-9]{0,9}$")]] = Field(
        # - min_length=1: Minimum text or list length.
        # - max_length=1000: Maximum text or list length.
        min_length=1, max_length=1000
    )
    # - Day, night, or both.
    shift_type: Literal["day", "night", "both"] = "both"
    # - Weekday numbers, Monday first.
    # - Apply Pydantic field validation settings.
    # - ge=0: Minimum allowed value, included.
    # - le=6: Maximum allowed value, included.
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        # - default_factory: Create a fresh default value.
        # - min_length=1: Minimum text or list length.
        # - max_length=7: Maximum text or list length.
        # - lambda: Small unnamed callback function.
        default_factory=lambda: list(range(7)), min_length=1, max_length=7
    )

    # === Method: distinct_values ===
    # Checks unique colleagues, weekdays, and dated rule suspensions.
    # Input self: Model instance built by Pydantic.
    # - Pydantic validates related model fields.
    # - mode='after': Run after field parsing.
    @model_validator(mode="after")
    def distinct_values(self):
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        # - set(): Build collection without duplicate values.
        if len(set(self.colleague_ids)) != len(self.colleague_ids) or any(
            # - int(): Convert to whole number.
            int(v) > 2147483647 for v in self.colleague_ids
        ):
            # - Reject values breaking this rule.
            raise ValueError("Use distinct valid employee IDs.")
        # - Check count, size, or uniqueness.
        # - len(): Count text characters or items.
        # - set(): Build collection without duplicate values.
        if len(set(self.weekdays)) != len(self.weekdays):
            # - Reject values breaking this rule.
            raise ValueError("Weekdays must not repeat.")
        # - Check date range validity.
        if not self.enabled and not self.from_date:
            # - Reject values breaking this rule.
            raise ValueError("A suspended relation needs a bounded date interval.")
        # - Return the validated model instance.
        return self
