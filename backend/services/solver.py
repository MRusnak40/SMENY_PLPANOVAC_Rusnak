"""Pure solution search to implement from one immutable generation input snapshot."""

from collections.abc import Iterator
from datetime import date
from typing import Any, Literal

CandidateSchedule = dict[tuple[date, Literal["day", "night"]], list[int]]


def generate_schedules(snapshot: dict[str, Any]) -> Iterator[CandidateSchedule]:
    """Yield distinct valid employee assignments; orchestration controls stopping.

    Use employee IDs and (date, shift type) keys. Persistence assigns database
    schedule/shift IDs later. Do not mutate the snapshot or return demo fixtures.
    """
    raise NotImplementedError("services.solver.generate_schedules")
