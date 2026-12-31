"""Password helpers and server-side session infrastructure, separate from planning logic."""

import hashlib
import json
import re
import secrets
from collections import OrderedDict, deque
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, Response
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError
from sqlalchemy import delete, event, func, inspect, select, update
from sqlalchemy.orm import Session

from config import ApiConfig
from models import (
    AuthSession,
    Employee,
    EmployeeQualification,
    Qualification,
    RefreshToken,
    User,
)
from schemas import UserResponse

password_hasher = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    return password_hasher.hash(plain_password)


def verify_password(
    plain_password: str,
    stored_hash: str,
) -> bool:
    return password_hasher.verify(plain_password, stored_hash)


_DUMMY_HASH = hash_password("unused-authentication-timing-password")
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def read_session_token(request: Request, config: ApiConfig) -> str | None:
    value = request.cookies.get(config.session_cookie, "")
    return value if _TOKEN.fullmatch(value) else None


def read_refresh_token(request: Request, config: ApiConfig) -> str | None:
    value = request.cookies.get(config.refresh_cookie, "")
    return value if _TOKEN.fullmatch(value) else None


def _utc(value: datetime) -> datetime:
    # PostgreSQL returns aware timestamps; SQLite test fixtures omit the offset.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def credential_digest(user: User) -> str:
    # Password, email or privilege changes invalidate old sessions automatically.
    values = [user.password_hash, user.email, user.role, user.is_active]
    return hashlib.sha256(
        json.dumps(values, separators=(",", ":")).encode()
    ).hexdigest()


