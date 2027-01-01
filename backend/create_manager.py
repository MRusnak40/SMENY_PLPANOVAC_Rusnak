# - Hidden terminal password input.
from getpass import getpass

# - Database models, sessions, and queries.
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
# - Input validation and schema helpers.
from pydantic import EmailStr, TypeAdapter, ValidationError

# - Project database connection and sessions.
from database import SessionLocal
# - Project database table classes.
from models import User
# - Project authentication and session helpers.
from security import hash_password


# === Method: main ===
# Reads terminal input, validates it, and creates a manager account.
# Inputs: No arguments from caller.
def main():
    # - Name entered in terminal.
    full_name = input("Full name: ").strip()
    # - Normalized account email.
    email = input("Email: ").strip().lower()
    # - Password entered or test-defined.
    password = getpass("Password: ")
    # - Repeated password from terminal.
    confirmation = getpass("Confirm password: ")

    # - Check count, size, or uniqueness.
    # - len(): Count text characters or items.
    if not full_name or len(full_name) > 150:
        # - Stop command with error message.
        raise SystemExit("Name must contain 1–150 characters.")

    # - Handle expected operation failures.
    try:
        # - Normalized account email.
        # - str(): Convert value to text.
        email = str(TypeAdapter(EmailStr).validate_python(email))
    # - Handle invalid input data.
    except ValidationError:
        # - Stop command with error message.
        raise SystemExit("Enter a valid email address.") from None
    # - Check count, size, or uniqueness.
    # - len(): Count text characters or items.
    if len(email) > 254:
        # - Stop command with error message.
        raise SystemExit("Enter an email address.")

    # - Check entered password length.
    # - len(): Count text characters or items.
    if len(password) < 8:
        # - Stop command with error message.
        raise SystemExit("Use at least 8 characters.")
    # - Check entered password length.
    # - len(): Count text characters or items.
    if len(password) > 1024:
        # - Stop command with error message.
        raise SystemExit("Use at most 1024 characters.")

    # - Require both passwords to match.
    if password != confirmation:
        # - Stop command with error message.
        raise SystemExit("Passwords do not match.")

    # - Handle expected operation failures.
    try:
        # - Commit together; rollback on error.
        with SessionLocal.begin() as session:
            # - Account loaded or being created.
            user = User(
                # - full_name: Account full name.
                full_name=full_name,
                # - email: Account email address.
                email=email,
                # - password_hash: Stored password hash.
                password_hash=hash_password(password),
                # - role='manager': Account permission role.
                role="manager",
                # - is_active=True: Account activation flag.
                is_active=True,
            )
            # - Queue record for database saving.
            session.add(user)
    # - Handle violated database constraints.
    except IntegrityError:
        # - Stop command with error message.
        raise SystemExit(
            "Account creation failed. Check whether the email is already used."
        ) from None
    # - Handle database operation failure.
    except SQLAlchemyError:
        # - Stop command with error message.
        raise SystemExit(
            "Database unavailable. Check configuration and initialize tables."
        ) from None

    # - Show result in terminal.
    print("Management account created.")


# - Run only when launched directly.
if __name__ == "__main__":
    main()
