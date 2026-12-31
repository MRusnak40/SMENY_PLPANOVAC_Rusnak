"""Configuration contracts from DESCRIPTION; evaluation belongs to services/."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel


class RuleInput(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


class DatedRule(RuleInput):
    from_date: date | None = Field(default=None, alias="from")
    to_date: date | None = Field(default=None, alias="to")

    @model_validator(mode="after")
    def valid_dates(self):
        if (self.from_date is None) != (self.to_date is None):
            raise ValueError("Supply both dates or leave both empty.")
        if self.from_date and self.from_date > self.to_date:
            raise ValueError("Start date cannot be after end date.")
        return self


class LimitRuleInput(DatedRule):
    scope: Literal["week", "period"]
    min_day: int | None = Field(default=None, ge=0, le=366)
    max_day: int | None = Field(default=None, ge=0, le=366)
    min_night: int | None = Field(default=None, ge=0, le=366)
    max_night: int | None = Field(default=None, ge=0, le=366)
    min_total: int | None = Field(default=None, ge=0, le=732)
    max_total: int | None = Field(default=None, ge=0, le=732)
    max_hours: float | None = Field(default=None, ge=0, le=8784, allow_inf_nan=False)
    max_consecutive_days: int | None = Field(default=None, ge=1, le=366)
    max_consecutive_nights: int | None = Field(default=None, ge=1, le=366)
    rest_enabled: bool | None = None
    rest_hours: float | None = Field(default=None, ge=0, le=72, allow_inf_nan=False)
    no_double: bool | None = None
    no_day_after_night: bool | None = None

    @model_validator(mode="after")
    def valid_limits(self):
        for kind in ("day", "night", "total"):
            low, high = getattr(self, f"min_{kind}"), getattr(self, f"max_{kind}")
            if low is not None and high is not None and low > high:
                raise ValueError("Minimum cannot exceed maximum.")
            bound = (
                (14 if kind == "total" else 7)
                if self.scope == "week"
                else (732 if kind == "total" else 366)
            )
            if any(value is not None and value > bound for value in (low, high)):
                raise ValueError("Limit exceeds the selected scope.")
        if self.scope == "week" and self.max_hours is not None and self.max_hours > 168:
            raise ValueError("A week has at most 168 hours.")
        if self.rest_enabled is True and (
            self.rest_hours is None or self.rest_hours < 12
        ):
            raise ValueError("Enabled rest needs at least 12 hours.")
        return self


class CoverageProfileInput(RuleInput):
    day_kind: Literal["weekdays", "weekends"]
    shift_type: Literal["day", "night"]
    total: int = Field(ge=0, le=100)
    doctors: int = Field(ge=0, le=100)
    nurses: int = Field(ge=0, le=100)
    qualification: str | None = Field(default=None, max_length=150)
    qualification_count: int = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def feasible_counts(self):
        self.qualification = (self.qualification or "").strip() or None
        if (
            self.doctors + self.nurses > self.total
            or self.qualification_count > self.total
            or self.qualification_count + self.nurses > self.total
        ):
            raise ValueError("Staffing minima cannot exceed the total staffing count.")
        if self.qualification_count and not self.qualification:
            raise ValueError("Choose a qualification for nonzero qualification counts.")
        return self


class CooperationRuleInput(DatedRule):
    relation_type: Literal["blocked", "required"]
    # False suspends the matching standing relation during this interval.
    enabled: bool = True
    colleague_ids: list[Annotated[str, Field(pattern=r"^[1-9][0-9]{0,9}$")]] = Field(
        min_length=1, max_length=1000
    )
    shift_type: Literal["day", "night", "both"] = "both"
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        default_factory=lambda: list(range(7)), min_length=1, max_length=7
    )

    @model_validator(mode="after")
    def distinct_values(self):
        if len(set(self.colleague_ids)) != len(self.colleague_ids) or any(
            int(v) > 2147483647 for v in self.colleague_ids
        ):
            raise ValueError("Use distinct valid employee IDs.")
        if len(set(self.weekdays)) != len(self.weekdays):
            raise ValueError("Weekdays must not repeat.")
        if not self.enabled and not self.from_date:
            raise ValueError("A suspended relation needs a bounded date interval.")
        return self
