"""HTTP/security regression checks using an isolated in-memory database only."""

import os
import sys
import unittest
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
from main import create_app
from models import AuthSession, Employee, EmployeeQualification, Qualification, User
from schemas import EmployeePatch, GenerationStart, RequestResponse
from security import hash_password, token_digest
from services import requests, workspace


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

        tables = [
            User.__table__,
            Employee.__table__,
            Qualification.__table__,
            EmployeeQualification.__table__,
            AuthSession.__table__,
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

    def test_all_contract_routes_are_registered(self):
        expected = {
            ("post", "/api/auth/login"),
            ("get", "/api/auth/me"),
            ("post", "/api/auth/logout"),
            ("get", "/api/workspace"),
            ("post", "/api/employees"),
            ("patch", "/api/employees/{employee_id}"),
            ("post", "/api/requests"),
            ("patch", "/api/requests/{request_id}"),
            ("post", "/api/requests/{request_id}/decision"),
            ("post", "/api/requests/submit"),
            ("put", "/api/settings"),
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

    def test_expired_session_is_rejected(self):
        self.login()
        with self.sessions.begin() as db:
            stored = db.scalar(select(AuthSession))
            stored.created_at = datetime.now(UTC) - timedelta(hours=2)
            stored.expires_at = datetime.now(UTC) - timedelta(hours=1)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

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
