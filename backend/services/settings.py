"""Global settings and affected-input tracking to implement."""

from sqlalchemy.orm import Session

from models import User
from schemas import SettingsPayload


def save_settings(db: Session, data: SettingsPayload, actor: User) -> None:
    """Upsert singleton Settings(id=1), resolving qualification name to its FK.

    Save the 25 form fields and mark running AND paused jobs stale without
    modifying their input snapshots. Confirm the existing-period cutoff policy
    before recalculating cutoff dates. Commit the operation atomically.
    """
    raise NotImplementedError("services.settings.save_settings")
