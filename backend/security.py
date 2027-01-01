"""Password helpers and server-side session infrastructure, separate from planning logic."""
# - CSRF: Prevent unwanted authenticated changes.
# - CORS: Browser cross-origin access rules.

# - Standard library hash functions.
import hashlib
# - JSON text conversion helpers.
import json
# - Text pattern matching helpers.
import re
# - Secure random token generation helpers.
import secrets
# - Specialized collection types.
from collections import OrderedDict, deque
# - Calendar dates, timestamps, and durations.
from datetime import UTC, datetime, timedelta
# - Thread locks and synchronization.
from threading import Lock
# - Elapsed-time clock helpers.
from time import monotonic

# - HTTP framework and dependency helpers.
from fastapi import HTTPException, Request, Response
# - Password hashing and verification library.
from pwdlib import PasswordHash
# - Password hashing and verification library.
from pwdlib.exceptions import HashVerificationError, UnknownHashError
# - Database models, sessions, and queries.
from sqlalchemy import delete, event, func, inspect, select, update
# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project API configuration helpers.
from config import ApiConfig
# - Project database table classes.
from models import (
    AuthSession,
    Employee,
    EmployeeQualification,
    Qualification,
    RefreshToken,
    User,
)
# - Project input and response schemas.
from schemas import UserResponse

# - Password library default settings.
password_hasher = PasswordHash.recommended()


# === Method: hash_password ===
# Creates a password hash using the installed password library.
# Input plain_password: Submitted password from caller.
# Returns: str.
def hash_password(plain_password: str) -> str:
    # - Return the computed result.
    return password_hasher.hash(plain_password)


# === Method: verify_password ===
# Checks a submitted password against the stored password hash.
# Input plain_password: Submitted password from caller.
# Input stored_hash: Saved password hash from caller.
# Returns: bool.
def verify_password(
    plain_password: str,
    stored_hash: str,
) -> bool:
    # - Return the computed result.
    return password_hasher.verify(plain_password, stored_hash)


# - Hash for missing-account verification.
_DUMMY_HASH = hash_password("unused-authentication-timing-password")
# - Required random token format.
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")


# === Method: token_digest ===
# Converts a token into its SHA-256 digest for database storage.
# Input token: Token string passed by caller.
# Returns: str.
def token_digest(token: str) -> str:
    # - Return the computed result.
    return hashlib.sha256(token.encode("ascii")).hexdigest()


# === Method: read_session_token ===
# Reads and checks the format of the access cookie.
# Input request: HTTP request supplied by FastAPI.
# Input config: Settings from dependency or caller.
# Returns: str | None.
def read_session_token(request: Request, config: ApiConfig) -> str | None:
    value = request.cookies.get(config.session_cookie, "")
    # - Return the computed result.
    return value if _TOKEN.fullmatch(value) else None


# === Method: read_refresh_token ===
# Reads and checks the format of the refresh cookie.
# Input request: HTTP request supplied by FastAPI.
# Input config: Settings from dependency or caller.
# Returns: str | None.
def read_refresh_token(request: Request, config: ApiConfig) -> str | None:
    value = request.cookies.get(config.refresh_cookie, "")
    # - Return the computed result.
    return value if _TOKEN.fullmatch(value) else None


# === Method: _utc ===
# Converts a timestamp to UTC and handles SQLite test timestamps.
# Input value: Value passed by caller.
# Returns: datetime.
def _utc(value: datetime) -> datetime:
    # PostgreSQL returns aware timestamps; SQLite test fixtures omit the offset.
    # - Return the computed result.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# === Method: credential_digest ===
# Builds a digest of account fields so changes invalidate sessions.
# Input user: Account object passed by caller.
# Returns: str.
def credential_digest(user: User) -> str:
    # Password, email or privilege changes invalidate old sessions automatically.
    # - Values prepared for storage.
    values = [user.password_hash, user.email, user.role, user.is_active]
    # - Return the computed result.
    return hashlib.sha256(
        json.dumps(values, separators=(",", ":")).encode()
    ).hexdigest()


