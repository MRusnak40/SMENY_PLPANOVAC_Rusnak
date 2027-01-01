"""Global settings and affected-input tracking to implement."""
# - Inputs: Supplied by calling router.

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
# saves validated staffing, limits, and other planning settings.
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
    # - Apply validated business operation.
    shared.manager(actor)
    # - Serialize mutations before validating inputs.
    shared.lock_inputs(db)
    # - Reject conflicting overlapping limit rules.
    shared.check_rules(data.limit_rules, True)
    # - Validated values for persistence.
    values = data.model_dump(exclude={"qualification", "coverage_profiles", "limit_rules"})
    # - Selected database record.
    row = db.get(Settings, 1)
    # - Check whether data is missing.
    if row is None:
        # - Selected database record.
        row = Settings(id=1)
        # - Queue record for database saving.
        db.add(row)
    for key, value in values.items():
        setattr(row, key, value)
    row.qualification_id = shared.qualification_id(db, data.qualification)
    # - Execute prepared SQL statement.
    db.execute(delete(CoverageProfile))
    for profile in data.coverage_profiles:
        # - Queue record for database saving.
        db.add(CoverageProfile(**profile.model_dump(exclude={"qualification"}),
                              qualification_id=shared.qualification_id(db, profile.qualification)))
    # - Replace validated stored limit rules.
    shared.replace_limits(db, data.limit_rules)
    # - Existing period deadlines stay unchanged.
    shared.stale(db)
    # - Commit all related changes together.
    db.commit()
