from getpass import getpass

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from pydantic import EmailStr, TypeAdapter, ValidationError

from database import SessionLocal
from models import User
from security import hash_password


def main():
    full_name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")

    if not full_name or len(full_name) > 150:
        raise SystemExit("Name must contain 1–150 characters.")

    try:
        email = str(TypeAdapter(EmailStr).validate_python(email))
    except ValidationError:
        raise SystemExit("Enter a valid email address.") from None
    if len(email) > 254:
        raise SystemExit("Enter an email address.")

    if len(password) < 8:
        raise SystemExit("Use at least 8 characters.")
    if len(password) > 1024:
        raise SystemExit("Use at most 1024 characters.")

    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    try:
        with SessionLocal.begin() as session:
            user = User(
                full_name=full_name,
                email=email,
                password_hash=hash_password(password),
                role="manager",
                is_active=True,
            )
            session.add(user)
    except IntegrityError:
        raise SystemExit(
            "Account creation failed. Check whether the email is already used."
        ) from None
    except SQLAlchemyError:
        raise SystemExit(
            "Database unavailable. Check configuration and initialize tables."
        ) from None

    print("Management account created.")


if __name__ == "__main__":
    main()
