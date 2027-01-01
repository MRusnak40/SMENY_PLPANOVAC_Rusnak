"""HTTP/session configuration. HTTP cookies are allowed only on loopback origins."""

import os
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ApiConfig:
    cookie_secure: bool = True
    dev_account_picker: bool = False
    access_ttl_seconds: int = 300
    refresh_ttl_seconds: int = 604800
    allowed_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    )

    def __post_init__(self) -> None:
        if not 60 <= self.access_ttl_seconds <= 3600:
            raise ValueError("ACCESS_TOKEN_TTL_SECONDS must be between 60 and 3600.")
        if not self.access_ttl_seconds < self.refresh_ttl_seconds <= 2592000:
            raise ValueError(
                "Refresh lifetime must exceed access lifetime and be at most 30 days."
            )
        if not self.allowed_origins:
            raise ValueError("At least one APP_ALLOWED_ORIGINS entry is required.")
        for origin in self.allowed_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "Allowed origins must be HTTP(S) origins without paths."
                )
            if not self.cookie_secure and parsed.hostname not in {
                "localhost",
                "127.0.0.1",
                "::1",
            }:
                raise ValueError(
                    "Cookies without Secure are allowed only on loopback origins."
                )

    @property
    def session_cookie(self) -> str:
        return self.access_cookie

    @property
    def access_cookie(self) -> str:
        return "__Host-shift_access" if self.cookie_secure else "shift_access"

    @property
    def refresh_cookie(self) -> str:
        # A refresh cookie is sent only to authentication endpoints.
        return "__Secure-shift_refresh" if self.cookie_secure else "shift_refresh"

    @property
    def csrf_cookie(self) -> str:
        return "__Host-shift_csrf" if self.cookie_secure else "shift_csrf"


def load_config() -> ApiConfig:
    secure = os.getenv("SESSION_COOKIE_SECURE", "true").lower()
    if secure not in {"true", "false"}:
        raise ValueError("SESSION_COOKIE_SECURE must be true or false.")
    picker = os.getenv("DEV_ACCOUNT_PICKER", "false").lower()
    if picker not in {"true", "false"}:
        raise ValueError("DEV_ACCOUNT_PICKER must be true or false.")
    raw = os.getenv("APP_ALLOWED_ORIGINS")
    origins = (
        tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())
        if raw is not None
        else ApiConfig.allowed_origins
    )
    return ApiConfig(
        cookie_secure=secure == "true",
        dev_account_picker=picker == "true",
        access_ttl_seconds=int(
            os.getenv(
                "ACCESS_TOKEN_TTL_SECONDS", os.getenv("SESSION_TTL_SECONDS", "300")
            )
        ),
        refresh_ttl_seconds=int(os.getenv("REFRESH_TOKEN_TTL_SECONDS", "604800")),
        allowed_origins=origins,
    )
