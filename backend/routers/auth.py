from fastapi import APIRouter, Request, Response
from dependencies import Config, CsrfHeader, CurrentUser, DbSession
from schemas import LoginRequest, UserResponse
from security import (
    authenticate_user,
    end_session,
    refresh_session,
    start_session,
    user_response,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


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
