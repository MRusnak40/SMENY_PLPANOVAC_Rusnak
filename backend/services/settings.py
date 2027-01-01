"""Global settings and affected-input tracking to implement."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import SettingsPayload
from sqlalchemy import delete
from models import Settings, CoverageProfile
from services import data as shared


# === Method: save_settings ===
# Unfinished: saves validated staffing, limits, and other planning settings.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: None.
def save_settings(db: Session, data: SettingsPayload, actor: User) -> None:
    """Upsert singleton Settings(id=1), resolving qualification name to its FK.

    Save the 25 form fields and mark running AND paused jobs stale without
    modifying their input snapshots. Confirm the existing-period cutoff policy
    before recalculating cutoff dates. Commit the operation atomically.
    """
    # - Stop: service implementation still missing.
    shared.manager(actor)
    shared.check_rules(data.limit_rules)
    values = data.model_dump(exclude={"qualification", "coverage_profiles", "limit_rules"})
    row = db.get(Settings, 1)
    if row is None:
        row = Settings(id=1)
        db.add(row)
    for key, value in values.items():
        setattr(row, key, value)
    row.qualification_id = shared.qualification_id(db, data.qualification)
    db.execute(delete(CoverageProfile))
    for profile in data.coverage_profiles:
        db.add(CoverageProfile(**profile.model_dump(exclude={"qualification"}),
                              qualification_id=shared.qualification_id(db, profile.qualification)))
    shared.replace_limits(db, data.limit_rules)
    # - Existing period deadlines stay unchanged.
    shared.stale(db)
    db.commit()
