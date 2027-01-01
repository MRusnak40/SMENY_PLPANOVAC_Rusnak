"""HTTP application; planning/business operations are delegated to services/."""
# - CSRF: Prevent unwanted authenticated changes.
# - CORS: Browser cross-origin access rules.

# - URL parsing helpers.
from urllib.parse import urlsplit
# - Managed startup and cleanup helpers.
from contextlib import asynccontextmanager
# - Python log messages and writers.
import logging

# - HTTP framework and dependency helpers.
from fastapi import FastAPI, Request
# - HTTP framework and dependency helpers.
from fastapi.exceptions import RequestValidationError
# - HTTP framework and dependency helpers.
from fastapi.middleware.cors import CORSMiddleware
# - HTTP framework and dependency helpers.
from fastapi.responses import JSONResponse
# - Database models, sessions, and queries.
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
# - Underlying HTTP framework exceptions.
from starlette.exceptions import HTTPException

# - Project API configuration helpers.
from config import ApiConfig, load_config
# - Project HTTP route groups.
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
# - Project authentication and session helpers.
from security import LoginThrottle
# - Shared persistent logging setup.
from logging_config import configure_logging


# === Method: lifespan ===
# Sets up logging and records when the application starts and stops.
# Input app: Application supplied by FastAPI lifecycle.
# - Manage asynchronous startup and cleanup.
@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    # - Recover interrupted jobs before serving requests.
    from database import get_db
    from sqlalchemy import inspect
    from services import generation, data as business_data
    provider = app.dependency_overrides.get(get_db, get_db)
    resource = provider()
    try:
        db = next(resource)
        if inspect(db.get_bind()).has_table("generation_jobs"):
            business_data.lock_inputs(db)
            generation.recover_jobs(db)
            db.commit()
    except SQLAlchemyError:
        logging.getLogger(__name__).warning("Generation recovery unavailable; database is not ready")
    finally:
        resource.close()
    # - Write an informational log message.
    logging.getLogger(__name__).info("Application started")
    # - Handle expected operation failures.
    try:
        # - Provide resource until caller finishes.
        yield
    finally:
        # - Join all calculation child processes.
        from services.processes import shutdown
        shutdown()
        # - Write an informational log message.
        logging.getLogger(__name__).info("Application stopped")