# === Method: revoke_user_sessions ===
# Deletes access and refresh records for one user in this transaction.
# Input db: Open session passed by caller.
# Input user_id: Record ID supplied by caller.
# Returns: None.
def revoke_user_sessions(db: Session, user_id: int) -> None:
    """Use in the same transaction when changing credentials with bulk/raw SQL."""
    # - Run the prepared SQL statement.
    # - with_for_update(): Lock selected rows during transaction.
    # - where(): Keep rows matching these conditions.
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    # - Run the prepared SQL statement.
    # - where(): Keep rows matching these conditions.
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
    # - Run the prepared SQL statement.
    # - where(): Keep rows matching these conditions.
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))


# === Method: revoke_changed_credentials ===
# Deletes sessions before SQLAlchemy saves changed account credentials.
# Input mapper: Model mapping supplied by SQLAlchemy.
# Input connection: Open connection supplied by SQLAlchemy.
# Input user: Account object passed by caller.
# Returns: None.
# - SQLAlchemy calls this event handler.
@event.listens_for(User, "before_update")
def revoke_changed_credentials(mapper, connection, user: User) -> None:
    # Revocation must survive a later change back to the original role/email.
    # - SQLAlchemy account change tracking.
    state = inspect(user)
    # - Detect changed account security fields.
    if any(
        state.attrs[name].history.has_changes()
        for name in ("password_hash", "email", "role", "is_active")
    ):
        # All token operations lock the user first, avoiding reversed row-lock order.
        # - Run the prepared SQL statement.
        # - with_for_update(): Lock selected rows during transaction.
        # - where(): Keep rows matching these conditions.
        connection.execute(select(User.id).where(User.id == user.id).with_for_update())
        # - Run the prepared SQL statement.
        # - where(): Keep rows matching these conditions.
        connection.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        # - Run the prepared SQL statement.
        # - where(): Keep rows matching these conditions.
        connection.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))


# === Method: authenticate_user ===
# Checks the email, password, and account activation state.
# Input db: Open session passed by caller.
# Input email: Account email from caller.
# Input password: Submitted password from caller.
# Returns: User.
def authenticate_user(db: Session, email: str, password: str) -> User:
    # - Account loaded or being created.
    # - scalar(): Read one scalar query result.
    user = db.scalar(
        # - with_for_update(): Lock selected rows during transaction.
        # - where(): Keep rows matching these conditions.
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    )
    # - Handle expected operation failures.
    try:
        # - Password verification result.
        valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    # - Handle the selected exception type.
    except (HashVerificationError, UnknownHashError):
        verify_password(password, _DUMMY_HASH)
        # - Password verification result.
        valid = False
    # - Check expiry and account validity.
    if not valid or user is None or not user.is_active:
        # - Reject missing or invalid login.
        raise HTTPException(401, "Neplatný e-mail nebo heslo.")
    # - Return the prepared result.
    return user


# === Method: user_response ===
# Builds the public signed-in account response and maps the manager role.
# Input db: Open session passed by caller.
# Input user: Account object passed by caller.
# Returns: UserResponse.
def user_response(db: Session, user: User) -> UserResponse:
    # - Employee loaded or being built.
    employee = db.get(Employee, user.id)
    # - Check the current account role.
    if employee is None and user.role == "staff":
        # - Reject forbidden user action.
        raise HTTPException(403, "Účet zaměstnance není dokončený.")
    # - Qualification names loaded from database.
    qualifications = (
        list(
            # - scalars(): Read scalar query result values.
            db.scalars(
                # - order_by(): Sort rows by these fields.
                # - where(): Keep rows matching these conditions.
                # - join(): Join rows with matching identifiers.
                select(Qualification.name)
                .join(
                    EmployeeQualification,
                    EmployeeQualification.qualification_id == Qualification.id,
                )
                .where(EmployeeQualification.employee_id == user.id)
                .order_by(Qualification.name)
            )
        )
        if employee
        else []
    )
    # - Return the computed result.
    return UserResponse(
        # - id: Record identifier.
        # - str(): Convert value to text.
        id=str(user.id),
        # - name: Display name.
        name=user.full_name,
        # - email: Account email address.
        email=user.email,
        # - role: Account permission role.
        role="admin" if user.role == "manager" else "staff",
        # - profession: Displayed profession name.
        profession=employee.profession if employee else "Vedení",
        # - profession_type: Doctor or nurse category.
        profession_type=employee.profession_type if employee else None,
        # - qualifications: Employee qualification names.
        qualifications=qualifications,
    )


