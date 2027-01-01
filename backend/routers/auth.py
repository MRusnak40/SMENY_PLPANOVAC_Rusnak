from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from dependencies import Config, CsrfHeader, CurrentUser, DbSession
from dev_login import account_rows, remember_password
from schemas import LoginAccountsResponse, LoginRequest, UserResponse
from security import (
    authenticate_user,
    end_session,
    refresh_session,
    start_session,
    user_response,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/accounts", response_model=LoginAccountsResponse)
def login_accounts(request: Request, db: DbSession, config: Config):
    if not config.dev_account_picker:
        return {"enabled": False, "accounts": []}
    origin = request.headers.get("origin")
    if origin is None:
        try:
            referrer = urlsplit(request.headers.get("referer", ""))
            origin = f"{referrer.scheme}://{referrer.netloc}"
        except ValueError:
            origin = None
    if origin not in config.allowed_origins:
        raise HTTPException(403, "Požadavek nemá důvěryhodný původ.")
    return {
        "enabled": True,
        "accounts": [
            {
                "id": str(row.id),
                "name": row.full_name,
                "email": row.email,
                "role": "admin" if row.role == "manager" else "staff",
                "active": row.is_active,
                "password": row.password,
            }
            for row in account_rows(db)
        ],
    }


@router.post("/accounts/password", status_code=204)
def save_test_password(
    data: LoginRequest, request: Request, db: DbSession, config: Config
):
    if not config.dev_account_picker:
        raise HTTPException(404, "Testovací panel je vypnutý.")
    key = (
        request.client.host if request.client else "unknown",
        str(data.email).lower(),
    )
    request.app.state.login_throttle.check(key)
    user = authenticate_user(db, str(data.email), data.password.get_secret_value())
    remember_password(db, user, data.password.get_secret_value())
    db.commit()
    request.app.state.login_throttle.reset(key)
    return Response(status_code=204)


@router.post("/login", response_model=UserResponse)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    config: Config,
):
    key = (
        request.client.host if request.client else "unknown",
        str(data.email).lower(),
    )
    request.app.state.login_throttle.check(key)
    user = authenticate_user(db, str(data.email), data.password.get_secret_value())
    result = user_response(db, user)
    if config.dev_account_picker:
        remember_password(db, user, data.password.get_secret_value())
    start_session(db, request, response, user, config)
    request.app.state.login_throttle.reset(key)
    return result


@router.get("/me", response_model=UserResponse)
def current_account(user: CurrentUser, db: DbSession):
    return user_response(db, user)


@router.post("/refresh", response_model=UserResponse)
def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    config: Config,
    csrf_token: CsrfHeader = None,
):
    return refresh_session(db, request, response, config, csrf_token)


@router.post("/logout", status_code=204)
def logout(
    request: Request, db: DbSession, config: Config, csrf_token: CsrfHeader = None
):
    response = Response(status_code=204)
    end_session(db, request, response, config, csrf_token)
    return response
