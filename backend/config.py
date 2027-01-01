"""HTTP/session configuration. HTTP cookies are allowed only on loopback origins."""
# - CSRF: Prevent unwanted authenticated changes.
# - CORS: Browser cross-origin access rules.
# - Origin: Scheme, hostname, optional port.
# - Environment: Variables passed by Compose/terminal.
# - tuple[str, ...]: Any-length tuple of strings.

# - Operating system and environment helpers.
import os
# - Automatic configuration class initialization helpers.
from dataclasses import dataclass
# - URL parsing helpers.
from urllib.parse import urlsplit


# === Class: ApiConfig ===
# Stores API settings and checks their values after creation.
@dataclass(frozen=True)
class ApiConfig:
    # - Require HTTPS for cookies.
    cookie_secure: bool = True
    # - Enable optional test account picker.
    dev_account_picker: bool = False
    # - Access token lifetime in seconds.
    access_ttl_seconds: int = 300
    # - Login lifetime in seconds.
    refresh_ttl_seconds: int = 604800
    # - Trusted request page origins.
    allowed_origins: tuple[str, ...] = (
        # - Frontend: Localhost on port 5173.
        "http://localhost:5173",
        # - Frontend: IPv4 loopback, port 5173.
        "http://127.0.0.1:5173",
        # - Backend: Localhost on port 8000.
        "http://localhost:8000",
        # - Backend: IPv4 loopback, port 8000.
        "http://127.0.0.1:8000",
    )

    # === Method: __post_init__ ===
    # Checks the settings after Python creates this configuration object.
    # Input self: Current instance created by Python.
    # Returns: None.
    def __post_init__(self) -> None:
        # - Require 60..3600 seconds access lifetime.
        if not 60 <= self.access_ttl_seconds <= 3600:
            # - Reject values breaking this rule.
            raise ValueError("ACCESS_TOKEN_TTL_SECONDS must be between 60 and 3600.")
        # - Require longer, bounded refresh lifetime.
        if not self.access_ttl_seconds < self.refresh_ttl_seconds <= 2592000:
            # - Reject values breaking this rule.
            raise ValueError(
                "Refresh lifetime must exceed access lifetime and be at most 30 days."
            )
        # - Require one configured trusted origin.
        if not self.allowed_origins:
            # - Reject values breaking this rule.
            raise ValueError("At least one APP_ALLOWED_ORIGINS entry is required.")
        # - Process each item or condition.
        for origin in self.allowed_origins:
            # - Validated input or parsed URL.
            parsed = urlsplit(origin)
            # - Reject origin credentials and paths.
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                # - Reject values breaking this rule.
                raise ValueError(
                    "Allowed origins must be HTTP(S) origins without paths."
                )
            # - Apply configured HTTPS-only cookie policy.
            if not self.cookie_secure and parsed.hostname not in {
                "localhost",
                "127.0.0.1",
                "::1",
            }:
                # - Reject values breaking this rule.
                raise ValueError(
                    "Cookies without Secure are allowed only on loopback origins."
                )

    # === Method: session_cookie ===
    # Returns the access cookie name used by older calling code.
    # Input self: Current instance created by Python.
    # Returns: str.
    # - Read method like an attribute.
    @property
    def session_cookie(self) -> str:
        # - Return the computed result.
        return self.access_cookie

    # === Method: access_cookie ===
    # Returns the access cookie name for HTTP or HTTPS.
    # Input self: Current instance created by Python.
    # Returns: str.
    # - Read method like an attribute.
    @property
    def access_cookie(self) -> str:
        # - Return the computed result.
        return "__Host-shift_access" if self.cookie_secure else "shift_access"

    # === Method: refresh_cookie ===
    # Returns the refresh cookie name for HTTP or HTTPS.
    # Input self: Current instance created by Python.
    # Returns: str.
    # - Read method like an attribute.
    @property
    def refresh_cookie(self) -> str:
        # A refresh cookie is sent only to authentication endpoints.
        # - Return the computed result.
        return "__Secure-shift_refresh" if self.cookie_secure else "shift_refresh"

    # === Method: csrf_cookie ===
    # Returns the CSRF cookie name for HTTP or HTTPS.
    # Input self: Current instance created by Python.
    # Returns: str.
    # - Read method like an attribute.
    @property
    def csrf_cookie(self) -> str:
        # - Return the computed result.
        return "__Host-shift_csrf" if self.cookie_secure else "shift_csrf"


# === Method: load_config ===
# Reads environment variables and builds the API settings.
# Inputs: No arguments from caller.
# Returns: ApiConfig.
def load_config() -> ApiConfig:
    # - Send cookie over HTTPS only.
    secure = os.getenv("SESSION_COOKIE_SECURE", "true").lower()
    # - Require true or false text.
    if secure not in {"true", "false"}:
        # - Reject values breaking this rule.
        raise ValueError("SESSION_COOKIE_SECURE must be true or false.")
    picker = os.getenv("DEV_ACCOUNT_PICKER", "false").lower()
    # - Require true or false text.
    if picker not in {"true", "false"}:
        # - Reject values breaking this rule.
        raise ValueError("DEV_ACCOUNT_PICKER must be true or false.")
    raw = os.getenv("APP_ALLOWED_ORIGINS")
    origins = (
        tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())
        if raw is not None
        else ApiConfig.allowed_origins
    )
    # - Return the computed result.
    return ApiConfig(
        # - cookie_secure: Require HTTPS for cookies.
        cookie_secure=secure == "true",
        # - dev_account_picker: Enable optional test account picker.
        dev_account_picker=picker == "true",
        # - access_ttl_seconds: Access token lifetime in seconds.
        # - int(): Convert to whole number.
        access_ttl_seconds=int(
            os.getenv(
                "ACCESS_TOKEN_TTL_SECONDS", os.getenv("SESSION_TTL_SECONDS", "300")
            )
        ),
        # - refresh_ttl_seconds: Login lifetime in seconds.
        # - int(): Convert to whole number.
        refresh_ttl_seconds=int(os.getenv("REFRESH_TOKEN_TTL_SECONDS", "604800")),
        # - allowed_origins: Trusted request page origins.
        allowed_origins=origins,
    )