# === Method: create_app ===
# Builds the FastAPI application with routes, settings, and security checks.
# Input config: Settings from dependency or caller.
# Returns: FastAPI.
def create_app(config: ApiConfig | None = None) -> FastAPI:
    # - Configured FastAPI application.
    # - title='Hospital shift planning API': API documentation title.
    # - lifespan: Application startup and shutdown handler.
    app = FastAPI(title="Hospital shift planning API", lifespan=lifespan)
    # - Application or test configuration.
    config = config or load_config()
    # - Application or test configuration.
    app.state.config = config
    app.state.login_throttle = LoginThrottle()

    # === Method: protect_api ===
    # Checks HTTPS and request origins, then adds response security headers.
    # Input request: HTTP request supplied by FastAPI.
    # Input call_next: Next handler supplied by Starlette.
    # - Run around each HTTP request.
    @app.middleware("http")
    async def protect_api(request: Request, call_next):
        # - Request targets log viewer.
        logs_path = request.url.path == "/logs" or request.url.path.startswith("/logs/")
        # - Request needs HTTP security guards.
        protected_path = request.url.path.startswith("/api/") or logs_path
        # - Apply API and log protections.
        if protected_path:
            # - Apply configured HTTPS-only cookie policy.
            if config.cookie_secure and request.url.scheme != "https":
                # - Return the computed result.
                # - status_code=400: HTTP response status code.
                return JSONResponse({"detail": "API vyžaduje HTTPS."}, status_code=400)
            # - Protect requests that change data.
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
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
                    # - Return the computed result.
                    return JSONResponse(
                        # - status_code=403: HTTP response status code.
                        {"detail": "Požadavek nemá důvěryhodný původ."}, status_code=403
                    )
        # - HTTP response from request.
        # - await: Wait for asynchronous operation.
        response = await call_next(request)
        # - Apply API and log protections.
        if protected_path:
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        # - Add log viewer security headers.
        if logs_path:
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
            )
            response.headers["Referrer-Policy"] = "no-referrer"
        # - Return the prepared result.
        return response

    # - Register shared HTTP request handling.
    app.add_middleware(
        CORSMiddleware,
        # - allow_origins: Allowed browser CORS origins.
        allow_origins=list(config.allowed_origins),
        # - allow_credentials=True: Allow cookies in CORS.
        allow_credentials=True,
        # - allow_methods: Allowed HTTP request methods.
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        # - allow_headers: Allowed browser request headers.
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    # === Method: http_error ===
    # Returns the HTTP error without changing authentication cookies.
    # Input request: HTTP request supplied by FastAPI.
    # Input error: Exception supplied by FastAPI handler.
    # - Handle this exception in FastAPI.
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        # - HTTP response from request.
        response = JSONResponse(
            {"detail": error.detail},
            # - status_code: HTTP response status code.
            status_code=error.status_code,
            # - headers: Request or response metadata.
            headers=error.headers,
        )
        # A delayed rejection of an old cookie must not delete a newer login.
        # Only successful login/refresh/logout responses modify authentication cookies.
        # - Return the prepared result.
        return response

    # === Method: invalid_input ===
    # Returns field errors without exposing submitted passwords or raw input.
    # Input request: HTTP request supplied by FastAPI.
    # Input error: Exception supplied by FastAPI handler.
    # - Handle this exception in FastAPI.
    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, error: RequestValidationError):
        # Never echo passwords or the raw submitted body in validation errors.
        # - Safe field error descriptions.
        # - Comprehension: Build collection using loop.
        errors = [
            # - join(): Join rows with matching identifiers.
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            for item in error.errors()
        ]
        # - Return the computed result.
        return JSONResponse(
            # - status_code=422: HTTP response status code.
            {"detail": "Neplatná vstupní data.", "errors": errors}, status_code=422
        )

    # === Method: service_pending ===
    # Returns HTTP 501 when a business method is still unfinished.
    # Input request: HTTP request supplied by FastAPI.
    # Input error: Exception supplied by FastAPI handler.
    # - Handle this exception in FastAPI.
    @app.exception_handler(NotImplementedError)
    async def service_pending(request: Request, error: NotImplementedError):
        # - Return the computed result.
        return JSONResponse(
            # - status_code=501: HTTP response status code.
            {"detail": f"Chybí implementace služby: {error}"}, status_code=501
        )

    # === Method: conflicting_data ===
    # Returns HTTP 409 when a database constraint rejects the data.
    # Input request: HTTP request supplied by FastAPI.
    # Input error: Exception supplied by FastAPI handler.
    # - Handle this exception in FastAPI.
    @app.exception_handler(IntegrityError)
    async def conflicting_data(request: Request, error: IntegrityError):
        # - Return the computed result.
        return JSONResponse(
            # - status_code=409: HTTP response status code.
            {"detail": "Data jsou v konfliktu s existujícím záznamem."}, status_code=409
        )

    # === Method: database_unavailable ===
    # Returns HTTP 503 when a database operation fails.
    # Input request: HTTP request supplied by FastAPI.
    # Input error: Exception supplied by FastAPI handler.
    # - Handle this exception in FastAPI.
    @app.exception_handler(SQLAlchemyError)
    async def database_unavailable(request: Request, error: SQLAlchemyError):
        # - Return the computed result.
        return JSONResponse(
            {"detail": "Databáze není dostupná nebo není inicializovaná."},
            # - status_code=503: HTTP response status code.
            status_code=503,
        )

    # === Method: root ===
    # Returns a small message showing that the backend is responding.
    # Inputs: No arguments from caller.
    # - Register this HTTP route handler.
    @app.get("/")
    def root():
        # - Return named response data.
        return {"message": "Backend funguje"}

    # - Register this HTTP route group.
    app.include_router(logs.router)
    # - Process each listed option.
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
        # - Register this HTTP route group.
        # - prefix='/api': Shared route URL prefix.
        app.include_router(module.router, prefix="/api")
    # - Return the prepared result.
    return app


# - Configured FastAPI application.
app = create_app()