# === Method: set_session_cookies ===
# Adds access, refresh, and CSRF cookies with the correct lifetime.
# Input response: Response from caller or FastAPI.
# Input config: Settings from dependency or caller.
# Input token: Token string passed by caller.
# Input refresh: New refresh token from caller.
# Input csrf: New CSRF token from caller.
# Input refresh_expires_at: Refresh deadline from calling method.
# Returns: None.
def set_session_cookies(
    response: Response,
    config: ApiConfig,
    token: str,
    refresh: str,
    csrf: str,
    refresh_expires_at: datetime,
) -> None:
    # - Remaining lifetime or size budget.
    remaining = max(
        # - int(): Convert to whole number.
        1, int((_utc(refresh_expires_at) - datetime.now(UTC)).total_seconds())
    )
    # - Process each listed option.
    for name, value, http_only, path, max_age in (
        (
            config.access_cookie,
            token,
            True,
            "/",
            min(config.access_ttl_seconds, remaining),
        ),
        (config.refresh_cookie, refresh, True, "/api/auth", remaining),
        (config.csrf_cookie, csrf, False, "/", remaining),
    ):
        # - Write cookie into HTTP response.
        response.set_cookie(
            name,
            value,
            # - max_age: Cookie lifetime in seconds.
            max_age=max_age,
            # - secure: Send cookie over HTTPS only.
            secure=config.cookie_secure,
            # - httponly: Block JavaScript cookie access.
            httponly=http_only,
            # - samesite='strict': Restrict cross-site cookie sending.
            samesite="strict",
            # - path: URL path or filesystem location.
            path=path,
        )
    # - Expire cookie in HTTP response.
    response.delete_cookie(
        "__Host-shift_session" if config.cookie_secure else "shift_session",
        # - path='/': URL path or filesystem location.
        path="/",
        # - secure: Send cookie over HTTPS only.
        secure=config.cookie_secure,
        # - httponly=True: Block JavaScript cookie access.
        httponly=True,
        # - samesite='strict': Restrict cross-site cookie sending.
        samesite="strict",
    )


# === Method: clear_session_cookies ===
# Removes authentication cookies from the browser response.
# Input response: Response from caller or FastAPI.
# Input config: Settings from dependency or caller.
# Returns: None.
def clear_session_cookies(response: Response, config: ApiConfig) -> None:
    # - Process each listed option.
    for name, http_only, path in (
        (config.access_cookie, True, "/"),
        (config.refresh_cookie, True, "/api/auth"),
        (config.csrf_cookie, False, "/"),
        (
            "__Host-shift_session" if config.cookie_secure else "shift_session",
            True,
            "/",
        ),
    ):
        # - Expire cookie in HTTP response.
        response.delete_cookie(
            name,
            # - path: URL path or filesystem location.
            path=path,
            # - secure: Send cookie over HTTPS only.
            secure=config.cookie_secure,
            # - httponly: Block JavaScript cookie access.
            httponly=http_only,
            # - samesite='strict': Restrict cross-site cookie sending.
            samesite="strict",
        )


# === Method: _revoke_family ===
# Deletes access and refresh records belonging to one login family.
# Input db: Open session passed by caller.
# Input family_id: Record ID supplied by caller.
# Returns: None.
def _revoke_family(db: Session, family_id: str) -> None:
    # - Access digests in login family.
    # - where(): Keep rows matching these conditions.
    access_hashes = select(RefreshToken.access_token_hash).where(
        RefreshToken.family_id == family_id
    )
    # - Run the prepared SQL statement.
    db.execute(
        # - where(): Keep rows matching these conditions.
        delete(AuthSession).where(AuthSession.token_hash.in_(access_hashes)),
        # - execution_options: SQLAlchemy execution settings.
        execution_options={"synchronize_session": False},
    )
    # - Run the prepared SQL statement.
    db.execute(
        # - where(): Keep rows matching these conditions.
        delete(RefreshToken).where(RefreshToken.family_id == family_id),
        # - execution_options: SQLAlchemy execution settings.
        execution_options={"synchronize_session": False},
    )


