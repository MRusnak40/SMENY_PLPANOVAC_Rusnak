"""HTTP application; planning/business operations are delegated to services/."""

from urllib.parse import urlsplit
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException

from config import ApiConfig, load_config
from routers import (
    auth,
    employees,
    generation,
    logs,
    planning,
    requests,
    schedules,
    settings,
    shifts,
    swaps,
    workspace,
)
from security import LoginThrottle
from logging_config import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logging.getLogger(__name__).info("Application started")
    try:
        yield
    finally:
        logging.getLogger(__name__).info("Application stopped")


def create_app(config: ApiConfig | None = None) -> FastAPI:
    app = FastAPI(title="Hospital shift planning API", lifespan=lifespan)
    config = config or load_config()
    app.state.config = config
    app.state.login_throttle = LoginThrottle()

    @app.middleware("http")
    async def protect_api(request: Request, call_next):
        logs_path = request.url.path == "/logs" or request.url.path.startswith("/logs/")
        protected_path = request.url.path.startswith("/api/") or logs_path
        if protected_path:
            if config.cookie_secure and request.url.scheme != "https":
                return JSONResponse({"detail": "API vyžaduje HTTPS."}, status_code=400)
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
                origin = request.headers.get("origin")
                if origin is None:
                    try:
                        referrer = urlsplit(request.headers.get("referer", ""))
                        origin = f"{referrer.scheme}://{referrer.netloc}"
                    except ValueError:
                        origin = None
                if origin not in config.allowed_origins:
                    return JSONResponse(
                        {"detail": "Požadavek nemá důvěryhodný původ."}, status_code=403
                    )
        response = await call_next(request)
        if protected_path:
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        if logs_path:
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
            )
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        response = JSONResponse(
            {"detail": error.detail},
            status_code=error.status_code,
            headers=error.headers,
        )
        # A delayed rejection of an old cookie must not delete a newer login.
        # Only successful login/refresh/logout responses modify authentication cookies.
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError):
        # Never echo passwords or the raw submitted body in validation errors.
        errors = [
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            for item in error.errors()
        ]
        return JSONResponse(
            {"detail": "Neplatná vstupní data.", "errors": errors}, status_code=422
        )

    @app.exception_handler(NotImplementedError)
    async def service_pending(request: Request, error: NotImplementedError):
        return JSONResponse(
            {"detail": f"Chybí implementace služby: {error}"}, status_code=501
        )

    @app.exception_handler(IntegrityError)
    async def conflicting_data(request: Request, error: IntegrityError):
        return JSONResponse(
            {"detail": "Data jsou v konfliktu s existujícím záznamem."}, status_code=409
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_unavailable(request: Request, error: SQLAlchemyError):
        return JSONResponse(
            {"detail": "Databáze není dostupná nebo není inicializovaná."},
            status_code=503,
        )

    @app.get("/")
    def root():
        return {"message": "Backend funguje"}

    app.include_router(logs.router)
    for module in (
        auth,
        workspace,
        employees,
        requests,
        settings,
        generation,
        planning,
        schedules,
        shifts,
        swaps,
    ):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