def revoke_user_sessions(db: Session, user_id: int) -> None:
    """Use in the same transaction when changing credentials with bulk/raw SQL."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))


@event.listens_for(User, "before_update")
def revoke_changed_credentials(mapper, connection, user: User) -> None:
    # Revocation must survive a later change back to the original role/email.
    state = inspect(user)
    if any(
        state.attrs[name].history.has_changes()
        for name in ("password_hash", "email", "role", "is_active")
    ):
        # All token operations lock the user first, avoiding reversed row-lock order.
        connection.execute(select(User.id).where(User.id == user.id).with_for_update())
        connection.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        connection.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.scalar(
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    )
    try:
        valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    except (HashVerificationError, UnknownHashError):
        verify_password(password, _DUMMY_HASH)
        valid = False
    if not valid or user is None or not user.is_active:
        raise HTTPException(401, "Neplatný e-mail nebo heslo.")
    return user


def user_response(db: Session, user: User) -> UserResponse:
    employee = db.get(Employee, user.id)
    if employee is None and user.role == "staff":
        raise HTTPException(403, "Účet zaměstnance není dokončený.")
    qualifications = (
        list(
            db.scalars(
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
    return UserResponse(
        id=str(user.id),
        name=user.full_name,
        email=user.email,
        role="admin" if user.role == "manager" else "staff",
        profession=employee.profession if employee else "Vedení",
        profession_type=employee.profession_type if employee else None,
        qualifications=qualifications,
    )


def set_session_cookies(
    response: Response,
    config: ApiConfig,
    token: str,
    refresh: str,
    csrf: str,
    refresh_expires_at: datetime,
) -> None:
    remaining = max(
        1, int((_utc(refresh_expires_at) - datetime.now(UTC)).total_seconds())
    )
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
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            secure=config.cookie_secure,
            httponly=http_only,
            samesite="strict",
            path=path,
        )
    response.delete_cookie(
        "__Host-shift_session" if config.cookie_secure else "shift_session",
        path="/",
        secure=config.cookie_secure,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookies(response: Response, config: ApiConfig) -> None:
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
        response.delete_cookie(
            name,
            path=path,
            secure=config.cookie_secure,
            httponly=http_only,
            samesite="strict",
        )


def _revoke_family(db: Session, family_id: str) -> None:
    access_hashes = select(RefreshToken.access_token_hash).where(
        RefreshToken.family_id == family_id
    )
    db.execute(
        delete(AuthSession).where(AuthSession.token_hash.in_(access_hashes)),
        execution_options={"synchronize_session": False},
    )
    db.execute(
        delete(RefreshToken).where(RefreshToken.family_id == family_id),
        execution_options={"synchronize_session": False},
    )


def _mint_pair(
    db: Session, user: User, config: ApiConfig, family_id: str, expires_at: datetime
) -> tuple[str, str, str]:
    now = datetime.now(UTC)
    if expires_at <= now:
        raise HTTPException(401, "Přihlášení vypršelo. Přihlas se znovu.")
    access, refresh, csrf = (secrets.token_urlsafe(32) for _ in range(3))
    fingerprint, csrf_hash = credential_digest(user), token_digest(csrf)
    db.add(
        AuthSession(
            token_hash=token_digest(access),
            user_id=user.id,
            csrf_hash=csrf_hash,
            credential_hash=fingerprint,
            created_at=now,
            expires_at=min(
                now + timedelta(seconds=config.access_ttl_seconds), expires_at
            ),
        )
    )
    db.add(
        RefreshToken(
            token_hash=token_digest(refresh),
            family_id=family_id,
            user_id=user.id,
            access_token_hash=token_digest(access),
            csrf_hash=csrf_hash,
            credential_hash=fingerprint,
            created_at=now,
            expires_at=expires_at,
        )
    )
    return access, refresh, csrf


def _check_csrf(value: str | None, expected: str) -> None:
    if (
        not value
        or not _TOKEN.fullmatch(value)
        or not secrets.compare_digest(token_digest(value), expected)
    ):
        raise HTTPException(403, "Chybí platný CSRF token. Přihlas se znovu.")


def start_session(
    db: Session, request: Request, response: Response, user: User, config: ApiConfig
) -> None:
    now = datetime.now(UTC)
    # Successful password authentication holds the user lock until this commit.
    old_refresh = read_refresh_token(request, config)
    if old_refresh:
        previous = db.get(RefreshToken, token_digest(old_refresh))
        if previous is not None and previous.user_id == user.id:
            _revoke_family(db, previous.family_id)
    else:
        old_access = read_session_token(request, config)
        if old_access:
            previous = db.scalar(
                select(RefreshToken).where(
                    RefreshToken.access_token_hash == token_digest(old_access),
                    RefreshToken.user_id == user.id,
                )
            )
            if previous is not None:
                _revoke_family(db, previous.family_id)
    db.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user.id, AuthSession.expires_at <= now
        ),
        execution_options={"synchronize_session": False},
    )
    db.execute(
        delete(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.expires_at <= now
        ),
        execution_options={"synchronize_session": False},
    )
    expires_at = now + timedelta(seconds=config.refresh_ttl_seconds)
    access, refresh, csrf = _mint_pair(
        db, user, config, secrets.token_hex(16), expires_at
    )
    db.commit()
    set_session_cookies(response, config, access, refresh, csrf, expires_at)


def _locked_refresh(db: Session, token_hash: str) -> tuple[RefreshToken, User] | None:
    candidate = db.get(RefreshToken, token_hash)
    if candidate is None:
        return None
    user = db.scalar(select(User).where(User.id == candidate.user_id).with_for_update())
    record = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (record, user) if record is not None and user is not None else None


def refresh_session(
    db: Session,
    request: Request,
    response: Response,
    config: ApiConfig,
    csrf_token: str | None,
) -> UserResponse:
    token = read_refresh_token(request, config)
    locked = _locked_refresh(db, token_digest(token)) if token else None
    if locked is None:
        raise HTTPException(401, "Obnovení přihlášení není platné.")
    record, user = locked
    now, expires_at = datetime.now(UTC), _utc(record.expires_at)
    if (
        expires_at <= now
        or not user.is_active
        or not secrets.compare_digest(record.credential_hash, credential_digest(user))
    ):
        _revoke_family(db, record.family_id)
        db.commit()
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    _check_csrf(csrf_token, record.csrf_hash)
    if record.used_at is not None:
        # Keep spent tokens until absolute expiry so replay revokes their family.
        _revoke_family(db, record.family_id)
        db.commit()
        raise HTTPException(401, "Opakované použití refresh tokenu. Přihlas se znovu.")
    result = user_response(db, user)
    claimed = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == record.token_hash, RefreshToken.used_at.is_(None)
        )
        .values(used_at=now),
        execution_options={"synchronize_session": False},
    )
    if claimed.rowcount != 1:
        _revoke_family(db, record.family_id)
        db.commit()
        raise HTTPException(401, "Obnovení přihlášení již bylo použito.")
    db.execute(
        delete(AuthSession).where(AuthSession.token_hash == record.access_token_hash)
    )
    access, refresh, csrf = _mint_pair(db, user, config, record.family_id, expires_at)
    db.commit()
    set_session_cookies(response, config, access, refresh, csrf, expires_at)
    return result


def end_session(
    db: Session,
    request: Request,
    response: Response,
    config: ApiConfig,
    csrf_token: str | None,
) -> None:
    token = read_refresh_token(request, config)
    if token:
        locked = _locked_refresh(db, token_digest(token))
    else:
        locked = None
    if locked is None:
        access = read_session_token(request, config)
        candidate = (
            db.scalar(
                select(RefreshToken).where(
                    RefreshToken.access_token_hash == token_digest(access),
                    RefreshToken.used_at.is_(None),
                )
            )
            if access
            else None
        )
        locked = (
            _locked_refresh(db, candidate.token_hash) if candidate is not None else None
        )
    if locked is not None:
        record, _ = locked
        _check_csrf(csrf_token, record.csrf_hash)
        _revoke_family(db, record.family_id)
        db.commit()
    clear_session_cookies(response, config)


def authenticated_user(
    db: Session, request: Request, config: ApiConfig, csrf_token: str | None = None
) -> User:
    token = read_session_token(request, config)
    if token is None:
        raise HTTPException(401, "Přihlášení je vyžadováno.")
    row = db.execute(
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
    if row is None:
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    user, session = row
    if not secrets.compare_digest(session.credential_hash, credential_digest(user)):
        raise HTTPException(401, "Údaje účtu se změnily. Přihlas se znovu.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        _check_csrf(csrf_token, session.csrf_hash)
    request.state.session_hash = session.token_hash
    return user


class LoginThrottle:
    """Bounded per-process throttling for the current single-worker deployment."""

    def __init__(self, limit: int = 5, window: int = 60) -> None:
        self.limit, self.window = limit, window
        self.entries: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()
        self.lock = Lock()

    def check(self, key: tuple[str, str]) -> None:
        now = monotonic()
        with self.lock:
            entries = self.entries.setdefault(key, deque())
            while entries and entries[0] <= now - self.window:
                entries.popleft()
            if len(entries) >= self.limit:
                raise HTTPException(
                    429,
                    "Příliš mnoho pokusů. Zkus to za minutu.",
                    headers={"Retry-After": str(self.window)},
                )
            entries.append(now)
            self.entries.move_to_end(key)
            while len(self.entries) > 1024:
                self.entries.popitem(last=False)

    def reset(self, key: tuple[str, str]) -> None:
        with self.lock:
            self.entries.pop(key, None)
