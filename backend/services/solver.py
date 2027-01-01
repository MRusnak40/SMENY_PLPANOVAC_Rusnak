"""Pure solution search from one immutable generation input snapshot."""
# - Inputs: Supplied by calling router.

# - Specialized collection types.
from collections.abc import Iterator
# - Calendar dates, timestamps, and durations.
from datetime import date
# - Type hints and validation metadata.
from typing import Any, Literal

# - Solver output type definition.
CandidateSchedule = dict[tuple[date, Literal["day", "night"]], list[int]]


# === Method: generate_schedules ===
# produces valid schedules from one unchanged planning input snapshot.
# Input snapshot: Generation inputs from calling service.
# Returns: Iterator[CandidateSchedule].
def generate_schedules(snapshot: dict[str, Any]) -> Iterator[CandidateSchedule]:
    """Yield distinct valid employee assignments; orchestration controls stopping.

    Use employee IDs and (date, shift type) keys. Persistence assigns database
    schedule/shift IDs later. Do not mutate the snapshot or return demo fixtures.
    """
    # - Apply validated business operation.
    from services.rules import search
    yield from search(snapshot)
