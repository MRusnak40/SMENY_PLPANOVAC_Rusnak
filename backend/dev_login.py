"""Optional test-login copies, isolated from the normal authentication schema.

Authentication always uses users.password_hash. Disable DEV_ACCOUNT_PICKER and
run `python dev_login.py --purge` to remove every readable test password.
"""

import argparse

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
from sqlalchemy.orm import Session

from models import User

# Separate metadata keeps this optional table out of the production schema export.
test_credentials = Table(
    "dev_login_credentials",
    MetaData(),
    Column(
        "user_id",
        Integer,
        ForeignKey(User.__table__.c.id, ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("password", String(1024), nullable=False),
    Column("source_password_hash", String(255), nullable=False),
)


def create_table(bind) -> None:
    test_credentials.create(bind, checkfirst=True)


def remember_password(db: Session, user: User, password: str) -> None:
    # Call only after ordinary password verification, while holding the user lock.
    values = {"password": password, "source_password_hash": user.password_hash}
    existing = db.scalar(
        select(test_credentials.c.user_id).where(test_credentials.c.user_id == user.id)
    )
    if existing is None:
        db.execute(insert(test_credentials).values(user_id=user.id, **values))
    else:
        db.execute(
            update(test_credentials)
            .where(test_credentials.c.user_id == user.id)
            .values(**values)
        )


def account_rows(db: Session):
    # A copy from an earlier password stops being offered after a password change.
    return db.execute(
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


def purge(bind) -> None:
    test_credentials.drop(bind, checkfirst=True)


if __name__ == "__main__":
    from config import load_config
    from database import engine

    parser = argparse.ArgumentParser(
        description="Remove the optional test-password table; preserve users and hashes."
    )
    parser.add_argument("--purge", action="store_true", required=True)
    parser.parse_args()
    if load_config().dev_account_picker:
        parser.error(
            "Disable DEV_ACCOUNT_PICKER and restart the backend before purging."
        )
    purge(engine)
    print("Readable test-password copies removed. Normal accounts are unchanged.")