# === Method: _mint_pair ===
# Creates random tokens and queues their database records without committing.
# Input db: Open session passed by caller.
# Input user: Account object passed by caller.
# Input config: Settings from dependency or caller.
# Input family_id: Record ID supplied by caller.
# Input expires_at: Absolute deadline from calling method.
# Returns: tuple[str, str, str].
def _mint_pair(
    db: Session, user: User, config: ApiConfig, family_id: str, expires_at: datetime
) -> tuple[str, str, str]:
    # - Current time for expiry checks.
    now = datetime.now(UTC)
    # - Reject already expired login deadline.
    if expires_at <= now:
        # - Reject missing or invalid login.
        raise HTTPException(401, "Přihlášení vypršelo. Přihlas se znovu.")
    # - Unpack values into separate variables.
    access, refresh, csrf = (secrets.token_urlsafe(32) for _ in range(3))
    # - Unpack values into separate variables.
    fingerprint, csrf_hash = credential_digest(user), token_digest(csrf)
    # - Queue record for database saving.
    db.add(
        AuthSession(
            # - token_hash: Stored token digest.
            token_hash=token_digest(access),
            # - user_id: Linked account identifier.
            user_id=user.id,
            # - csrf_hash: Stored CSRF token digest.
            csrf_hash=csrf_hash,
            # - credential_hash: Account state digest.
            credential_hash=fingerprint,
            # - created_at: Record creation time.
            created_at=now,
            # - expires_at: Absolute expiration time.
            expires_at=min(
                now + timedelta(seconds=config.access_ttl_seconds), expires_at
            ),
        )
    )
    # - Queue record for database saving.
    db.add(
        RefreshToken(
            # - token_hash: Stored token digest.
            token_hash=token_digest(refresh),
            # - family_id: One login session family.
            family_id=family_id,
            # - user_id: Linked account identifier.
            user_id=user.id,
            # - access_token_hash: Linked access token digest.
            access_token_hash=token_digest(access),
            # - csrf_hash: Stored CSRF token digest.
            csrf_hash=csrf_hash,
            # - credential_hash: Account state digest.
            credential_hash=fingerprint,
            # - created_at: Record creation time.
            created_at=now,
            # - expires_at: Absolute expiration time.
            expires_at=expires_at,
        )
    )
    # - Return the computed result.
    return access, refresh, csrf


# === Method: _check_csrf ===
# Checks the submitted CSRF token against its stored digest.
# Input value: Value passed by caller.
# Input expected: Expected digest loaded from session.
# Returns: None.
def _check_csrf(value: str | None, expected: str) -> None:
    # - Check permitted file/text format.
    if (
        not value
        or not _TOKEN.fullmatch(value)
        or not secrets.compare_digest(token_digest(value), expected)
    ):
        # - Reject forbidden user action.
        raise HTTPException(403, "Chybí platný CSRF token. Přihlas se znovu.")


