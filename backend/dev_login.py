"""Optional test-login copies, isolated from the normal authentication schema.

Authentication always uses users.password_hash. Disable DEV_ACCOUNT_PICKER and
run `python dev_login.py --purge` to remove every readable test password.
"""

# - Command-line argument parsing.
import argparse

# - Database models, sessions, and queries.
from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    insert,
    select,
    update,
)
# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User

# Separate metadata keeps this optional table out of the production schema export.
# - Separate optional password-copy table.
test_credentials = Table(
    "dev_login_credentials",
    MetaData(),
    Column(
        "user_id",
        Integer,
        # - ondelete='CASCADE': Linked-record deletion behavior.
        ForeignKey(User.__table__.c.id, ondelete="CASCADE"),
        # - primary_key=True: Column identifies its record.
        primary_key=True,
    ),
    # - nullable=False: Reject database NULL.
    Column("password", String(1024), nullable=False),
    # - nullable=False: Reject database NULL.
    Column("source_password_hash", String(255), nullable=False),
)


# === Method: create_table ===
# Creates the optional test-password table if it is missing.
# Input bind: Engine or connection from caller.
# Returns: None.
def create_table(bind) -> None:
    # - checkfirst=True: Skip existing table operation.
    test_credentials.create(bind, checkfirst=True)


# === Method: remember_password ===
# Stores a verified password copy for the optional test account picker.
# Input db: Open session passed by caller.
# Input user: Account object passed by caller.
# Input password: Submitted password from caller.
# Returns: None.
def remember_password(db: Session, user: User, password: str) -> None:
    # Call only after ordinary password verification, while holding the user lock.
    # - Values prepared for storage.
    values = {"password": password, "source_password_hash": user.password_hash}
    # - scalar(): Read one scalar query result.
    existing = db.scalar(
        # - where(): Keep rows matching these conditions.
        select(test_credentials.c.user_id).where(test_credentials.c.user_id == user.id)
    )
    # - Check whether value is missing.
    if existing is None:
        # - Run the prepared SQL statement.
        # - user_id: Linked account identifier.
        # - **: Pass dictionary as named arguments.
        db.execute(insert(test_credentials).values(user_id=user.id, **values))
    else:
        # - Run the prepared SQL statement.
        db.execute(
            # - where(): Keep rows matching these conditions.
            update(test_credentials)
            .where(test_credentials.c.user_id == user.id)
            # - **: Pass dictionary as named arguments.
            .values(**values)
        )


# === Method: account_rows ===
# Loads accounts and password copies that match the current password hash.
# Input db: Open session passed by caller.
def account_rows(db: Session):
    # A copy from an earlier password stops being offered after a password change.
    # - Run the prepared SQL statement.
    return db.execute(
        # - order_by(): Sort rows by these fields.
        # - outerjoin(): Keep rows without optional matches.
        select(
            User.id,
            User.full_name,
            User.email,
            User.role,
            User.is_active,
            test_credentials.c.password,
        )
        .outerjoin(
            test_credentials,
            (test_credentials.c.user_id == User.id)
            & (test_credentials.c.source_password_hash == User.password_hash),
        )
        .order_by(User.role, User.full_name, User.id)
    )


# === Method: purge ===
# Drops the optional password-copy table and keeps normal accounts.
# Input bind: Engine or connection from caller.
# Returns: None.
def purge(bind) -> None:
    # - checkfirst=True: Skip existing table operation.
    test_credentials.drop(bind, checkfirst=True)


# - Run only when launched directly.
if __name__ == "__main__":
    # - Project API configuration helpers.
    from config import load_config
    # - Project database connection and sessions.
    from database import engine

    # - Command-line argument reader.
    parser = argparse.ArgumentParser(
        # - description: Human-readable field description.
        description="Remove the optional test-password table; preserve users and hashes."
    )
    # - action='store_true': Requested control or exchange action.
    # - required=True: Require this command-line option.
    parser.add_argument("--purge", action="store_true", required=True)
    parser.parse_args()
    # - Check optional test picker flag.
    if load_config().dev_account_picker:
        parser.error(
            "Disable DEV_ACCOUNT_PICKER and restart the backend before purging."
        )
    purge(engine)
    # - Show result in terminal.
    print("Readable test-password copies removed. Normal accounts are unchanged.")
