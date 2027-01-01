"""HTTP/security regression checks using an isolated in-memory database only."""
# - Inputs: Artificial values from tests.
# - self: Test instance created by unittest.
# - fixtures: Shared data from fixtures.py.
# - patch: Temporary method or value replacement.
# - Assertions: Actual value, then expected value.
# - 200: Request succeeded.
# - 201: Record created.
# - 204: Success without response body.
# - 400: Invalid request or transport.
# - 401: Valid login required.
# - 403: Requested action forbidden.
# - 404: Requested resource not found.
# - 422: Input validation failed.
# - 429: Too many login attempts.
# - 501: Business operation not implemented.
# - 503: Required resource unavailable.
# - CSRF: Prevent unwanted authenticated changes.
# - CORS: Browser cross-origin access rules.

# - Operating system and environment helpers.
import os
# - Python import path helpers.
import sys
# - Python test framework and replacements.
import unittest
# - Automatically cleaned temporary test folders.
import tempfile
# - Calendar dates, timestamps, and durations.
from datetime import UTC, datetime, timedelta
# - Filesystem path objects.
from pathlib import Path
# - Python test framework and replacements.
from unittest.mock import patch

# - Set isolated test database configuration.
os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
# - Make backend modules importable here.
# - Read and validate URL identifier.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# - HTTP framework and dependency helpers.
from fastapi.testclient import TestClient
# - Database models, sessions, and queries.
from sqlalchemy import create_engine, event, func, select
# - Database models, sessions, and queries.
from sqlalchemy.orm import sessionmaker
# - Database models, sessions, and queries.
from sqlalchemy.pool import StaticPool

# - Project API configuration helpers.
from config import ApiConfig
# - Project database connection and sessions.
from database import Base, get_db
# - Optional isolated test-password storage.
from dev_login import (
    create_table as create_test_password_table,
    purge as purge_test_passwords,
    test_credentials,
)
# - FastAPI application factory.
from main import create_app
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
from schemas import EmployeePatch, GenerationStart, RequestResponse
# - Project authentication and session helpers.
from security import hash_password, token_digest
# - Project business operation methods.
from services import requests, workspace
# - Project business operation methods.
from services import employees, generation, planning, settings as settings_service
# - Artificial data from tests/fixtures.py.
from fixtures import (
    employee as employee_fixture,
    settings as settings_fixture,
    workspace as workspace_fixture,
)