# === Method: start_session ===
# Replaces this login session and sends new cookies after committing.
# Input db: Open session passed by caller.
# Input request: HTTP request supplied by FastAPI.
# Input response: Response from caller or FastAPI.
# Input user: Account object passed by caller.
# Input config: Settings from dependency or caller.
# Returns: None.
def start_session(
    db: Session, request: Request, response: Response, user: User, config: ApiConfig
) -> None:
    # - Current time for expiry checks.
    now = datetime.now(UTC)
    # Successful password authentication holds the user lock until this commit.
    # - Previously issued refresh cookie.
    old_refresh = read_refresh_token(request, config)
    # - Find previous refresh login family.
    if old_refresh:
        # - Previously stored login record.
        previous = db.get(RefreshToken, token_digest(old_refresh))
        # - Check whether value is missing.
        if previous is not None and previous.user_id == user.id:
            # - Revoke the entire login family.
            _revoke_family(db, previous.family_id)
    else:
        # - Previously issued access cookie.
        old_access = read_session_token(request, config)
        # - Find previous access login family.
        if old_access:
            # - Previously stored login record.
            # - scalar(): Read one scalar query result.
            previous = db.scalar(
                # - where(): Keep rows matching these conditions.
                select(RefreshToken).where(
                    RefreshToken.access_token_hash == token_digest(old_access),
                    RefreshToken.user_id == user.id,
                )
            )
            # - Check whether value is missing.
            if previous is not None:
                # - Revoke the entire login family.
                _revoke_family(db, previous.family_id)
    # - Run the prepared SQL statement.
    db.execute(
        # - where(): Keep rows matching these conditions.
        delete(AuthSession).where(
            AuthSession.user_id == user.id, AuthSession.expires_at <= now
        ),
        # - execution_options: SQLAlchemy execution settings.
        execution_options={"synchronize_session": False},
    )
    # - Run the prepared SQL statement.
    db.execute(
        # - where(): Keep rows matching these conditions.
        delete(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.expires_at <= now
        ),
        # - execution_options: SQLAlchemy execution settings.
        execution_options={"synchronize_session": False},
    )
    # - Absolute session expiry time.
    expires_at = now + timedelta(seconds=config.refresh_ttl_seconds)
    # - Unpack values into separate variables.
    access, refresh, csrf = _mint_pair(
        db, user, config, secrets.token_hex(16), expires_at
    )
    # - Save the whole database transaction.
    db.commit()
    # - Add newly issued session cookies.
    set_session_cookies(response, config, access, refresh, csrf, expires_at)


# === Method: _locked_refresh ===
# Locks the user and refresh record before changing their session.
# Input db: Open session passed by caller.
# Input token_hash: Token digest passed by caller.
# Returns: tuple[RefreshToken, User] | None.
def _locked_refresh(db: Session, token_hash: str) -> tuple[RefreshToken, User] | None:
    # - Potential matching refresh record.
    candidate = db.get(RefreshToken, token_hash)
    # - Check whether value is missing.
    if candidate is None:
        # - Return this fixed result.
        return None
    # - Account loaded or being created.
    # - scalar(): Read one scalar query result.
    # - with_for_update(): Lock selected rows during transaction.
    # - where(): Keep rows matching these conditions.
    user = db.scalar(select(User).where(User.id == candidate.user_id).with_for_update())
    # - Selected database record.
    # - scalar(): Read one scalar query result.
    record = db.scalar(
        # - with_for_update(): Lock selected rows during transaction.
        # - where(): Keep rows matching these conditions.
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
        # - populate_existing=True: Reload objects from database.
        .execution_options(populate_existing=True)
    )
    # - Return the computed result.
    return (record, user) if record is not None and user is not None else None


