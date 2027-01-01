# - Inputs: FastAPI reads HTTP request data.
# - Dependencies: FastAPI supplies sessions and users.
# - URL parsing helpers.
from urllib.parse import urlsplit

# - HTTP framework and dependency helpers.
from fastapi import APIRouter, HTTPException, Request, Response
# - Injected database and permission dependencies.
from dependencies import Config, CsrfHeader, CurrentUser, DbSession
# - Optional isolated test-password storage.
from dev_login import account_rows, remember_password
# - Project input and response schemas.
from schemas import LoginAccountsResponse, LoginRequest, UserResponse
# - Project authentication and session helpers.
from security import (
    authenticate_user,
    end_session,
    refresh_session,
    start_session,
    user_response,
)

# - HTTP route group.
# - prefix='/auth': Shared route URL prefix.
# - tags: API documentation group labels.
router = APIRouter(prefix="/auth", tags=["Authentication"])


# === Method: login_accounts ===
# Returns test accounts only when the picker and request origin allow it.
# Input request: HTTP request supplied by FastAPI.
# Input db: Session from FastAPI get_db.
# Input config: Settings from dependency or caller.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.get("/accounts", response_model=LoginAccountsResponse)
def login_accounts(request: Request, db: DbSession, config: Config):
    # - Check optional test picker flag.
    if not config.dev_account_picker:
        # - Return named response data.
        return {"enabled": False, "accounts": []}
    # - Page origin from request headers.
    origin = request.headers.get("origin")
    # - Check whether value is missing.
    if origin is None:
        # - Handle expected operation failures.
        try:
            # - Parsed fallback Referer header.
            referrer = urlsplit(request.headers.get("referer", ""))
            # - Page origin from request headers.
            origin = f"{referrer.scheme}://{referrer.netloc}"
        # - Handle invalid value or format.
        except ValueError:
            # - Page origin from request headers.
            origin = None
    # - Reject untrusted request page origin.
    if origin not in config.allowed_origins:
        # - Reject forbidden user action.
        raise HTTPException(403, "Požadavek nemá důvěryhodný původ.")
    # - Return named response data.
    return {
        # - enabled: Rule activation or suspension.
        "enabled": True,
        # - Comprehension: Build collection using loop.
        "accounts": [
            {
                # - id: Record identifier.
                # - str(): Convert value to text.
                "id": str(row.id),
                # - name: Display name.
                "name": row.full_name,
                # - email: Account email address.
                "email": row.email,
                # - role: Account permission role.
                "role": "admin" if row.role == "manager" else "staff",
                # - active: Account activation flag.
                "active": row.is_active,
                # - password: Submitted account password.
                "password": row.password,
            }
            for row in account_rows(db)
        ],
    }


# === Method: save_test_password ===
# Verifies credentials before saving an optional readable test copy.
# Input data: Validated input from caller or FastAPI.
# Input request: HTTP request supplied by FastAPI.
# Input db: Session from FastAPI get_db.
# Input config: Settings from dependency or caller.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/accounts/password", status_code=204)
def save_test_password(
    data: LoginRequest, request: Request, db: DbSession, config: Config
):
    # - Check optional test picker flag.
    if not config.dev_account_picker:
        # - Report missing requested record.
        raise HTTPException(404, "Testovací panel je vypnutý.")
    # - Lookup key for current operation.
    key = (
        request.client.host if request.client else "unknown",
        # - str(): Convert value to text.
        str(data.email).lower(),
    )
    request.app.state.login_throttle.check(key)
    # - Account loaded or being created.
    # - str(): Convert value to text.
    # - get_secret_value(): Read protected password field text.
    user = authenticate_user(db, str(data.email), data.password.get_secret_value())
    # - Save verified test password copy.
    # - get_secret_value(): Read protected password field text.
    remember_password(db, user, data.password.get_secret_value())
    # - Save the whole database transaction.
    db.commit()
    request.app.state.login_throttle.reset(key)
    # - Return the computed result.
    # - status_code=204: HTTP response status code.
    return Response(status_code=204)


# === Method: login ===
# Checks credentials, starts a session, and returns the signed-in account.
# Input data: Validated input from caller or FastAPI.
# Input request: HTTP request supplied by FastAPI.
# Input response: Response from caller or FastAPI.
# Input db: Session from FastAPI get_db.
# Input config: Settings from dependency or caller.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.post("/login", response_model=UserResponse)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    config: Config,
):
    # - Lookup key for current operation.
    key = (
        request.client.host if request.client else "unknown",
        # - str(): Convert value to text.
        str(data.email).lower(),
    )
    request.app.state.login_throttle.check(key)
    # - Account loaded or being created.
    # - str(): Convert value to text.
    # - get_secret_value(): Read protected password field text.
    user = authenticate_user(db, str(data.email), data.password.get_secret_value())
    # - Operation output for further checks.
    result = user_response(db, user)
    # - Check optional test picker flag.
    if config.dev_account_picker:
        # - Save verified test password copy.
        # - get_secret_value(): Read protected password field text.
        remember_password(db, user, data.password.get_secret_value())
    # - Create and save authenticated session.
    start_session(db, request, response, user, config)
    request.app.state.login_throttle.reset(key)
    # - Return the prepared result.
    return result


# === Method: current_account ===
# Returns the account represented by the checked authentication session.
# Input user: User from authenticated FastAPI dependency.
# Input db: Session from FastAPI get_db.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.get("/me", response_model=UserResponse)
def current_account(user: CurrentUser, db: DbSession):
    # - Return the computed result.
    return user_response(db, user)


# === Method: refresh ===
# Passes the refresh request to the session security method.
# Input request: HTTP request supplied by FastAPI.
# Input response: Response from caller or FastAPI.
# Input db: Session from FastAPI get_db.
# Input config: Settings from dependency or caller.
# Input csrf_token: Token from X-CSRF-Token request header.
# - Register this HTTP route handler.
# - response_model: Schema checking returned JSON.
@router.post("/refresh", response_model=UserResponse)
def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    config: Config,
    csrf_token: CsrfHeader = None,
):
    # - Return the computed result.
    return refresh_session(db, request, response, config, csrf_token)


# === Method: logout ===
# Ends the login session and returns an empty success response.
# Input request: HTTP request supplied by FastAPI.
# Input db: Session from FastAPI get_db.
# Input config: Settings from dependency or caller.
# Input csrf_token: Token from X-CSRF-Token request header.
# - Register this HTTP route handler.
# - status_code=204: HTTP response status code.
@router.post("/logout", status_code=204)
def logout(
    request: Request, db: DbSession, config: Config, csrf_token: CsrfHeader = None
):
    # - HTTP response from request.
    # - status_code=204: HTTP response status code.
    response = Response(status_code=204)
    # - End the current login session.
    end_session(db, request, response, config, csrf_token)
    # - Return the prepared result.
    return response
