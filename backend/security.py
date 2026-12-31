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
from sqlalchemy import delete, event, func, inspect, select
from sqlalchemy.orm import Session

from config import ApiConfig
from models import AuthSession, Employee, EmployeeQualification, Qualification, User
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


def credential_digest(user: User) -> str:
    # Password, email or privilege changes invalidate old sessions automatically.
    values = [user.password_hash, user.email, user.role, user.is_active]
    return hashlib.sha256(
        json.dumps(values, separators=(",", ":")).encode()
    ).hexdigest()


def revoke_user_sessions(db: Session, user_id: int) -> None:
    """Use in the same transaction when changing credentials with bulk/raw SQL."""
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))


@event.listens_for(User, "before_update")
def revoke_changed_credentials(mapper, connection, user: User) -> None:
    # Revocation must survive a later change back to the original role/email.
    state = inspect(user)
    if any(
        state.attrs[name].history.has_changes()
        for name in ("password_hash", "email", "role", "is_active")
    ):
        connection.execute(delete(AuthSession).where(AuthSession.user_id == user.id))


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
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
    response: Response, config: ApiConfig, token: str, csrf: str
) -> None:
    for name, value, http_only in (
        (config.session_cookie, token, True),
        (config.csrf_cookie, csrf, False),
    ):
        response.set_cookie(
            name,
            value,
            max_age=config.session_ttl_seconds,
            secure=config.cookie_secure,
            httponly=http_only,
            samesite="strict",
            path="/",
        )


def clear_session_cookies(response: Response, config: ApiConfig) -> None:
    for name, http_only in ((config.session_cookie, True), (config.csrf_cookie, False)):
        response.delete_cookie(
            name,
            path="/",
            secure=config.cookie_secure,
            httponly=http_only,
            samesite="strict",
        )


def start_session(
    db: Session, request: Request, response: Response, user: User, config: ApiConfig
) -> None:
    now = datetime.now(UTC)
    old_token = read_session_token(request, config)
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    if old_token:
        db.execute(
            delete(AuthSession).where(AuthSession.token_hash == token_digest(old_token))
        )
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=token_digest(token),
            user_id=user.id,
            csrf_hash=token_digest(csrf),
            credential_hash=credential_digest(user),
            created_at=now,
            expires_at=now + timedelta(seconds=config.session_ttl_seconds),
        )
    )
    db.commit()
    set_session_cookies(response, config, token, csrf)


def authenticated_user(
    db: Session, request: Request, config: ApiConfig, csrf_token: str | None = None
) -> User:
    token = read_session_token(request, config)
    if token is None:
        raise HTTPException(401, "Přihlášení je vyžadováno.")
    row = db.execute(
        select(User, AuthSession)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            AuthSession.token_hash == token_digest(token),
            AuthSession.expires_at > datetime.now(UTC),
            User.is_active.is_(True),
        )
    ).first()
    if row is None:
        raise HTTPException(401, "Přihlášení vypršelo nebo bylo zrušeno.")
    user, session = row
    if not secrets.compare_digest(session.credential_hash, credential_digest(user)):
        raise HTTPException(401, "Údaje účtu se změnily. Přihlas se znovu.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf = csrf_token or ""
        if not _TOKEN.fullmatch(csrf) or not secrets.compare_digest(
            token_digest(csrf), session.csrf_hash
        ):
            raise HTTPException(403, "Chybí platný CSRF token. Přihlas se znovu.")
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