# === Method: refresh_session ===
# Uses a refresh token once and replaces the token pair.
# Input db: Open session passed by caller.
# Input request: HTTP request supplied by FastAPI.
# Input response: Response from caller or FastAPI.
# Input config: Settings from dependency or caller.
# Input csrf_token: Token from X-CSRF-Token request header.
# Returns: UserResponse.
def refresh_session(
    db: Session,
    request: Request,
    response: Response,
    config: ApiConfig,
    csrf_token: str | None,
) -> UserResponse:
    # - Token read from request cookies.
    token = read_refresh_token(request, config)
    # - Locked refresh record and account.
    locked = _locked_refresh(db, token_digest(token)) if token else None
    # - Check whether value is missing.
    if locked is None:
        # - Reject missing or invalid login.
        raise HTTPException(401, "Obnovení přihlášení není platné.")
    # - Unpack values into separate variables.
    record, user = locked
    # - Unpack values into separate variables.
    now, expires_at = datetime.now(UTC), _utc(record.expires_at)
    # - Reject session after credential changes.
    if (
        expires_at <= now
        or not user.is_active
        or not secrets.compare_digest(record.credential_hash, credential_digest(user))
    ):
        # - Revoke the entire login family.
        _revoke_family(db, record.family_id)
        # - Save the whole database transaction.
        db.commit()
        # - Reject missing or invalid login.
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    # - Check session-bound CSRF token.
    _check_csrf(csrf_token, record.csrf_hash)
    # - Reject already consumed refresh token.
    if record.used_at is not None:
        # Keep spent tokens until absolute expiry so replay revokes their family.
        # - Revoke the entire login family.
        _revoke_family(db, record.family_id)
        # - Save the whole database transaction.
        db.commit()
        # - Reject missing or invalid login.
        raise HTTPException(401, "Opakované použití refresh tokenu. Přihlas se znovu.")
    # - Operation output for further checks.
    result = user_response(db, user)
    # - Result of single-use token update.
    claimed = db.execute(
        # - where(): Keep rows matching these conditions.
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == record.token_hash, RefreshToken.used_at.is_(None)
        )
        # - used_at: Refresh token consumption time.
        .values(used_at=now),
        # - execution_options: SQLAlchemy execution settings.
        execution_options={"synchronize_session": False},
    )
    # - Require exactly one token update.
    if claimed.rowcount != 1:
        # - Revoke the entire login family.
        _revoke_family(db, record.family_id)
        # - Save the whole database transaction.
        db.commit()
        # - Reject missing or invalid login.
        raise HTTPException(401, "Obnovení přihlášení již bylo použito.")
    # - Run the prepared SQL statement.
    db.execute(
        # - where(): Keep rows matching these conditions.
        delete(AuthSession).where(AuthSession.token_hash == record.access_token_hash)
    )
    # - Unpack values into separate variables.
    access, refresh, csrf = _mint_pair(db, user, config, record.family_id, expires_at)
    # - Save the whole database transaction.
    db.commit()
    # - Add newly issued session cookies.
    set_session_cookies(response, config, access, refresh, csrf, expires_at)
    # - Return the prepared result.
    return result


# === Method: end_session ===
# Checks logout protection, revokes this login family, and clears cookies.
# Input db: Open session passed by caller.
# Input request: HTTP request supplied by FastAPI.
# Input response: Response from caller or FastAPI.
# Input config: Settings from dependency or caller.
# Input csrf_token: Token from X-CSRF-Token request header.
# Returns: None.
def end_session(
    db: Session,
    request: Request,
    response: Response,
    config: ApiConfig,
    csrf_token: str | None,
) -> None:
    # - Token read from request cookies.
    token = read_refresh_token(request, config)
    # - Continue with supplied refresh token.
    if token:
        # - Locked refresh record and account.
        locked = _locked_refresh(db, token_digest(token))
    else:
        # - Locked refresh record and account.
        locked = None
    # - Check whether value is missing.
    if locked is None:
        access = read_session_token(request, config)
        # - Potential matching refresh record.
        candidate = (
            # - scalar(): Read one scalar query result.
            db.scalar(
                # - where(): Keep rows matching these conditions.
                select(RefreshToken).where(
                    RefreshToken.access_token_hash == token_digest(access),
                    RefreshToken.used_at.is_(None),
                )
            )
            if access
            else None
        )
        # - Locked refresh record and account.
        locked = (
            _locked_refresh(db, candidate.token_hash) if candidate is not None else None
        )
    # - Check whether value is missing.
    if locked is not None:
        # - Unpack values into separate variables.
        record, _ = locked
        # - Check session-bound CSRF token.
        _check_csrf(csrf_token, record.csrf_hash)
        # - Revoke the entire login family.
        _revoke_family(db, record.family_id)
        # - Save the whole database transaction.
        db.commit()
    # - Remove cookies from browser response.
    clear_session_cookies(response, config)


