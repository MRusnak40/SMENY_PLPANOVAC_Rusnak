"""HTTP/security regression checks using an isolated in-memory database only."""

import os
import sys
import unittest
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

os.environ.update(
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from config import ApiConfig
from database import Base, get_db
from dev_login import (
    create_table as create_test_password_table,
    purge as purge_test_passwords,
    test_credentials,
)
from main import create_app
from models import (
    AuthSession,
    Employee,
    EmployeeQualification,
    Qualification,
    RefreshToken,
    User,
)
from schemas import EmployeePatch, GenerationStart, RequestResponse
from security import hash_password, token_digest
from services import requests, workspace
from services import employees, generation, planning, settings as settings_service
from fixtures import (
    employee as employee_fixture,
    settings as settings_fixture,
    workspace as workspace_fixture,
)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = "Example-password-8"
        cls.password_hash = hash_password(cls.password)

    def setUp(self):
        self.engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )

        @event.listens_for(self.engine, "connect")
        def sqlite_functions(connection, record):
            connection.create_function("btrim", 1, lambda value: value.strip())
            connection.execute("PRAGMA foreign_keys = ON")

        tables = [
            User.__table__,
            Employee.__table__,
            Qualification.__table__,
            EmployeeQualification.__table__,
            AuthSession.__table__,
            RefreshToken.__table__,
        ]
        Base.metadata.create_all(self.engine, tables=tables)
        self.sessions = sessionmaker(self.engine)
        with self.sessions.begin() as db:
            db.add_all(
                [
                    User(
                        id=1,
                        email="manager@example.com",
                        full_name="Manager",
                        password_hash=self.password_hash,
                        role="manager",
                        is_active=True,
                    ),
                    User(
                        id=2,
                        email="staff@example.com",
                        full_name="Staff",
                        password_hash=self.password_hash,
                        role="staff",
                        is_active=True,
                    ),
                ]
            )
            db.flush()
            db.add(Employee(user_id=2, profession="Doctor", profession_type="doctor"))
        self.config = ApiConfig(
            cookie_secure=True, allowed_origins=("https://testserver",)
        )
        self.app = create_app(self.config)

        def test_db():
            with self.sessions() as db:
                yield db

        self.app.dependency_overrides[get_db] = test_db
        self.client = TestClient(
            self.app,
            base_url="https://testserver",
            headers={"Origin": "https://testserver"},
        )

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def login(self, client=None, email="manager@example.com"):
        client = client or self.client
        response = client.post(
            "/api/auth/login", json={"email": email, "password": self.password}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response

    def csrf(self, client=None):
        client = client or self.client
        return {"X-CSRF-Token": client.cookies.get(self.config.csrf_cookie)}

    def test_account_picker_is_disabled_by_default(self):
        response = self.client.get("/api/auth/accounts")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"enabled": False, "accounts": []})

    def test_https_test_picker_can_be_explicitly_enabled(self):
        config = ApiConfig(
            dev_account_picker=True, allowed_origins=("https://testserver",)
        )
        self.assertTrue(config.cookie_secure)

    def picker_client(self):
        create_test_password_table(self.engine)
        app = create_app(
            ApiConfig(
                cookie_secure=False,
                dev_account_picker=True,
                allowed_origins=("http://localhost",),
            )
        )
        app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        return TestClient(
            app, base_url="http://localhost", headers={"Origin": "http://localhost"}
        )

    def test_local_account_picker_returns_metadata_without_authenticating(self):
        create_test_password_table(self.engine)
        app = create_app(
            ApiConfig(
                cookie_secure=False,
                dev_account_picker=True,
                allowed_origins=("http://localhost",),
            )
        )
        app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        with TestClient(app, base_url="http://localhost") as client:
            self.assertEqual(client.get("/api/auth/accounts").status_code, 403)
            self.assertEqual(
                client.get(
                    "/api/auth/accounts", headers={"Origin": "http://evil.example"}
                ).status_code,
                403,
            )
            response = client.get(
                "/api/auth/accounts", headers={"Referer": "http://localhost/"}
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(
                response.json(),
                {
                    "enabled": True,
                    "accounts": [
                        {
                            "id": "1",
                            "name": "Manager",
                            "email": "manager@example.com",
                            "role": "admin",
                            "active": True,
                            "password": None,
                        },
                        {
                            "id": "2",
                            "name": "Staff",
                            "email": "staff@example.com",
                            "role": "staff",
                            "active": True,
                            "password": None,
                        },
                    ],
                },
            )
            self.assertNotIn("set-cookie", response.headers)
            self.assertEqual(client.get("/api/auth/me").status_code, 401)

    def test_test_password_can_be_saved_without_creating_a_session(self):
        with self.picker_client() as client:
            data = {"email": "manager@example.com", "password": self.password}
            response = client.post("/api/auth/accounts/password", json=data)
            self.assertEqual(response.status_code, 204)
            self.assertNotIn("set-cookie", response.headers)
            self.assertEqual(client.get("/api/auth/me").status_code, 401)
            accounts = client.get("/api/auth/accounts")
            self.assertEqual(accounts.headers["Cache-Control"], "no-store")
            self.assertEqual(accounts.json()["accounts"][0]["password"], self.password)
            client.post("/api/auth/accounts/password", json=data)
            with self.sessions() as db:
                self.assertEqual(db.get(User, 1).password_hash, self.password_hash)
                self.assertEqual(
                    db.scalar(select(func.count()).select_from(test_credentials)), 1
                )

    def test_test_password_rejects_incorrect_passwords_and_untrusted_origins(self):
        with self.picker_client() as client:
            wrong = client.post(
                "/api/auth/accounts/password",
                json={"email": "manager@example.com", "password": "incorrect-password"},
            )
            self.assertEqual(wrong.status_code, 401)
            blocked = client.post(
                "/api/auth/accounts/password",
                json={"email": "manager@example.com", "password": self.password},
                headers={"Origin": "http://evil.example"},
            )
            self.assertEqual(blocked.status_code, 403)
            with self.sessions() as db:
                self.assertEqual(
                    db.scalar(select(func.count()).select_from(test_credentials)), 0
                )

    def test_test_mode_login_captures_password_but_normal_login_does_not(self):
        with self.picker_client() as client:
            self.login(client)
            self.assertEqual(
                client.get("/api/auth/accounts").json()["accounts"][0]["password"],
                self.password,
            )
        with self.sessions.begin() as db:
            db.execute(test_credentials.delete())
        self.login()
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(func.count()).select_from(test_credentials)), 0
            )
        self.assertEqual(
            self.client.post(
                "/api/auth/accounts/password",
                json={"email": "manager@example.com", "password": self.password},
            ).status_code,
            404,
        )

    def test_changed_password_stops_offering_an_outdated_test_copy(self):
        with self.picker_client() as client:
            client.post(
                "/api/auth/accounts/password",
                json={"email": "manager@example.com", "password": self.password},
            )
            with self.sessions.begin() as db:
                db.get(User, 1).password_hash = hash_password("New-example-password-8")
            self.assertIsNone(
                client.get("/api/auth/accounts").json()["accounts"][0]["password"]
            )

    def test_purging_test_passwords_preserves_normal_accounts_and_login(self):
        with self.picker_client() as client:
            client.post(
                "/api/auth/accounts/password",
                json={"email": "manager@example.com", "password": self.password},
            )
        purge_test_passwords(self.engine)
        purge_test_passwords(self.engine)
        self.assertEqual(
            self.client.get("/api/auth/accounts").json(),
            {"enabled": False, "accounts": []},
        )
        self.login()
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        with self.sessions() as db:
            self.assertEqual(db.get(User, 1).password_hash, self.password_hash)
            self.assertEqual(db.scalar(select(func.count()).select_from(User)), 2)

    def test_all_contract_routes_are_registered(self):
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
        actual = {
            (method, path)
            for path, methods in self.app.openapi()["paths"].items()
            for method in methods
        }
        self.assertTrue(expected <= actual)

    def test_anonymous_requests_require_authentication(self):
        self.assertEqual(self.client.get("/api/workspace").status_code, 401)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_logs_shell_is_available_without_exposing_log_data(self):
        page = self.client.get("/logs")
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="login-form"', page.text)
        self.assertIn('id="output"', page.text)
        self.assertEqual(page.headers["cache-control"], "no-store")
        self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
        for path, mime in (
            ("/logs/assets/app.mjs", "text/javascript"),
            ("/logs/assets/style.css", "text/css"),
        ):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn(mime, response.headers["content-type"])

    def test_log_data_requires_management_and_honors_session_expiry(self):
        self.assertEqual(self.client.get("/api/logs").status_code, 401)
        self.login(email="staff@example.com")
        self.assertEqual(self.client.get("/api/logs").status_code, 403)
        self.login()
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {"LOG_DIR": directory}),
        ):
            path = Path(directory) / "backend-42.log"
            path.write_text("2027-01-01 10:00:00,000 INFO: First\n", encoding="utf-8")
            result = self.client.get("/api/logs")
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.headers["cache-control"], "no-store")
            self.assertIn("First", result.json()["entries"][0]["text"])
            with path.open("a", encoding="utf-8") as stream:
                stream.write("2027-01-01 10:00:01,000 INFO: New line\n")
            self.assertEqual(len(self.client.get("/api/logs").json()["entries"]), 2)
            self.expire_access()
            self.assertEqual(self.client.get("/api/logs").status_code, 401)

    def test_log_limit_and_https_are_enforced(self):
        self.login()
        for limit in (0, 501, "bad"):
            self.assertEqual(
                self.client.get("/api/logs", params={"limit": limit}).status_code, 422
            )
        with TestClient(self.app, base_url="http://testserver") as plain:
            self.assertEqual(plain.get("/logs").status_code, 400)

    def test_log_directory_errors_do_not_expose_internal_paths(self):
        self.login()
        with patch(
            "routers.logs.read_log_tail", side_effect=PermissionError("private/path")
        ):
            response = self.client.get("/api/logs")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private/path", response.text)

    def test_staff_is_denied_every_management_write(self):
        self.login(email="staff@example.com")
        cases = [
            (
                "POST",
                "/api/employees",
                {
                    "name": "Test",
                    "email": "new@example.com",
                    "password": "12345678",
                    "profession": "Doctor",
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
        for method, path, body in cases:
            with self.subTest(path=path):
                result = self.client.request(
                    method, path, json=body, headers=self.csrf()
                )
                self.assertEqual(result.status_code, 403, result.text)

    def test_manager_cannot_execute_staff_swap_actions(self):
        self.login()
        for method, path, body in [
            ("GET", "/api/shifts/1/swap-candidates", None),
            (
                "POST",
                "/api/swaps",
                {
                    "offeredShiftId": "1",
                    "candidates": [{"employeeId": "2", "shiftId": "3"}],
                },
            ),
            ("POST", "/api/swaps/1/respond", {"action": "accept"}),
            ("POST", "/api/requests/submit", None),
        ]:
            with self.subTest(path=path):
                self.assertEqual(
                    self.client.request(
                        method, path, json=body, headers=self.csrf()
                    ).status_code,
                    403,
                )

    def test_manager_employee_write_delegates_and_filters_response(self):
        self.login()
        body = {
            "name": "Test",
            "email": "new@example.com",
            "password": "12345678",
            "profession": "Doctor",
            "professionType": "doctor",
        }
        with patch.object(
            employees,
            "create_employee",
            return_value={**employee_fixture(), "password_hash": "must-not-leak"},
        ) as operation:
            response = self.client.post(
                "/api/employees", json=body, headers=self.csrf()
            )
        self.assertEqual(response.status_code, 201, response.text)
        self.assertNotIn("password", response.text)
        self.assertEqual(
            operation.call_args.args[1].password.get_secret_value(), "12345678"
        )
        self.assertEqual(operation.call_args.args[2].id, 1)

    def test_employee_patch_keeps_new_rules_and_omitted_fields(self):
        self.login()
        with patch.object(
            employees, "update_employee", return_value=employee_fixture()
        ) as operation:
            response = self.client.patch(
                "/api/employees/2",
                json={"limitRules": [{"scope": "week", "minDay": 2}], "active": False},
                headers=self.csrf(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        change = operation.call_args.args[2]
        self.assertEqual(change.limit_rules[0].min_day, 2)
        self.assertNotIn("password", change.model_fields_set)

    def test_settings_and_period_selection_delegate_validated_configuration(self):
        self.login()
        with patch.object(settings_service, "save_settings") as save:
            response = self.client.put(
                "/api/settings", json=settings_fixture(), headers=self.csrf()
            )
        self.assertEqual(response.status_code, 204, response.text)
        self.assertEqual(save.call_args.args[1].cutoff_days, 7)
        with patch.object(
            planning,
            "select_period",
            return_value={
                "month": "2027-02",
                "from": "2027-02-03",
                "to": "2027-03-02",
                "cutoff": "2027-01-27",
                "closed": False,
            },
        ) as select_period:
            response = self.client.put(
                "/api/planning",
                json={"month": "2027-02", "from": "2027-02-03", "to": "2027-03-02"},
                headers=self.csrf(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            select_period.call_args.args[1].to_date.isoformat(), "2027-03-02"
        )

    def test_generation_modes_reach_service_without_unused_values(self):
        self.login()
        for mode, extra in (
            ("UNLIMITED", {}),
            ("LIMIT", {"limit": 1}),
            ("TIMEOUT", {"timeout": 1}),
        ):
            with self.subTest(mode=mode):
                job = dict(
                    id="1",
                    month="2027-02",
                    mode=mode,
                    processes=2,
                    status="running",
                    found=0,
                    target=extra.get("limit"),
                    stale=False,
                    workers=[],
                )
                with patch.object(
                    generation, "start_generation", return_value=job
                ) as start:
                    response = self.client.post(
                        "/api/generation",
                        json={
                            "month": "2027-02",
                            "processes": 2,
                            "mode": mode,
                            **extra,
                        },
                        headers=self.csrf(),
                    )
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(start.call_args.args[1].mode, mode)
                self.assertEqual(start.call_args.args[1].processes, 2)

    def test_all_run_controls_delegate_without_implicit_restart(self):
        self.login()
        for action in ("pause", "resume", "stop"):
            with (
                self.subTest(action=action),
                patch.object(generation, "control_generation") as control,
            ):
                response = self.client.post(
                    "/api/generation/control",
                    json={"action": action},
                    headers=self.csrf(),
                )
                self.assertEqual(response.status_code, 204, response.text)
                self.assertEqual(control.call_args.args[1].action, action)

    def test_manager_workspace_exposes_only_completed_swaps(self):
        self.login()
        data = workspace_fixture()
        data["swaps"] = [
            dict(
                id=str(i),
                senderId="2",
                recipientIds=["3"],
                offeredShiftId="1",
                targetShiftIds=["2"],
                status=status,
            )
            for i, status in enumerate(("pending", "accepted", "rejected"), 1)
        ]
        with patch.object(workspace, "get_workspace", return_value=data):
            response = self.client.get("/api/workspace")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([s["status"] for s in response.json()["swaps"]], ["accepted"])

    def test_private_advanced_rules_never_reach_staff(self):
        self.login(email="staff@example.com")
        data = workspace_fixture()
        data["employees"][0].update(
            limitRules=[dict(scope="week", minDay=2)],
            cooperationRules=[dict(relationType="required", colleagueIds=["3"])],
        )
        with patch.object(workspace, "get_workspace", return_value=data):
            response = self.client.get("/api/workspace")
        self.assertEqual(response.status_code, 200, response.text)
        for key in ("email", "limitRules", "cooperationRules", "blockedIds"):
            self.assertNotIn(key, response.json()["employees"][0])
        self.assertIsNone(response.json()["settings"])

    def test_login_stores_only_digests_and_secure_cookies(self):
        response = self.login()
        token = self.client.cookies.get(self.config.session_cookie)
        csrf = self.client.cookies.get(self.config.csrf_cookie)
        cookies = response.headers.get_list("set-cookie")
        auth_cookie = next(
            value
            for value in cookies
            if value.startswith(self.config.session_cookie + "=")
        )
        self.assertIn("HttpOnly", auth_cookie)
        self.assertIn("Secure", auth_cookie)
        self.assertIn("SameSite=strict", auth_cookie)
        self.assertIn("Path=/", auth_cookie)
        self.assertNotIn("Domain=", auth_cookie)
        self.assertEqual(len(token), 43)
        self.assertNotIn(token, response.text)
        self.assertNotIn("password", response.text)
        self.assertEqual(response.json()["role"], "admin")
        with self.sessions() as db:
            stored = db.scalar(select(AuthSession))
            self.assertEqual(stored.token_hash, token_digest(token))
            self.assertEqual(stored.csrf_hash, token_digest(csrf))
            self.assertNotEqual(stored.token_hash, token)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_invalid_credentials_do_not_create_sessions(self):
        for email in ("manager@example.com", "missing@example.com"):
            result = self.client.post(
                "/api/auth/login", json={"email": email, "password": "wrong-password"}
            )
            self.assertEqual(result.status_code, 401)
            self.assertEqual(result.json()["detail"], "Neplatný e-mail nebo heslo.")
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )

    def test_bad_relogin_keeps_the_existing_valid_session(self):
        self.login()
        response = self.client.post(
            "/api/auth/login",
            json={"email": "manager@example.com", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_csrf_origin_and_token_are_required(self):
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                headers={"Origin": "https://evil.example"},
                json={"email": "manager@example.com", "password": self.password},
            ).status_code,
            403,
        )
        self.login()
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/auth/logout", headers={"X-CSRF-Token": "a" * 43}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/logout", headers={**self.csrf(), "Origin": "null"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )

    def test_logout_revokes_replayed_cookie(self):
        self.login()
        token = self.client.cookies.get(self.config.session_cookie)
        self.assertEqual(
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                headers={"Cookie": f"{self.config.session_cookie}={token}"},
            ).status_code,
            401,
        )
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )

    def test_login_rotates_existing_session(self):
        self.login()
        old = self.client.cookies.get(self.config.session_cookie)
        self.login()
        self.assertNotEqual(old, self.client.cookies.get(self.config.session_cookie))
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                headers={"Cookie": f"{self.config.session_cookie}={old}"},
            ).status_code,
            401,
        )
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_expired_session_is_rejected(self):
        self.login()
        with self.sessions.begin() as db:
            stored = db.scalar(select(AuthSession))
            stored.created_at = datetime.now(UTC) - timedelta(hours=2)
            stored.expires_at = datetime.now(UTC) - timedelta(hours=1)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def expire_access(self):
        token = self.client.cookies.get(self.config.access_cookie)
        with self.sessions.begin() as db:
            record = db.get(AuthSession, token_digest(token))
            record.created_at = datetime.now(UTC) - timedelta(minutes=10)
            record.expires_at = datetime.now(UTC) - timedelta(minutes=5)

    def test_refresh_cookie_scope_and_digest_storage(self):
        response = self.login()
        refresh = self.client.cookies.get(self.config.refresh_cookie)
        cookies = response.headers.get_list("set-cookie")
        cookie = next(
            v for v in cookies if v.startswith(self.config.refresh_cookie + "=")
        )
        self.assertIn("HttpOnly", cookie)
        self.assertIn("Secure", cookie)
        self.assertIn("SameSite=strict", cookie)
        self.assertIn("Path=/api/auth", cookie)
        access_cookie = next(
            v for v in cookies if v.startswith(self.config.access_cookie + "=")
        )
        self.assertIn("Max-Age=300", access_cookie)
        self.assertNotIn(refresh, response.text)
        with self.sessions() as db:
            record = db.get(RefreshToken, token_digest(refresh))
            self.assertIsNotNone(record)
            self.assertEqual(
                record.access_token_hash,
                token_digest(self.client.cookies.get(self.config.access_cookie)),
            )
            self.assertEqual(
                record.csrf_hash,
                token_digest(self.client.cookies.get(self.config.csrf_cookie)),
            )
            self.assertIsNone(record.used_at)
            self.assertAlmostEqual(
                (record.expires_at - record.created_at).total_seconds(), 604800, delta=1
            )

    def test_refresh_rotates_pair_without_extending_absolute_expiry(self):
        self.login()
        old_access = self.client.cookies.get(self.config.access_cookie)
        old_refresh = self.client.cookies.get(self.config.refresh_cookie)
        old_csrf = self.client.cookies.get(self.config.csrf_cookie)
        self.expire_access()
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        result = self.client.post("/api/auth/refresh", headers=self.csrf())
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["id"], "1")
        self.assertNotEqual(
            old_access, self.client.cookies.get(self.config.access_cookie)
        )
        self.assertNotEqual(
            old_refresh, self.client.cookies.get(self.config.refresh_cookie)
        )
        self.assertNotEqual(old_csrf, self.client.cookies.get(self.config.csrf_cookie))
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                headers={"Cookie": f"{self.config.access_cookie}={old_access}"},
            ).status_code,
            401,
        )
        with self.sessions() as db:
            records = list(
                db.scalars(select(RefreshToken).order_by(RefreshToken.created_at))
            )
            self.assertEqual(len(records), 2)
            self.assertIsNotNone(records[0].used_at)
            self.assertIsNone(records[1].used_at)
            self.assertEqual(records[0].family_id, records[1].family_id)
            self.assertEqual(records[0].expires_at, records[1].expires_at)
            self.assertEqual(
                db.scalar(select(func.count()).select_from(AuthSession)), 1
            )
        self.assertEqual(
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 200
        )

    def test_replayed_refresh_revokes_entire_family_only(self):
        self.login()
        old_refresh = self.client.cookies.get(self.config.refresh_cookie)
        old_csrf = self.client.cookies.get(self.config.csrf_cookie)
        with TestClient(
            self.app,
            base_url="https://testserver",
            headers={"Origin": "https://testserver"},
        ) as other:
            self.login(other)
            self.assertEqual(
                self.client.post("/api/auth/refresh", headers=self.csrf()).status_code,
                200,
            )
            replay = self.client.post(
                "/api/auth/refresh",
                headers={
                    "Cookie": f"{self.config.refresh_cookie}={old_refresh}",
                    "X-CSRF-Token": old_csrf,
                },
            )
            self.assertEqual(replay.status_code, 401)
            self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
            self.assertEqual(
                self.client.post("/api/auth/refresh", headers=self.csrf()).status_code,
                401,
            )
            self.assertEqual(other.get("/api/auth/me").status_code, 200)

    def test_refresh_requires_valid_csrf_and_origin(self):
        self.login()
        original = self.client.cookies.get(self.config.refresh_cookie)
        for headers in (
            {},
            {"X-CSRF-Token": "a" * 43},
            {**self.csrf(), "Origin": "https://evil.example"},
        ):
            self.assertEqual(
                self.client.post("/api/auth/refresh", headers=headers).status_code, 403
            )
        self.assertEqual(original, self.client.cookies.get(self.config.refresh_cookie))
        self.assertEqual(
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 200
        )

    def test_refresh_expiry_revokes_access_too(self):
        self.login()
        with self.sessions.begin() as db:
            stored = db.scalar(select(RefreshToken))
            stored.created_at = datetime.now(UTC) - timedelta(days=8)
            stored.expires_at = datetime.now(UTC) - timedelta(days=1)
        self.assertEqual(
            self.client.post("/api/auth/refresh", headers=self.csrf()).status_code, 401
        )
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )
            self.assertEqual(
                db.scalar(select(func.count()).select_from(RefreshToken)), 0
            )

    def test_logout_works_after_access_expiry_and_is_idempotent(self):
        self.login()
        self.expire_access()
        self.assertEqual(
            self.client.post("/api/auth/logout", headers=self.csrf()).status_code, 204
        )
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 204)
        self.assertEqual(self.client.post("/api/auth/refresh").status_code, 401)
        self.assertIsNone(self.client.cookies.get(self.config.refresh_cookie))
        with self.sessions() as db:
            self.assertEqual(
                db.scalar(select(func.count()).select_from(AuthSession)), 0
            )
            self.assertEqual(
                db.scalar(select(func.count()).select_from(RefreshToken)), 0
            )

    def test_access_and_refresh_tokens_are_not_interchangeable(self):
        self.login()
        access = self.client.cookies.get(self.config.access_cookie)
        refresh = self.client.cookies.get(self.config.refresh_cookie)
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                headers={"Cookie": f"{self.config.access_cookie}={refresh}"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/refresh",
                headers={
                    **self.csrf(),
                    "Cookie": f"{self.config.refresh_cookie}={access}",
                },
            ).status_code,
            401,
        )
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_credential_changes_revoke_refresh_history(self):
        for field, value in (
            ("email", "changed@example.com"),
            ("password_hash", "changed-hash"),
            ("role", "staff"),
            ("is_active", False),
        ):
            with self.subTest(field=field):
                self.login()
                self.assertEqual(
                    self.client.post(
                        "/api/auth/refresh", headers=self.csrf()
                    ).status_code,
                    200,
                )
                with self.sessions.begin() as db:
                    user = db.get(User, 1)
                    original = getattr(user, field)
                    setattr(user, field, value)
                with self.sessions.begin() as db:
                    setattr(db.get(User, 1), field, original)
                self.assertEqual(
                    self.client.post(
                        "/api/auth/refresh", headers=self.csrf()
                    ).status_code,
                    401,
                )
                with self.sessions() as db:
                    self.assertEqual(
                        db.scalar(select(func.count()).select_from(RefreshToken)), 0
                    )

    def test_credential_change_revokes_session(self):
        self.login()
        with self.sessions.begin() as db:
            db.get(User, 1).email = "changed@example.com"
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_inactive_account_is_rejected(self):
        self.login()
        with self.sessions.begin() as db:
            db.get(User, 1).is_active = False
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_reactivation_does_not_restore_old_sessions(self):
        self.login()
        with self.sessions.begin() as db:
            db.get(User, 1).is_active = False
        with self.sessions.begin() as db:
            db.get(User, 1).is_active = True
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_csrf_token_is_bound_to_its_session(self):
        self.login()
        with TestClient(
            self.app,
            base_url="https://testserver",
            headers={"Origin": "https://testserver"},
        ) as other:
            self.login(other)
            self.assertEqual(
                other.post("/api/auth/logout", headers=self.csrf()).status_code, 403
            )
            self.assertEqual(
                other.post("/api/auth/logout", headers=self.csrf(other)).status_code,
                204,
            )

    def test_staff_cannot_use_management_endpoints(self):
        self.login(email="staff@example.com")
        result = self.client.post(
            "/api/generation/control", json={"action": "stop"}, headers=self.csrf()
        )
        self.assertEqual(result.status_code, 403)

    def test_unimplemented_services_report_501(self):
        self.login()
        result = self.client.get("/api/workspace")
        self.assertEqual(result.status_code, 501)
        self.assertIn("services.workspace.get_workspace", result.json()["detail"])

    def test_staff_cannot_spoof_request_owner_or_approval(self):
        self.login(email="staff@example.com")
        body = {
            "type": "Dovolená",
            "from": "2027-01-01",
            "to": "2027-01-02",
            "employeeId": "1",
            "status": "approved",
        }
        self.assertEqual(
            self.client.post(
                "/api/requests", json=body, headers=self.csrf()
            ).status_code,
            403,
        )
        body["employeeId"] = "2"

        def service_result(db, data, actor):
            self.assertEqual(data.employee_id, "2")
            self.assertEqual(data.status, "draft")
            return RequestResponse(id="1", **data.model_dump())

        with patch.object(requests, "create_request", side_effect=service_result):
            result = self.client.post("/api/requests", json=body, headers=self.csrf())
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(result.json()["status"], "draft")

    def test_staff_workspace_removes_private_fields_and_foreign_records(self):
        self.login(email="staff@example.com")
        data = {
            "employees": [
                {
                    "id": "2",
                    "name": "Staff",
                    "email": "staff@example.com",
                    "role": "staff",
                    "profession": "Doctor",
                    "professionType": "doctor",
                    "active": True,
                    "qualifications": [],
                    "blockedIds": ["1"],
                    "maxHours": 60,
                }
            ],
            "schedules": [
                {
                    "id": "1",
                    "month": "2027-01",
                    "name": "Draft",
                    "status": "draft",
                    "shifts": [],
                }
            ],
            "requests": [
                {
                    "id": "1",
                    "employeeId": "1",
                    "type": "Dovolená",
                    "from": "2027-01-01",
                    "to": "2027-01-01",
                    "status": "draft",
                }
            ],
            "swaps": [],
            "settings": None,
            "job": None,
            "planning": {"month": "2027-01", "cutoff": "2026-12-25", "closed": False},
        }
        with patch.object(workspace, "get_workspace", return_value=data):
            result = self.client.get("/api/workspace")
        self.assertEqual(result.status_code, 200, result.text)
        body = result.json()
        self.assertNotIn("email", body["employees"][0])
        self.assertNotIn("blockedIds", body["employees"][0])
        self.assertNotIn("maxHours", body["employees"][0])
        self.assertEqual(body["requests"], [])
        self.assertEqual(body["schedules"], [])

    def test_validation_does_not_echo_password(self):
        result = self.client.post(
            "/api/auth/login", json={"email": "invalid", "password": self.password}
        )
        self.assertEqual(result.status_code, 422)
        self.assertNotIn(self.password, result.text)

    def test_referrer_fallback_rejects_malformed_headers(self):
        self.client.headers.pop("Origin")
        body = {"email": "manager@example.com", "password": self.password}
        self.assertEqual(
            self.client.post(
                "/api/auth/login", json=body, headers={"Referer": "http://["}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/auth/login", json=body).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json=body,
                headers={"Referer": "https://testserver/docs"},
            ).status_code,
            200,
        )

    def test_employee_creation_rejects_role_escalation_and_short_passwords(self):
        self.login()
        body = {
            "name": "New Staff",
            "email": "new@example.com",
            "password": "12345678",
            "profession": "Doctor",
            "professionType": "doctor",
        }
        self.assertEqual(
            self.client.post(
                "/api/employees", json={**body, "role": "admin"}, headers=self.csrf()
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/employees",
                json={**body, "password": "1234567"},
                headers=self.csrf(),
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/employees", json=body, headers=self.csrf()
            ).status_code,
            501,
        )

    def test_login_throttle(self):
        for _ in range(5):
            self.assertEqual(
                self.client.post(
                    "/api/auth/login",
                    json={"email": "manager@example.com", "password": "wrong"},
                ).status_code,
                401,
            )
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"email": "manager@example.com", "password": "wrong"},
            ).status_code,
            429,
        )

    def test_secure_configuration_and_payload_normalization(self):
        with TestClient(self.app, base_url="http://testserver") as plain:
            self.assertEqual(plain.get("/api/auth/me").status_code, 400)
        with self.assertRaises(ValueError):
            ApiConfig(cookie_secure=False, allowed_origins=("https://public.example",))
        self.assertIsNone(EmployeePatch.model_validate({"password": ""}).password)
        config = GenerationStart.model_validate(
            {
                "month": "2027-01",
                "processes": 2,
                "mode": "LIMIT",
                "limit": 3,
                "timeout": 10,
            }
        )
        self.assertIsNone(config.timeout)


if __name__ == "__main__":
    unittest.main()