# === Class: ApiTests ===
# Groups tests that Python unittest discovers and runs.
class ApiTests(unittest.TestCase):
    # === Method: setUpClass ===
    # Creates a shared test password hash once before the class tests run.
    # Input cls: Current class supplied by Python.
    # - Python supplies cls, not self.
    @classmethod
    def setUpClass(cls):
        # - Password entered or test-defined.
        cls.password = "Example-password-8"
        # - Password library output for storage.
        cls.password_hash = hash_password(cls.password)

    # === Method: setUp ===
    # Prepares fresh test data before unittest runs each test method.
    # Input self: Test instance created by unittest.
    def setUp(self):
        # - Database connection manager.
        self.engine = create_engine(
            # - poolclass: Database connection reuse strategy.
            # - connect_args: Database driver connection options.
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )

        # === Method: sqlite_functions ===
        # Adds the SQL functions and foreign key checks required by SQLite tests.
        # Input connection: Open connection supplied by SQLAlchemy.
        # Input record: Connection record supplied by SQLAlchemy.
        # - SQLAlchemy calls this event handler.
        @event.listens_for(self.engine, "connect")
        def sqlite_functions(connection, record):
            # - Register SQLite-compatible SQL helper.
            # - lambda: Small unnamed callback function.
            connection.create_function("btrim", 1, lambda value: value.strip())
            # - Run the prepared SQL statement.
            connection.execute("PRAGMA foreign_keys = ON")

        # - Selected SQLAlchemy table definitions.
        tables = [
            User.__table__,
            Employee.__table__,
            Qualification.__table__,
            EmployeeQualification.__table__,
            AuthSession.__table__,
            RefreshToken.__table__,
        ]
        # - Create missing model tables.
        Base.metadata.create_all(self.engine, tables=tables)
        # - Factory for database sessions.
        self.sessions = sessionmaker(self.engine)
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Queue several records for saving.
            db.add_all(
                [
                    User(
                        # - id=1: Record identifier.
                        id=1,
                        # - email='manager@example.com': Account email address.
                        email="manager@example.com",
                        # - full_name='Manager': Account full name.
                        full_name="Manager",
                        # - password_hash: Stored password hash.
                        password_hash=self.password_hash,
                        # - role='manager': Account permission role.
                        role="manager",
                        # - is_active=True: Account activation flag.
                        is_active=True,
                    ),
                    User(
                        # - id=2: Record identifier.
                        id=2,
                        # - email='staff@example.com': Account email address.
                        email="staff@example.com",
                        # - full_name='Staff': Account full name.
                        full_name="Staff",
                        # - password_hash: Stored password hash.
                        password_hash=self.password_hash,
                        # - role='staff': Account permission role.
                        role="staff",
                        # - is_active=True: Account activation flag.
                        is_active=True,
                    ),
                ]
            )
            # - Send inserts; keep transaction open.
            db.flush()
            # - Queue record for database saving.
            # - user_id=2: Linked account identifier.
            # - profession='Doctor': Displayed profession name.
            # - profession_type='doctor': Doctor or nurse category.
            db.add(Employee(user_id=2, profession="Doctor", profession_type="doctor"))
        # - Application or test configuration.
        self.config = ApiConfig(
            # - cookie_secure=True: HTTPS cookies only.
            # - allowed_origins: Trusted request page origins.
            # - Comma: Single-item tuple, not string.
            # - testserver: HTTPS name for TestClient.
            cookie_secure=True, allowed_origins=("https://testserver",)
        )
        # - Configured FastAPI application.
        self.app = create_app(self.config)

        # === Method: test_db ===
        # Supplies the isolated test database session instead of the real dependency.
        # Inputs: No arguments from caller.
        def test_db():
            # - Open session from session factory.
            with self.sessions() as db:
                # - Provide resource until caller finishes.
                yield db

        self.app.dependency_overrides[get_db] = test_db
        self.client = TestClient(
            self.app,
            # - base_url='https://testserver': Test client server address.
            base_url="https://testserver",
            # - headers: Request or response metadata.
            headers={"Origin": "https://testserver"},
        )

    # === Method: tearDown ===
    # Closes test resources after unittest runs each test method.
    # Input self: Test instance created by unittest.
    def tearDown(self):
        # - Close this resource.
        self.client.close()
        # - Release database engine connections.
        self.engine.dispose()

    # === Method: login ===
    # Signs in through the selected test client and checks the response.
    # Input self: Test instance created by unittest.
    # Input client: Optional client from calling test.
    # Input email: Account email from caller.
    def login(self, client=None, email="manager@example.com"):
        client = client or self.client
        # - HTTP response from request.
        response = client.post(
            # - json: JSON request body.
            "/api/auth/login", json={"email": email, "password": self.password}
        )
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 200, response.text)
        # - Return the prepared result.
        return response

    # === Method: csrf ===
    # Builds a CSRF request header from the selected test client cookie.
    # Input self: Test instance created by unittest.
    # Input client: Optional client from calling test.
    def csrf(self, client=None):
        client = client or self.client
        # - Return named response data.
        return {"X-CSRF-Token": client.cookies.get(self.config.csrf_cookie)}

    # === Method: test_account_picker_is_disabled_by_default ===
    # Checks this behavior: account picker is disabled by default.
    # Input self: Test instance created by unittest.
    def test_account_picker_is_disabled_by_default(self):
        # - HTTP response from request.
        response = self.client.get("/api/auth/accounts")
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 200)
        # - Compare actual and expected values.
        self.assertEqual(response.json(), {"enabled": False, "accounts": []})

    # === Method: test_https_test_picker_can_be_explicitly_enabled ===
    # Checks this behavior: HTTPS test picker can be explicitly enabled.
    # Input self: Test instance created by unittest.
    def test_https_test_picker_can_be_explicitly_enabled(self):
        # - Application or test configuration.
        config = ApiConfig(
            # - dev_account_picker=True: Enable optional test account picker.
            # - allowed_origins: Trusted request page origins.
            # - Comma: Single-item tuple, not string.
            # - testserver: HTTPS name for TestClient.
            dev_account_picker=True, allowed_origins=("https://testserver",)
        )
        # - Require a true condition.
        self.assertTrue(config.cookie_secure)

    # === Method: picker_client ===
    # Builds a local HTTP client with the test account picker enabled.
    # Input self: Test instance created by unittest.
    def picker_client(self):
        create_test_password_table(self.engine)
        # - Configured FastAPI application.
        app = create_app(
            ApiConfig(
                # - cookie_secure=False: Allow local HTTP cookies.
                cookie_secure=False,
                # - dev_account_picker=True: Enable optional test account picker.
                dev_account_picker=True,
                # - allowed_origins: Trusted request page origins.
                # - Comma: Single-item tuple, not string.
                # - localhost: This machine, HTTP test origin.
                allowed_origins=("http://localhost",),
            )
        )
        app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        # - Return the computed result.
        return TestClient(
            # - base_url='http://localhost': Test client server address.
            # - headers: Request or response metadata.
            app, base_url="http://localhost", headers={"Origin": "http://localhost"}
        )

    # === Method: test_local_account_picker_returns_metadata_without_authenticating ===
    # Checks this behavior: local account picker returns metadata without authenticating.
    # Input self: Test instance created by unittest.
    def test_local_account_picker_returns_metadata_without_authenticating(self):
        create_test_password_table(self.engine)
        # - Configured FastAPI application.
        app = create_app(
            ApiConfig(
                # - cookie_secure=False: Allow local HTTP cookies.
                cookie_secure=False,
                # - dev_account_picker=True: Enable optional test account picker.
                dev_account_picker=True,
                # - allowed_origins: Trusted request page origins.
                # - Comma: Single-item tuple, not string.
                # - localhost: This machine, HTTP test origin.
                allowed_origins=("http://localhost",),
            )
        )
        app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        # - Close test client after block.
        # - base_url='http://localhost': Test client server address.
        with TestClient(app, base_url="http://localhost") as client:
            # - Compare actual and expected values.
            self.assertEqual(client.get("/api/auth/accounts").status_code, 403)
            # - Compare actual and expected values.
            self.assertEqual(
                client.get(
                    # - headers: Request or response metadata.
                    "/api/auth/accounts", headers={"Origin": "http://evil.example"}
                ).status_code,
                403,
            )
            # - HTTP response from request.
            response = client.get(
                # - headers: Request or response metadata.
                "/api/auth/accounts", headers={"Referer": "http://localhost/"}
            )
            # - Compare actual and expected values.
            self.assertEqual(response.status_code, 200)
            # - Compare actual and expected values.
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            # - Compare actual and expected values.
            self.assertEqual(
                response.json(),
                {
                    # - enabled: Rule activation or suspension.
                    "enabled": True,
                    "accounts": [
                        {
                            # - id: Record identifier.
                            "id": "1",
                            # - name: Display name.
                            "name": "Manager",
                            # - email: Account email address.
                            "email": "manager@example.com",
                            # - role: Account permission role.
                            "role": "admin",
                            # - active: Account activation flag.
                            "active": True,
                            # - password: Submitted account password.
                            "password": None,
                        },
                        {
                            # - id: Record identifier.
                            "id": "2",
                            # - name: Display name.
                            "name": "Staff",
                            # - email: Account email address.
                            "email": "staff@example.com",
                            # - role: Account permission role.
                            "role": "staff",
                            # - active: Account activation flag.
                            "active": True,
                            # - password: Submitted account password.
                            "password": None,
                        },
                    ],
                },
            )
            # - Reject unexpected item or text.
            self.assertNotIn("set-cookie", response.headers)
            # - Compare actual and expected values.
            self.assertEqual(client.get("/api/auth/me").status_code, 401)

    # === Method: test_test_password_can_be_saved_without_creating_a_session ===
    # Checks this behavior: test password can be saved without creating a session.
    # Input self: Test instance created by unittest.
    def test_test_password_can_be_saved_without_creating_a_session(self):
        # - Close test client after block.
        with self.picker_client() as client:
            # - Input or response data.
            data = {"email": "manager@example.com", "password": self.password}
            # - HTTP response from request.
            # - json: JSON request body.
            response = client.post("/api/auth/accounts/password", json=data)
            # - Compare actual and expected values.
            self.assertEqual(response.status_code, 204)
            # - Reject unexpected item or text.
            self.assertNotIn("set-cookie", response.headers)
            # - Compare actual and expected values.
            self.assertEqual(client.get("/api/auth/me").status_code, 401)
            # - Send request through test client.
            accounts = client.get("/api/auth/accounts")
            # - Compare actual and expected values.
            self.assertEqual(accounts.headers["Cache-Control"], "no-store")
            # - Compare actual and expected values.
            self.assertEqual(accounts.json()["accounts"][0]["password"], self.password)
            # - Send request through test client.
            # - json: JSON request body.
            client.post("/api/auth/accounts/password", json=data)
            # - Open session from session factory.
            with self.sessions() as db:
                # - Compare actual and expected values.
                self.assertEqual(db.get(User, 1).password_hash, self.password_hash)
                # - Compare actual and expected values.
                self.assertEqual(
                    # - scalar(): Read one scalar query result.
                    db.scalar(select(func.count()).select_from(test_credentials)), 1
                )

    # === Method: test_test_password_rejects_incorrect_passwords_and_untrusted_origins ===
    # Checks this behavior: test password rejects incorrect passwords and untrusted origins.
    # Input self: Test instance created by unittest.
    def test_test_password_rejects_incorrect_passwords_and_untrusted_origins(self):
        # - Close test client after block.
        with self.picker_client() as client:
            # - Send request through test client.
            wrong = client.post(
                "/api/auth/accounts/password",
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": "incorrect-password"},
            )
            # - Compare actual and expected values.
            self.assertEqual(wrong.status_code, 401)
            # - Send request through test client.
            blocked = client.post(
                "/api/auth/accounts/password",
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": self.password},
                # - headers: Request or response metadata.
                headers={"Origin": "http://evil.example"},
            )
            # - Compare actual and expected values.
            self.assertEqual(blocked.status_code, 403)
            # - Open session from session factory.
            with self.sessions() as db:
                # - Compare actual and expected values.
                self.assertEqual(
                    # - scalar(): Read one scalar query result.
                    db.scalar(select(func.count()).select_from(test_credentials)), 0
                )

    # === Method: test_test_mode_login_captures_password_but_normal_login_does_not ===
    # Checks this behavior: test mode login captures password but normal login does not.
    # Input self: Test instance created by unittest.
    def test_test_mode_login_captures_password_but_normal_login_does_not(self):
        # - Close test client after block.
        with self.picker_client() as client:
            # - Sign in through test helper.
            self.login(client)
            # - Compare actual and expected values.
            self.assertEqual(
                client.get("/api/auth/accounts").json()["accounts"][0]["password"],
                self.password,
            )
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Run the prepared SQL statement.
            db.execute(test_credentials.delete())
        # - Sign in through test helper.
        self.login()
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(test_credentials)), 0
            )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                "/api/auth/accounts/password",
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": self.password},
            ).status_code,
            404,
        )

    # === Method: test_changed_password_stops_offering_an_outdated_test_copy ===
    # Checks this behavior: changed password stops offering an outdated test copy.
    # Input self: Test instance created by unittest.
    def test_changed_password_stops_offering_an_outdated_test_copy(self):
        # - Close test client after block.
        with self.picker_client() as client:
            # - Send request through test client.
            client.post(
                "/api/auth/accounts/password",
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": self.password},
            )
            # - Commit together; rollback on error.
            with self.sessions.begin() as db:
                # - Password library output for storage.
                db.get(User, 1).password_hash = hash_password("New-example-password-8")
            # - Require no stored value.
            self.assertIsNone(
                client.get("/api/auth/accounts").json()["accounts"][0]["password"]
            )

    # === Method: test_purging_test_passwords_preserves_normal_accounts_and_login ===
    # Checks this behavior: purging test passwords preserves normal accounts and login.
    # Input self: Test instance created by unittest.
    def test_purging_test_passwords_preserves_normal_accounts_and_login(self):
        # - Close test client after block.
        with self.picker_client() as client:
            # - Send request through test client.
            client.post(
                "/api/auth/accounts/password",
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": self.password},
            )
        purge_test_passwords(self.engine)
        purge_test_passwords(self.engine)
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.get("/api/auth/accounts").json(),
            {"enabled": False, "accounts": []},
        )
        # - Sign in through test helper.
        self.login()
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(db.get(User, 1).password_hash, self.password_hash)
            # - Compare actual and expected values.
            # - scalar(): Read one scalar query result.
            self.assertEqual(db.scalar(select(func.count()).select_from(User)), 2)

    # === Method: test_all_contract_routes_are_registered ===
    # Checks this behavior: all contract routes are registered.
    # Input self: Test instance created by unittest.
    def test_all_contract_routes_are_registered(self):
        # - Required routes or result values.
        expected = {
            ("post", "/api/auth/login"),
            ("post", "/api/auth/refresh"),
            ("get", "/api/auth/me"),
            ("get", "/api/logs"),
            ("post", "/api/auth/logout"),
            ("get", "/api/workspace"),
            ("post", "/api/employees"),
            ("patch", "/api/employees/{employee_id}"),
            ("post", "/api/requests"),
            ("patch", "/api/requests/{request_id}"),
            ("post", "/api/requests/{request_id}/decision"),
            ("post", "/api/requests/submit"),
            ("put", "/api/settings"),
            ("put", "/api/planning"),
            ("post", "/api/generation"),
            ("post", "/api/generation/control"),
            ("post", "/api/schedules/{schedule_id}/publish"),
            ("patch", "/api/shifts/{shift_id}"),
            ("get", "/api/shifts/{shift_id}/swap-candidates"),
            ("post", "/api/swaps"),
            ("post", "/api/swaps/{swap_id}/respond"),
        }
        # - Observed routes or result values.
        # - Comprehension: Build collection using loop.
        actual = {
            (method, path)
            for path, methods in self.app.openapi()["paths"].items()
            for method in methods
        }
        # - Require a true condition.
        self.assertTrue(expected <= actual)

    # === Method: test_anonymous_requests_require_authentication ===
    # Checks this behavior: anonymous requests require authentication.
    # Input self: Test instance created by unittest.
    def test_anonymous_requests_require_authentication(self):
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/workspace").status_code, 401)
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_logs_shell_is_available_without_exposing_log_data ===
    # Checks this behavior: logs shell is available without exposing log data.
    # Input self: Test instance created by unittest.
    def test_logs_shell_is_available_without_exposing_log_data(self):
        # - Send request through test client.
        page = self.client.get("/logs")
        # - Compare actual and expected values.
        self.assertEqual(page.status_code, 200)
        # - Require expected item or text.
        self.assertIn('id="login-form"', page.text)
        # - Require expected item or text.
        self.assertIn('id="output"', page.text)
        # - Compare actual and expected values.
        self.assertEqual(page.headers["cache-control"], "no-store")
        # - Require expected item or text.
        self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
        # - Process each test-defined input case.
        for path, mime in (
            ("/logs/assets/app.mjs", "text/javascript"),
            ("/logs/assets/style.css", "text/css"),
        ):
            # - HTTP response from request.
            response = self.client.get(path)
            # - Compare actual and expected values.
            self.assertEqual(response.status_code, 200)
            # - Require expected item or text.
            self.assertIn(mime, response.headers["content-type"])

    # === Method: test_log_data_requires_management_and_honors_session_expiry ===
    # Checks this behavior: log data requires management and honors session expiry.
    # Input self: Test instance created by unittest.
    def test_log_data_requires_management_and_honors_session_expiry(self):
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/logs").status_code, 401)
        # - Sign in through test helper.
        # - email='staff@example.com': Account email address.
        self.login(email="staff@example.com")
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/logs").status_code, 403)
        # - Sign in through test helper.
        self.login()
        # - Temporarily replace selected method behavior.
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {"LOG_DIR": directory}),
        ):
            # - Selected log or temporary file.
            # - Read and validate URL identifier.
            path = Path(directory) / "backend-42.log"
            # - Write text into test file.
            # - encoding='utf-8': Text file character encoding.
            path.write_text("2027-01-01 10:00:00,000 INFO: First\n", encoding="utf-8")
            # - Operation output for further checks.
            result = self.client.get("/api/logs")
            # - Compare actual and expected values.
            self.assertEqual(result.status_code, 200, result.text)
            # - Compare actual and expected values.
            self.assertEqual(result.headers["cache-control"], "no-store")
            # - Require expected item or text.
            self.assertIn("First", result.json()["entries"][0]["text"])
            # - Close file automatically after block.
            # - encoding='utf-8': Text file character encoding.
            with path.open("a", encoding="utf-8") as stream:
                stream.write("2027-01-01 10:00:01,000 INFO: New line\n")
            # - Compare actual and expected values.
            self.assertEqual(len(self.client.get("/api/logs").json()["entries"]), 2)
            self.expire_access()
            # - Compare actual and expected values.
            self.assertEqual(self.client.get("/api/logs").status_code, 401)

    # === Method: test_log_limit_and_https_are_enforced ===
    # Checks this behavior: log limit and HTTPS are enforced.
    # Input self: Test instance created by unittest.
    def test_log_limit_and_https_are_enforced(self):
        # - Sign in through test helper.
        self.login()
        # - Process each test-defined input case.
        for limit in (0, 501, "bad"):
            # - Compare actual and expected values.
            self.assertEqual(
                # - params: URL query parameters.
                self.client.get("/api/logs", params={"limit": limit}).status_code, 422
            )
        # - Close test client after block.
        # - base_url='http://testserver': Test client server address.
        with TestClient(self.app, base_url="http://testserver") as plain:
            # - Compare actual and expected values.
            self.assertEqual(plain.get("/logs").status_code, 400)

    # === Method: test_log_directory_errors_do_not_expose_internal_paths ===
    # Checks this behavior: log directory errors do not expose internal paths.
    # Input self: Test instance created by unittest.
    def test_log_directory_errors_do_not_expose_internal_paths(self):
        # - Sign in through test helper.
        self.login()
        # - Temporarily replace selected method behavior.
        with patch(
            # - side_effect: Replacement behavior for this test.
            "routers.logs.read_log_tail", side_effect=PermissionError("private/path")
        ):
            # - HTTP response from request.
            response = self.client.get("/api/logs")
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 503)
        # - Reject unexpected item or text.
        self.assertNotIn("private/path", response.text)

    # === Method: test_staff_is_denied_every_management_write ===
    # Checks this behavior: staff is denied every management write.
    # Input self: Test instance created by unittest.
    def test_staff_is_denied_every_management_write(self):
        # - Sign in through test helper.
        # - email='staff@example.com': Account email address.
        self.login(email="staff@example.com")
        # - Request scenarios defined by test.
        cases = [
            (
                "POST",
                "/api/employees",
                {
                    # - name: Display name.
                    "name": "Test",
                    # - email: Account email address.
                    "email": "new@example.com",
                    # - password: Submitted account password.
                    "password": "12345678",
                    # - profession: Displayed profession name.
                    "profession": "Doctor",
                    # - professionType: Doctor or nurse category.
                    "professionType": "doctor",
                },
            ),
            ("PATCH", "/api/employees/2", {"active": False}),
            ("PUT", "/api/settings", settings_fixture()),
            ("PUT", "/api/planning", {"month": "2027-02"}),
            (
                "POST",
                "/api/generation",
                {"month": "2027-02", "processes": 2, "mode": "LIMIT", "limit": 1},
            ),
            ("POST", "/api/generation/control", {"action": "pause"}),
            ("POST", "/api/schedules/1/publish", None),
            ("PATCH", "/api/shifts/1", {"employeeIds": []}),
            ("POST", "/api/requests/1/decision", {"status": "approved"}),
        ]
        # - Process each item or condition.
        for method, path, body in cases:
            # - path: URL path or filesystem location.
            with self.subTest(path=path):
                # - Operation output for further checks.
                result = self.client.request(
                    # - json: JSON request body.
                    # - headers: Request or response metadata.
                    method, path, json=body, headers=self.csrf()
                )
                # - Compare actual and expected values.
                self.assertEqual(result.status_code, 403, result.text)

    # === Method: test_manager_cannot_execute_staff_swap_actions ===
    # Checks this behavior: manager cannot execute staff swap actions.
    # Input self: Test instance created by unittest.
    def test_manager_cannot_execute_staff_swap_actions(self):
        # - Sign in through test helper.
        self.login()
        # - Process each test-defined input case.
        for method, path, body in [
            ("GET", "/api/shifts/1/swap-candidates", None),
            (
                "POST",
                "/api/swaps",
                {
                    # - offeredShiftId: Sender offered shift identifier.
                    "offeredShiftId": "1",
                    # - candidates: Recipient and target shift pairs.
                    "candidates": [{"employeeId": "2", "shiftId": "3"}],
                },
            ),
            ("POST", "/api/swaps/1/respond", {"action": "accept"}),
            ("POST", "/api/requests/submit", None),
        ]:
            # - path: URL path or filesystem location.
            with self.subTest(path=path):
                # - Compare actual and expected values.
                self.assertEqual(
                    self.client.request(
                        # - json: JSON request body.
                        # - headers: Request or response metadata.
                        method, path, json=body, headers=self.csrf()
                    ).status_code,
                    403,
                )

    # === Method: test_manager_employee_write_delegates_and_filters_response ===
    # Checks this behavior: manager employee write delegates and filters response.
    # Input self: Test instance created by unittest.
    def test_manager_employee_write_delegates_and_filters_response(self):
        # - Sign in through test helper.
        self.login()
        # - Request data or parsed response.
        body = {
            # - name: Display name.
            "name": "Test",
            # - email: Account email address.
            "email": "new@example.com",
            # - password: Submitted account password.
            "password": "12345678",
            # - profession: Displayed profession name.
            "profession": "Doctor",
            # - professionType: Doctor or nurse category.
            "professionType": "doctor",
        }
        # - Temporarily replace selected method behavior.
        with patch.object(
            employees,
            "create_employee",
            # - return_value: Replacement method return value.
            # - **mapping: Merge existing dictionary values.
            return_value={**employee_fixture(), "password_hash": "must-not-leak"},
        ) as operation:
            # - HTTP response from request.
            response = self.client.post(
                # - json: JSON request body.
                # - headers: Request or response metadata.
                "/api/employees", json=body, headers=self.csrf()
            )
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 201, response.text)
        # - Reject unexpected item or text.
        self.assertNotIn("password", response.text)
        # - Compare actual and expected values.
        self.assertEqual(
            # - get_secret_value(): Read protected password field text.
            operation.call_args.args[1].password.get_secret_value(), "12345678"
        )
        # - Compare actual and expected values.
        self.assertEqual(operation.call_args.args[2].id, 1)

    # === Method: test_employee_patch_keeps_new_rules_and_omitted_fields ===
    # Checks this behavior: employee patch keeps new rules and omitted fields.
    # Input self: Test instance created by unittest.
    def test_employee_patch_keeps_new_rules_and_omitted_fields(self):
        # - Sign in through test helper.
        self.login()
        # - Temporarily replace selected method behavior.
        with patch.object(
            # - return_value: Replacement method return value.
            employees, "update_employee", return_value=employee_fixture()
        ) as operation:
            # - HTTP response from request.
            response = self.client.patch(
                "/api/employees/2",
                # - json: JSON request body.
                json={"limitRules": [{"scope": "week", "minDay": 2}], "active": False},
                # - headers: Request or response metadata.
                headers=self.csrf(),
            )
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 200, response.text)
        # - Validated update passed by router.
        change = operation.call_args.args[2]
        # - Compare actual and expected values.
        self.assertEqual(change.limit_rules[0].min_day, 2)
        # - Reject unexpected item or text.
        self.assertNotIn("password", change.model_fields_set)

    # === Method: test_settings_and_period_selection_delegate_validated_configuration ===
    # Checks this behavior: settings and period selection delegate validated configuration.
    # Input self: Test instance created by unittest.
    def test_settings_and_period_selection_delegate_validated_configuration(self):
        # - Sign in through test helper.
        self.login()
        # - Temporarily replace selected method behavior.
        with patch.object(settings_service, "save_settings") as save:
            # - HTTP response from request.
            response = self.client.put(
                # - json: JSON request body.
                # - headers: Request or response metadata.
                "/api/settings", json=settings_fixture(), headers=self.csrf()
            )
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 204, response.text)
        # - Compare actual and expected values.
        self.assertEqual(save.call_args.args[1].cutoff_days, 7)
        # - Temporarily replace selected method behavior.
        with patch.object(
            planning,
            "select_period",
            # - return_value: Replacement method return value.
            return_value={
                # - month: Planning month key.
                "month": "2027-02",
                # - from: Inclusive range start date.
                "from": "2027-02-03",
                # - to: Inclusive range end date.
                "to": "2027-03-02",
                # - cutoff: Last staff request date.
                "cutoff": "2027-01-27",
                # - closed: Staff request cutoff passed.
                "closed": False,
            },
        ) as select_period:
            # - HTTP response from request.
            response = self.client.put(
                "/api/planning",
                # - json: JSON request body.
                json={"month": "2027-02", "from": "2027-02-03", "to": "2027-03-02"},
                # - headers: Request or response metadata.
                headers=self.csrf(),
            )
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 200, response.text)
        # - Compare actual and expected values.
        self.assertEqual(
            select_period.call_args.args[1].to_date.isoformat(), "2027-03-02"
        )

    # === Method: test_generation_modes_reach_service_without_unused_values ===
    # Checks this behavior: generation modes reach service without unused values.
    # Input self: Test instance created by unittest.
    def test_generation_modes_reach_service_without_unused_values(self):
        # - Sign in through test helper.
        self.login()
        # - Process each test-defined input case.
        for mode, extra in (
            ("UNLIMITED", {}),
            ("LIMIT", {"limit": 1}),
            ("TIMEOUT", {"timeout": 1}),
        ):
            # - mode: Processing or generation mode.
            with self.subTest(mode=mode):
                # - Generation job response data.
                job = dict(
                    # - id='1': Record identifier.
                    id="1",
                    # - month='2027-02': Planning month key.
                    month="2027-02",
                    # - mode: Processing or generation mode.
                    mode=mode,
                    # - processes=2: Requested worker process count.
                    processes=2,
                    # - status='running': Current record state.
                    status="running",
                    # - found=0: Number of saved solutions.
                    found=0,
                    # - target: LIMIT mode solution target.
                    target=extra.get("limit"),
                    # - stale=False: Inputs changed after generation started.
                    stale=False,
                    # - workers: Generation worker progress records.
                    workers=[],
                )
                # - Temporarily replace selected method behavior.
                with patch.object(
                    # - return_value: Replacement method return value.
                    generation, "start_generation", return_value=job
                ) as start:
                    # - HTTP response from request.
                    response = self.client.post(
                        "/api/generation",
                        # - json: JSON request body.
                        # - **mapping: Merge existing dictionary values.
                        json={
                            # - month: Planning month key.
                            "month": "2027-02",
                            # - processes: Requested worker process count.
                            "processes": 2,
                            # - mode: Processing or generation mode.
                            "mode": mode,
                            **extra,
                        },
                        # - headers: Request or response metadata.
                        headers=self.csrf(),
                    )
                # - Compare actual and expected values.
                self.assertEqual(response.status_code, 201, response.text)
                # - Compare actual and expected values.
                self.assertEqual(start.call_args.args[1].mode, mode)
                # - Compare actual and expected values.
                self.assertEqual(start.call_args.args[1].processes, 2)

    # === Method: test_all_run_controls_delegate_without_implicit_restart ===
    # Checks this behavior: all run controls delegate without implicit restart.
    # Input self: Test instance created by unittest.
    def test_all_run_controls_delegate_without_implicit_restart(self):
        # - Sign in through test helper.
        self.login()
        # - Process each test-defined input case.
        for action in ("pause", "resume", "stop"):
            # - Temporarily replace selected method behavior.
            with (
                # - action: Requested control or exchange action.
                self.subTest(action=action),
                patch.object(generation, "control_generation") as control,
            ):
                # - HTTP response from request.
                response = self.client.post(
                    "/api/generation/control",
                    # - json: JSON request body.
                    json={"action": action},
                    # - headers: Request or response metadata.
                    headers=self.csrf(),
                )
                # - Compare actual and expected values.
                self.assertEqual(response.status_code, 204, response.text)
                # - Compare actual and expected values.
                self.assertEqual(control.call_args.args[1].action, action)

    # === Method: test_manager_workspace_exposes_only_completed_swaps ===
    # Checks this behavior: manager workspace exposes only completed swaps.
    # Input self: Test instance created by unittest.
    def test_manager_workspace_exposes_only_completed_swaps(self):
        # - Sign in through test helper.
        self.login()
        # - Input or response data.
        data = workspace_fixture()
        # - Shift exchange offers.
        # - Comprehension: Build collection using loop.
        data["swaps"] = [
            dict(
                # - id: Record identifier.
                id=str(i),
                # - senderId='2': Exchange sender identifier.
                senderId="2",
                # - recipientIds: Ordered recipient identifiers.
                recipientIds=["3"],
                # - offeredShiftId='1': Sender offered shift identifier.
                offeredShiftId="1",
                # - targetShiftIds: Matching target shift identifiers.
                targetShiftIds=["2"],
                # - status: Current record state.
                status=status,
            )
            for i, status in enumerate(("pending", "accepted", "rejected"), 1)
        ]
        # - Temporarily replace selected method behavior.
        # - return_value: Replacement method return value.
        with patch.object(workspace, "get_workspace", return_value=data):
            # - HTTP response from request.
            response = self.client.get("/api/workspace")
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 200, response.text)
        # - Compare actual and expected values.
        # - Comprehension: Build collection using loop.
        self.assertEqual([s["status"] for s in response.json()["swaps"]], ["accepted"])

    # === Method: test_private_advanced_rules_never_reach_staff ===
    # Checks this behavior: private advanced rules never reach staff.
    # Input self: Test instance created by unittest.
    def test_private_advanced_rules_never_reach_staff(self):
        # - Sign in through test helper.
        # - email='staff@example.com': Account email address.
        self.login(email="staff@example.com")
        # - Input or response data.
        data = workspace_fixture()
        # - Replace the specified mapping values.
        data["employees"][0].update(
            # - limitRules: Advanced working limit rules.
            # - scope='week': Weekly or period limits.
            # - minDay=2: Minimum day shift count.
            limitRules=[dict(scope="week", minDay=2)],
            # - cooperationRules: Advanced colleague relation rules.
            # - relationType='required': Blocked or required relation.
            # - colleagueIds: Related employee identifiers.
            cooperationRules=[dict(relationType="required", colleagueIds=["3"])],
        )
        # - Temporarily replace selected method behavior.
        # - return_value: Replacement method return value.
        with patch.object(workspace, "get_workspace", return_value=data):
            # - HTTP response from request.
            response = self.client.get("/api/workspace")
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 200, response.text)
        # - Process each test-defined input case.
        for key in ("email", "limitRules", "cooperationRules", "blockedIds"):
            # - Reject unexpected item or text.
            self.assertNotIn(key, response.json()["employees"][0])
        # - Require no stored value.
        self.assertIsNone(response.json()["settings"])

    # === Method: test_login_stores_only_digests_and_secure_cookies ===
    # Checks this behavior: login stores only digests and secure cookies.
    # Input self: Test instance created by unittest.
    def test_login_stores_only_digests_and_secure_cookies(self):
        # - HTTP response from request.
        response = self.login()
        # - Token read from request cookies.
        token = self.client.cookies.get(self.config.session_cookie)
        # - CSRF token from session code.
        csrf = self.client.cookies.get(self.config.csrf_cookie)
        cookies = response.headers.get_list("set-cookie")
        auth_cookie = next(
            value
            for value in cookies
            if value.startswith(self.config.session_cookie + "=")
        )
        # - Require expected item or text.
        self.assertIn("HttpOnly", auth_cookie)
        # - Require expected item or text.
        self.assertIn("Secure", auth_cookie)
        # - Require expected item or text.
        self.assertIn("SameSite=strict", auth_cookie)
        # - Require expected item or text.
        self.assertIn("Path=/", auth_cookie)
        # - Reject unexpected item or text.
        self.assertNotIn("Domain=", auth_cookie)
        # - Compare actual and expected values.
        self.assertEqual(len(token), 43)
        # - Reject unexpected item or text.
        self.assertNotIn(token, response.text)
        # - Reject unexpected item or text.
        self.assertNotIn("password", response.text)
        # - Compare actual and expected values.
        self.assertEqual(response.json()["role"], "admin")
        # - Open session from session factory.
        with self.sessions() as db:
            # - Session loaded from database.
            # - scalar(): Read one scalar query result.
            stored = db.scalar(select(AuthSession))
            # - Compare actual and expected values.
            self.assertEqual(stored.token_hash, token_digest(token))
            # - Compare actual and expected values.
            self.assertEqual(stored.csrf_hash, token_digest(csrf))
            # - Require different actual values.
            self.assertNotEqual(stored.token_hash, token)
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        # - Compare actual and expected values.
        self.assertEqual(response.headers["cache-control"], "no-store")

    # === Method: test_invalid_credentials_do_not_create_sessions ===
    # Checks this behavior: invalid credentials do not create sessions.
    # Input self: Test instance created by unittest.
    def test_invalid_credentials_do_not_create_sessions(self):
        # - Process each test-defined input case.
        for email in ("manager@example.com", "missing@example.com"):
            # - Operation output for further checks.
            result = self.client.post(
                # - json: JSON request body.
                "/api/auth/login", json={"email": email, "password": "wrong-password"}
            )
            # - Compare actual and expected values.
            self.assertEqual(result.status_code, 401)
            # - Compare actual and expected values.
            self.assertEqual(result.json()["detail"], "Neplatný e-mail nebo heslo.")
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )

    # === Method: test_bad_relogin_keeps_the_existing_valid_session ===
    # Checks this behavior: bad relogin keeps the existing valid session.
    # Input self: Test instance created by unittest.
    def test_bad_relogin_keeps_the_existing_valid_session(self):
        # - Sign in through test helper.
        self.login()
        # - HTTP response from request.
        response = self.client.post(
            "/api/auth/login",
            # - json: JSON request body.
            json={"email": "manager@example.com", "password": "wrong"},
        )
        # - Compare actual and expected values.
        self.assertEqual(response.status_code, 401)
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    # === Method: test_csrf_origin_and_token_are_required ===
    # Checks this behavior: CSRF origin and token are required.
    # Input self: Test instance created by unittest.
    def test_csrf_origin_and_token_are_required(self):
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                # - headers: Request or response metadata.
                headers={"Origin": "https://evil.example"},
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": self.password},
            ).status_code,
            403,
        )
        # - Sign in through test helper.
        self.login()
        # - Compare actual and expected values.
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 403)
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                # - headers: Request or response metadata.
                "/api/auth/logout", headers={"X-CSRF-Token": "a" * 43}
            ).status_code,
            403,
        )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                # - headers: Request or response metadata.
                # - **mapping: Merge existing dictionary values.
                "/api/auth/logout", headers={**self.csrf(), "Origin": "null"}
            ).status_code,
            403,
        )
        # - Compare actual and expected values.
        self.assertEqual(
            # - headers: Request or response metadata.
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )

    # === Method: test_logout_revokes_replayed_cookie ===
    # Checks this behavior: logout revokes replayed cookie.
    # Input self: Test instance created by unittest.
    def test_logout_revokes_replayed_cookie(self):
        # - Sign in through test helper.
        self.login()
        # - Token read from request cookies.
        token = self.client.cookies.get(self.config.session_cookie)
        # - Compare actual and expected values.
        self.assertEqual(
            # - headers: Request or response metadata.
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                # - headers: Request or response metadata.
                headers={"Cookie": f"{self.config.session_cookie}={token}"},
            ).status_code,
            401,
        )
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )

    # === Method: test_login_rotates_existing_session ===
    # Checks this behavior: login rotates existing session.
    # Input self: Test instance created by unittest.
    def test_login_rotates_existing_session(self):
        # - Sign in through test helper.
        self.login()
        # - Previous cookie before login.
        old = self.client.cookies.get(self.config.session_cookie)
        # - Sign in through test helper.
        self.login()
        # - Require different actual values.
        self.assertNotEqual(old, self.client.cookies.get(self.config.session_cookie))
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                # - headers: Request or response metadata.
                headers={"Cookie": f"{self.config.session_cookie}={old}"},
            ).status_code,
            401,
        )
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    # === Method: test_expired_session_is_rejected ===
    # Checks this behavior: expired session is rejected.
    # Input self: Test instance created by unittest.
    def test_expired_session_is_rejected(self):
        # - Sign in through test helper.
        self.login()
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Session loaded from database.
            # - scalar(): Read one scalar query result.
            stored = db.scalar(select(AuthSession))
            # - Record creation time.
            stored.created_at = datetime.now(UTC) - timedelta(hours=2)
            # - Absolute session expiry time.
            stored.expires_at = datetime.now(UTC) - timedelta(hours=1)
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: expire_access ===
    # Changes stored timestamps so the current access token is expired.
    # Input self: Test instance created by unittest.
    def expire_access(self):
        # - Token read from request cookies.
        token = self.client.cookies.get(self.config.access_cookie)
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Selected database record.
            record = db.get(AuthSession, token_digest(token))
            # - Record creation time.
            record.created_at = datetime.now(UTC) - timedelta(minutes=10)
            # - Absolute session expiry time.
            record.expires_at = datetime.now(UTC) - timedelta(minutes=5)

    # === Method: test_refresh_cookie_scope_and_digest_storage ===
    # Checks this behavior: refresh cookie scope and digest storage.
    # Input self: Test instance created by unittest.
    def test_refresh_cookie_scope_and_digest_storage(self):
        # - HTTP response from request.
        response = self.login()
        # - Refresh token from session code.
        refresh = self.client.cookies.get(self.config.refresh_cookie)
        cookies = response.headers.get_list("set-cookie")
        cookie = next(
            v for v in cookies if v.startswith(self.config.refresh_cookie + "=")
        )
        # - Require expected item or text.
        self.assertIn("HttpOnly", cookie)
        # - Require expected item or text.
        self.assertIn("Secure", cookie)
        # - Require expected item or text.
        self.assertIn("SameSite=strict", cookie)
        # - Require expected item or text.
        self.assertIn("Path=/api/auth", cookie)
        access_cookie = next(
            v for v in cookies if v.startswith(self.config.access_cookie + "=")
        )
        # - Require expected item or text.
        self.assertIn("Max-Age=300", access_cookie)
        # - Reject unexpected item or text.
        self.assertNotIn(refresh, response.text)
        # - Open session from session factory.
        with self.sessions() as db:
            # - Selected database record.
            record = db.get(RefreshToken, token_digest(refresh))
            # - Require an existing value.
            self.assertIsNotNone(record)
            # - Compare actual and expected values.
            self.assertEqual(
                record.access_token_hash,
                token_digest(self.client.cookies.get(self.config.access_cookie)),
            )
            # - Compare actual and expected values.
            self.assertEqual(
                record.csrf_hash,
                token_digest(self.client.cookies.get(self.config.csrf_cookie)),
            )
            # - Require no stored value.
            self.assertIsNone(record.used_at)
            # - Compare within allowed numeric tolerance.
            self.assertAlmostEqual(
                # - delta=1: Allowed numeric comparison difference.
                (record.expires_at - record.created_at).total_seconds(), 604800, delta=1
            )

    # === Method: test_refresh_rotates_pair_without_extending_absolute_expiry ===
    # Checks this behavior: refresh rotates pair without extending absolute expiry.
    # Input self: Test instance created by unittest.
    def test_refresh_rotates_pair_without_extending_absolute_expiry(self):
        # - Sign in through test helper.
        self.login()
        # - Previously issued access cookie.
        old_access = self.client.cookies.get(self.config.access_cookie)
        # - Previously issued refresh cookie.
        old_refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - Previously issued CSRF cookie.
        old_csrf = self.client.cookies.get(self.config.csrf_cookie)
        self.expire_access()
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        # - Operation output for further checks.
        # - headers: Request or response metadata.
        result = self.client.post("/api/auth/refresh", headers=self.csrf())
        # - Compare actual and expected values.
        self.assertEqual(result.status_code, 200, result.text)
        # - Compare actual and expected values.
        self.assertEqual(result.json()["id"], "1")
        # - Require different actual values.
        self.assertNotEqual(
            old_access, self.client.cookies.get(self.config.access_cookie)
        )
        # - Require different actual values.
        self.assertNotEqual(
            old_refresh, self.client.cookies.get(self.config.refresh_cookie)
        )
        # - Require different actual values.
        self.assertNotEqual(old_csrf, self.client.cookies.get(self.config.csrf_cookie))
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                # - headers: Request or response metadata.
                headers={"Cookie": f"{self.config.access_cookie}={old_access}"},
            ).status_code,
            401,
        )
        # - Open session from session factory.
        with self.sessions() as db:
            # - Collected records for processing.
            records = list(
                # - scalars(): Read scalar query result values.
                # - order_by(): Sort rows by these fields.
                db.scalars(select(RefreshToken).order_by(RefreshToken.created_at))
            )
            # - Compare actual and expected values.
            self.assertEqual(len(records), 2)
            # - Require an existing value.
            self.assertIsNotNone(records[0].used_at)
            # - Require no stored value.
            self.assertIsNone(records[1].used_at)
            # - Compare actual and expected values.
            self.assertEqual(records[0].family_id, records[1].family_id)
            # - Compare actual and expected values.
            self.assertEqual(records[0].expires_at, records[1].expires_at)
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(AuthSession)), 1
            )
        # - Compare actual and expected values.
        self.assertEqual(
            # - headers: Request or response metadata.
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 200
        )

    # === Method: test_replayed_refresh_revokes_entire_family_only ===
    # Checks this behavior: replayed refresh revokes entire family only.
    # Input self: Test instance created by unittest.
    def test_replayed_refresh_revokes_entire_family_only(self):
        # - Sign in through test helper.
        self.login()
        # - Previously issued refresh cookie.
        old_refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - Previously issued CSRF cookie.
        old_csrf = self.client.cookies.get(self.config.csrf_cookie)
        # - Close test client after block.
        with TestClient(
            self.app,
            # - base_url='https://testserver': Test client server address.
            base_url="https://testserver",
            # - headers: Request or response metadata.
            headers={"Origin": "https://testserver"},
        ) as other:
            # - Sign in through test helper.
            self.login(other)
            # - Compare actual and expected values.
            self.assertEqual(
                # - headers: Request or response metadata.
                self.client.post("/api/auth/refresh", headers=self.csrf()).status_code,
                200,
            )
            # - Send request through test client.
            replay = self.client.post(
                "/api/auth/refresh",
                # - headers: Request or response metadata.
                headers={
                    "Cookie": f"{self.config.refresh_cookie}={old_refresh}",
                    "X-CSRF-Token": old_csrf,
                },
            )
            # - Compare actual and expected values.
            self.assertEqual(replay.status_code, 401)
            # - Compare actual and expected values.
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            # - Compare actual and expected values.
            self.assertEqual(
                # - headers: Request or response metadata.
                self.client.post("/api/auth/refresh", headers=self.csrf()).status_code,
                401,
            )
            # - Compare actual and expected values.
            self.assertEqual(other.get("/api/auth/me").status_code, 200)

    # === Method: test_refresh_requires_valid_csrf_and_origin ===
    # Checks this behavior: refresh requires valid CSRF and origin.
    # Input self: Test instance created by unittest.
    def test_refresh_requires_valid_csrf_and_origin(self):
        # - Sign in through test helper.
        self.login()
        # - Saved value before operation.
        original = self.client.cookies.get(self.config.refresh_cookie)
        # - Process each test-defined input case.
        for headers in (
            {},
            {"X-CSRF-Token": "a" * 43},
            # - **mapping: Merge existing dictionary values.
            {**self.csrf(), "Origin": "https://evil.example"},
        ):
            # - Compare actual and expected values.
            self.assertEqual(
                # - headers: Request or response metadata.
                self.client.post("/api/auth/refresh", headers=headers).status_code, 403
            )
        # - Compare actual and expected values.
        self.assertEqual(original, self.client.cookies.get(self.config.refresh_cookie))
        # - Compare actual and expected values.
        self.assertEqual(
            # - headers: Request or response metadata.
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 200
        )

    # === Method: test_refresh_expiry_revokes_access_too ===
    # Checks this behavior: refresh expiry revokes access too.
    # Input self: Test instance created by unittest.
    def test_refresh_expiry_revokes_access_too(self):
        # - Sign in through test helper.
        self.login()
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Session loaded from database.
            # - scalar(): Read one scalar query result.
            stored = db.scalar(select(RefreshToken))
            # - Record creation time.
            stored.created_at = datetime.now(UTC) - timedelta(days=8)
            # - Absolute session expiry time.
            stored.expires_at = datetime.now(UTC) - timedelta(days=1)
        # - Compare actual and expected values.
        self.assertEqual(
            # - headers: Request or response metadata.
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 401
        )
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(RefreshToken)), 0
            )

    # === Method: test_logout_works_after_access_expiry_and_is_idempotent ===
    # Checks this behavior: logout works after access expiry and is idempotent.
    # Input self: Test instance created by unittest.
    def test_logout_works_after_access_expiry_and_is_idempotent(self):
        # - Sign in through test helper.
        self.login()
        self.expire_access()
        # - Compare actual and expected values.
        self.assertEqual(
            # - headers: Request or response metadata.
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )
        # - Compare actual and expected values.
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 204)
        # - Compare actual and expected values.
        self.assertEqual(self.client.post("/api/auth/refresh").status_code, 401)
        # - Require no stored value.
        self.assertIsNone(self.client.cookies.get(self.config.refresh_cookie))
        # - Open session from session factory.
        with self.sessions() as db:
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )
            # - Compare actual and expected values.
            self.assertEqual(
                # - scalar(): Read one scalar query result.
                db.scalar(select(func.count()).select_from(RefreshToken)), 0
            )

    # === Method: test_access_and_refresh_tokens_are_not_interchangeable ===
    # Checks this behavior: access and refresh tokens are not interchangeable.
    # Input self: Test instance created by unittest.
    def test_access_and_refresh_tokens_are_not_interchangeable(self):
        # - Sign in through test helper.
        self.login()
        # - Send request through test client.
        access = self.client.cookies.get(self.config.access_cookie)
        # - Refresh token from session code.
        refresh = self.client.cookies.get(self.config.refresh_cookie)
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                # - headers: Request or response metadata.
                headers={"Cookie": f"{self.config.access_cookie}={refresh}"},
            ).status_code,
            401,
        )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                "/api/auth/refresh",
                # - headers: Request or response metadata.
                # - **mapping: Merge existing dictionary values.
                headers={
                    **self.csrf(),
                    "Cookie": f"{self.config.refresh_cookie}={access}",
                },
            ).status_code,
            401,
        )
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    # === Method: test_credential_changes_revoke_refresh_history ===
    # Checks this behavior: credential changes revoke refresh history.
    # Input self: Test instance created by unittest.
    def test_credential_changes_revoke_refresh_history(self):
        # - Process each test-defined input case.
        for field, value in (
            ("email", "changed@example.com"),
            ("password_hash", "changed-hash"),
            ("role", "staff"),
            ("is_active", False),
        ):
            with self.subTest(field=field):
                # - Sign in through test helper.
                self.login()
                # - Compare actual and expected values.
                self.assertEqual(
                    self.client.post(
                        # - headers: Request or response metadata.
                        "/api/auth/refresh", headers=self.csrf()
                    ).status_code,
                    200,
                )
                # - Commit together; rollback on error.
                with self.sessions.begin() as db:
                    # - Account loaded or being created.
                    user = db.get(User, 1)
                    # - Saved value before operation.
                    # - getattr(): Read attribute using its name.
                    original = getattr(user, field)
                    setattr(user, field, value)
                # - Commit together; rollback on error.
                with self.sessions.begin() as db:
                    setattr(db.get(User, 1), field, original)
                # - Compare actual and expected values.
                self.assertEqual(
                    self.client.post(
                        # - headers: Request or response metadata.
                        "/api/auth/refresh", headers=self.csrf()
                    ).status_code,
                    401,
                )
                # - Open session from session factory.
                with self.sessions() as db:
                    # - Compare actual and expected values.
                    self.assertEqual(
                        # - scalar(): Read one scalar query result.
                        db.scalar(select(func.count()).select_from(RefreshToken)), 0
                    )

    # === Method: test_credential_change_revokes_session ===
    # Checks this behavior: credential change revokes session.
    # Input self: Test instance created by unittest.
    def test_credential_change_revokes_session(self):
        # - Sign in through test helper.
        self.login()
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Normalized account email.
            db.get(User, 1).email = "changed@example.com"
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_inactive_account_is_rejected ===
    # Checks this behavior: inactive account is rejected.
    # Input self: Test instance created by unittest.
    def test_inactive_account_is_rejected(self):
        # - Sign in through test helper.
        self.login()
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Account activation flag.
            db.get(User, 1).is_active = False
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_reactivation_does_not_restore_old_sessions ===
    # Checks this behavior: reactivation does not restore old sessions.
    # Input self: Test instance created by unittest.
    def test_reactivation_does_not_restore_old_sessions(self):
        # - Sign in through test helper.
        self.login()
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Account activation flag.
            db.get(User, 1).is_active = False
        # - Commit together; rollback on error.
        with self.sessions.begin() as db:
            # - Account activation flag.
            db.get(User, 1).is_active = True
        # - Compare actual and expected values.
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    # === Method: test_csrf_token_is_bound_to_its_session ===
    # Checks this behavior: CSRF token is bound to its session.
    # Input self: Test instance created by unittest.
    def test_csrf_token_is_bound_to_its_session(self):
        # - Sign in through test helper.
        self.login()
        # - Close test client after block.
        with TestClient(
            self.app,
            # - base_url='https://testserver': Test client server address.
            base_url="https://testserver",
            # - headers: Request or response metadata.
            headers={"Origin": "https://testserver"},
        ) as other:
            # - Sign in through test helper.
            self.login(other)
            # - Compare actual and expected values.
            self.assertEqual(
                # - headers: Request or response metadata.
                other.post("/api/auth/logout", headers=self.csrf()).status_code, 403
            )
            # - Compare actual and expected values.
            self.assertEqual(
                # - headers: Request or response metadata.
                other.post("/api/auth/logout", headers=self.csrf(other)).status_code,
                204,
            )

    # === Method: test_staff_cannot_use_management_endpoints ===
    # Checks this behavior: staff cannot use management endpoints.
    # Input self: Test instance created by unittest.
    def test_staff_cannot_use_management_endpoints(self):
        # - Sign in through test helper.
        # - email='staff@example.com': Account email address.
        self.login(email="staff@example.com")
        # - Operation output for further checks.
        result = self.client.post(
            # - json: JSON request body.
            # - headers: Request or response metadata.
            "/api/generation/control", json={"action": "stop"}, headers=self.csrf()
        )
        # - Compare actual and expected values.
        self.assertEqual(result.status_code, 403)

    # === Method: test_unimplemented_services_report_501 ===
    # Checks this behavior: unimplemented services report 501.
    # Input self: Test instance created by unittest.
    def test_unimplemented_services_report_501(self):
        # - Sign in through test helper.
        self.login()
        # - Operation output for further checks.
        # - Test exception mapping, not service incompleteness.
        with patch.object(workspace, "get_workspace", side_effect=NotImplementedError("services.workspace.get_workspace")):
            result = self.client.get("/api/workspace")
        # - Compare actual and expected values.
        self.assertEqual(result.status_code, 501)
        # - Require expected item or text.
        self.assertIn("services.workspace.get_workspace", result.json()["detail"])

    # === Method: test_staff_cannot_spoof_request_owner_or_approval ===
    # Checks this behavior: staff cannot spoof request owner or approval.
    # Input self: Test instance created by unittest.
    def test_staff_cannot_spoof_request_owner_or_approval(self):
        # - Sign in through test helper.
        # - email='staff@example.com': Account email address.
        self.login(email="staff@example.com")
        # - Request data or parsed response.
        body = {
            "type": "Dovolená",
            # - from: Inclusive range start date.
            "from": "2027-01-01",
            # - to: Inclusive range end date.
            "to": "2027-01-02",
            # - employeeId: Employee account identifier.
            "employeeId": "1",
            # - status: Current record state.
            "status": "approved",
        }
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                # - json: JSON request body.
                # - headers: Request or response metadata.
                "/api/requests", json=body, headers=self.csrf()
            ).status_code,
            403,
        )
        # - Employee account identifier.
        body["employeeId"] = "2"

        # === Method: service_result ===
        # Checks router-supplied request data and returns a fake service result.
        # Input db: Open session passed by caller.
        # Input data: Validated input from caller or FastAPI.
        # Input actor: Authenticated account from calling router.
        def service_result(db, data, actor):
            # - Compare actual and expected values.
            self.assertEqual(data.employee_id, "2")
            # - Compare actual and expected values.
            self.assertEqual(data.status, "draft")
            # - Return the computed result.
            # - id='1': Record identifier.
            # - **: Pass dictionary as named arguments.
            # - model_dump(): Convert model to Python dictionary.
            return RequestResponse(id="1", **data.model_dump())

        # - Temporarily replace selected method behavior.
        # - side_effect: Replacement behavior for this test.
        with patch.object(requests, "create_request", side_effect=service_result):
            # - Operation output for further checks.
            # - json: JSON request body.
            # - headers: Request or response metadata.
            result = self.client.post("/api/requests", json=body, headers=self.csrf())
        # - Compare actual and expected values.
        self.assertEqual(result.status_code, 201, result.text)
        # - Compare actual and expected values.
        self.assertEqual(result.json()["status"], "draft")

    # === Method: test_staff_workspace_removes_private_fields_and_foreign_records ===
    # Checks this behavior: staff workspace removes private fields and foreign records.
    # Input self: Test instance created by unittest.
    def test_staff_workspace_removes_private_fields_and_foreign_records(self):
        # - Sign in through test helper.
        # - email='staff@example.com': Account email address.
        self.login(email="staff@example.com")
        # - Input or response data.
        data = {
            # - employees: Employee response records.
            "employees": [
                {
                    # - id: Record identifier.
                    "id": "2",
                    # - name: Display name.
                    "name": "Staff",
                    # - email: Account email address.
                    "email": "staff@example.com",
                    # - role: Account permission role.
                    "role": "staff",
                    # - profession: Displayed profession name.
                    "profession": "Doctor",
                    # - professionType: Doctor or nurse category.
                    "professionType": "doctor",
                    # - active: Account activation flag.
                    "active": True,
                    # - qualifications: Employee qualification names.
                    "qualifications": [],
                    # - blockedIds: Blocked colleague identifiers.
                    "blockedIds": ["1"],
                    # - maxHours: Maximum working hours.
                    "maxHours": 60,
                }
            ],
            # - schedules: Schedule response records.
            "schedules": [
                {
                    # - id: Record identifier.
                    "id": "1",
                    # - month: Planning month key.
                    "month": "2027-01",
                    # - name: Display name.
                    "name": "Draft",
                    # - status: Current record state.
                    "status": "draft",
                    "shifts": [],
                }
            ],
            # - requests: Employee planning requests.
            "requests": [
                {
                    # - id: Record identifier.
                    "id": "1",
                    # - employeeId: Employee account identifier.
                    "employeeId": "1",
                    "type": "Dovolená",
                    # - from: Inclusive range start date.
                    "from": "2027-01-01",
                    # - to: Inclusive range end date.
                    "to": "2027-01-01",
                    # - status: Current record state.
                    "status": "draft",
                }
            ],
            # - swaps: Shift exchange offers.
            "swaps": [],
            # - settings: Shared planning configuration.
            "settings": None,
            # - job: Current generation job.
            "job": None,
            # - planning: Selected period and cutoff.
            "planning": {"month": "2027-01", "cutoff": "2026-12-25", "closed": False},
        }
        # - Temporarily replace selected method behavior.
        # - return_value: Replacement method return value.
        with patch.object(workspace, "get_workspace", return_value=data):
            # - Operation output for further checks.
            result = self.client.get("/api/workspace")
        # - Compare actual and expected values.
        self.assertEqual(result.status_code, 200, result.text)
        # - Request data or parsed response.
        body = result.json()
        # - Reject unexpected item or text.
        self.assertNotIn("email", body["employees"][0])
        # - Reject unexpected item or text.
        self.assertNotIn("blockedIds", body["employees"][0])
        # - Reject unexpected item or text.
        self.assertNotIn("maxHours", body["employees"][0])
        # - Compare actual and expected values.
        self.assertEqual(body["requests"], [])
        # - Compare actual and expected values.
        self.assertEqual(body["schedules"], [])

    # === Method: test_validation_does_not_echo_password ===
    # Checks this behavior: validation does not echo password.
    # Input self: Test instance created by unittest.
    def test_validation_does_not_echo_password(self):
        # - Operation output for further checks.
        result = self.client.post(
            # - json: JSON request body.
            "/api/auth/login", json={"email": "invalid", "password": self.password}
        )
        # - Compare actual and expected values.
        self.assertEqual(result.status_code, 422)
        # - Reject unexpected item or text.
        self.assertNotIn(self.password, result.text)

    # === Method: test_referrer_fallback_rejects_malformed_headers ===
    # Checks this behavior: referrer fallback rejects malformed headers.
    # Input self: Test instance created by unittest.
    def test_referrer_fallback_rejects_malformed_headers(self):
        self.client.headers.pop("Origin")
        # - Request data or parsed response.
        body = {"email": "manager@example.com", "password": self.password}
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                # - json: JSON request body.
                # - headers: Request or response metadata.
                "/api/auth/login", json=body, headers={"Referer": "http://["}
            ).status_code,
            403,
        )
        # - Compare actual and expected values.
        self.assertEqual(
            # - json: JSON request body.
            self.client.post("/api/auth/login", json=body).status_code, 403
        )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                # - json: JSON request body.
                json=body,
                # - headers: Request or response metadata.
                headers={"Referer": "https://testserver/docs"},
            ).status_code,
            200,
        )

    # === Method: test_employee_creation_rejects_role_escalation_and_short_passwords ===
    # Checks this behavior: employee creation rejects role escalation and short passwords.
    # Input self: Test instance created by unittest.
    def test_employee_creation_rejects_role_escalation_and_short_passwords(self):
        # - Sign in through test helper.
        self.login()
        # - Request data or parsed response.
        body = {
            # - name: Display name.
            "name": "New Staff",
            # - email: Account email address.
            "email": "new@example.com",
            # - password: Submitted account password.
            "password": "12345678",
            # - profession: Displayed profession name.
            "profession": "Doctor",
            # - professionType: Doctor or nurse category.
            "professionType": "doctor",
        }
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                # - json: JSON request body.
                # - headers: Request or response metadata.
                # - **mapping: Merge existing dictionary values.
                "/api/employees", json={**body, "role": "admin"}, headers=self.csrf()
            ).status_code,
            422,
        )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                "/api/employees",
                # - json: JSON request body.
                # - **mapping: Merge existing dictionary values.
                json={**body, "password": "1234567"},
                # - headers: Request or response metadata.
                headers=self.csrf(),
            ).status_code,
            422,
        )
        # - Compare actual and expected values.
        # - Valid input reaches implemented service.
        with patch.object(employees, "create_employee", return_value=employee_fixture()) as operation:
            response = self.client.post("/api/employees", json=body, headers=self.csrf())
        self.assertEqual(response.status_code, 201)
        operation.assert_called_once()

    # === Method: test_login_throttle ===
    # Checks this behavior: login throttle.
    # Input self: Test instance created by unittest.
    def test_login_throttle(self):
        # - Process each item or condition.
        for _ in range(5):
            # - Compare actual and expected values.
            self.assertEqual(
                self.client.post(
                    "/api/auth/login",
                    # - json: JSON request body.
                    json={"email": "manager@example.com", "password": "wrong"},
                ).status_code,
                401,
            )
        # - Compare actual and expected values.
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                # - json: JSON request body.
                json={"email": "manager@example.com", "password": "wrong"},
            ).status_code,
            429,
        )

    # === Method: test_secure_configuration_and_payload_normalization ===
    # Checks this behavior: secure configuration and payload normalization.
    # Input self: Test instance created by unittest.
    def test_secure_configuration_and_payload_normalization(self):
        # - Close test client after block.
        # - base_url='http://testserver': Test client server address.
        with TestClient(self.app, base_url="http://testserver") as plain:
            # - Compare actual and expected values.
            self.assertEqual(plain.get("/api/auth/me").status_code, 400)
        # - Expect and capture this exception.
        with self.assertRaises(ValueError):
            # - cookie_secure=False: Allow local HTTP cookies.
            # - allowed_origins: Trusted request page origins.
            # - Comma: Single-item tuple, not string.
            # - public.example: Deliberately invalid HTTP-cookie configuration.
            ApiConfig(cookie_secure=False, allowed_origins=("https://public.example",))
        # - Require no stored value.
        self.assertIsNone(EmployeePatch.model_validate({"password": ""}).password)
        # - Application or test configuration.
        config = GenerationStart.model_validate(
            {
                # - month: Planning month key.
                "month": "2027-01",
                # - processes: Requested worker process count.
                "processes": 2,
                # - mode: Processing or generation mode.
                "mode": "LIMIT",
                # - limit: Maximum requested solution count.
                "limit": 3,
                # - timeout: Generation time limit.
                "timeout": 10,
            }
        )
        # - Require no stored value.
        self.assertIsNone(config.timeout)


# - Run only when launched directly.
if __name__ == "__main__":
    # - Run tests when launched directly.
    unittest.main()