# === Method: authenticated_user ===
# Checks access, account state, session expiry, and mutation protection.
# Input db: Open session passed by caller.
# Input request: HTTP request supplied by FastAPI.
# Input config: Settings from dependency or caller.
# Input csrf_token: Token from X-CSRF-Token request header.
# Returns: User.
def authenticated_user(
    db: Session, request: Request, config: ApiConfig, csrf_token: str | None = None
) -> User:
    # - Token read from request cookies.
    token = read_session_token(request, config)
    # - Check whether value is missing.
    if token is None:
        # - Reject missing or invalid login.
        raise HTTPException(401, "Přihlášení je vyžadováno.")
    # - Selected database record.
    row = db.execute(
        # - where(): Keep rows matching these conditions.
        # - join(): Join rows with matching identifiers.
        select(User, AuthSession)
        .join(AuthSession, AuthSession.user_id == User.id)
        .join(
            RefreshToken,
            (RefreshToken.access_token_hash == AuthSession.token_hash)
            & (RefreshToken.user_id == User.id),
        )
        .where(
            AuthSession.token_hash == token_digest(token),
            AuthSession.expires_at > datetime.now(UTC),
            User.is_active.is_(True),
            RefreshToken.used_at.is_(None),
            RefreshToken.expires_at > datetime.now(UTC),
        )
    ).first()
    # - Check whether value is missing.
    if row is None:
        # - Reject missing or invalid login.
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    # - Unpack values into separate variables.
    user, session = row
    # - Reject session after credential changes.
    if not secrets.compare_digest(session.credential_hash, credential_digest(user)):
        # - Reject missing or invalid login.
        raise HTTPException(401, "Údaje účtu se změnily. Přihlas se znovu.")
    # - Protect requests that change data.
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        # - Check session-bound CSRF token.
        _check_csrf(csrf_token, session.csrf_hash)
    request.state.session_hash = session.token_hash
    # - Return the prepared result.
    return user


# === Class: LoginThrottle ===
# Tracks recent failed login attempts in this process.
class LoginThrottle:
    """Bounded per-process throttling for the current single-worker deployment."""

    # === Method: __init__ ===
    # Creates the login-attempt tracker with its limit and time window.
    # Input self: Current instance created by Python.
    # Input limit: Maximum count supplied by caller.
    # Input window: Attempt window length in seconds.
    # Returns: None.
    def __init__(self, limit: int = 5, window: int = 60) -> None:
        # - Unpack values into separate variables.
        self.limit, self.window = limit, window
        # - Collected attempts or log records.
        self.entries: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()
        self.lock = Lock()

    # === Method: check ===
    # Records a login attempt and rejects attempts above the time-window limit.
    # Input self: Current instance created by Python.
    # Input key: Client and email from caller.
    # Returns: None.
    def check(self, key: tuple[str, str]) -> None:
        # - Current time for expiry checks.
        now = monotonic()
        # - Protect shared state across threads.
        with self.lock:
            # - Collected attempts or log records.
            entries = self.entries.setdefault(key, deque())
            # - Process each item or condition.
            while entries and entries[0] <= now - self.window:
                # - Remove oldest expired attempt.
                entries.popleft()
            # - Check count, size, or uniqueness.
            # - len(): Count text characters or items.
            if len(entries) >= self.limit:
                # - Reject excessive login attempts.
                raise HTTPException(
                    429,
                    "Příliš mnoho pokusů. Zkus to za minutu.",
                    # - headers: Request or response metadata.
                    # - str(): Convert value to text.
                    headers={"Retry-After": str(self.window)},
                )
            # - Add item to this list.
            entries.append(now)
            # - Mark this client most recent.
            self.entries.move_to_end(key)
            # - Process each item or condition.
            # - len(): Count text characters or items.
            while len(self.entries) > 1024:
                # - Remove oldest stored client entry.
                self.entries.popitem(last=False)

    # === Method: reset ===
    # Clears the login-attempt history for one client and email.
    # Input self: Current instance created by Python.
    # Input key: Client and email from caller.
    # Returns: None.
    def reset(self, key: tuple[str, str]) -> None:
        # - Protect shared state across threads.
        with self.lock:
            self.entries.pop(key, None)
