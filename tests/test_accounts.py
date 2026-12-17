"""Run authenticated requests against disposable stores."""

import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from roadguardian import accounts, web


def signed_client(test):
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    mock = patch.object(accounts, "STORE", Path(tmp.name) / "accounts.sqlite3")
    mock.start()
    test.addCleanup(mock.stop)
    test.credentials = {"name": "tester", "password": secrets.token_urlsafe(18)}
    accounts.create(accounts.NewUser(**test.credentials, role="admin"), first=True)
    client = TestClient(web.app, base_url="http://localhost:3000")
    test.assertEqual(client.post("/api/auth/login", json=test.credentials).status_code, 200)
    return client


class Accounts(unittest.TestCase):
    def setUp(self):
        self.admin = signed_client(self)
        self.addCleanup(self.admin.close)
        self.client = TestClient(web.app, base_url="http://localhost:3000")
        self.addCleanup(self.client.close)
        self.operator = {"name": "traffic", "password": secrets.token_urlsafe(18)}

    def test_no_password_echo(self):
        response = self.client.post(
            "/api/auth/login", json={"name": "tester", "password": "short-test"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("short-test", response.text)

    def test_anonymous_and_logout(self):
        for path in [
            "clips",
            "clips/a.mp4/video",
            "review",
            "safety/history",
            "admin/settings",
            "job",
            "cameras",
        ]:
            self.assertEqual(self.client.get("/api/" + path).status_code, 401)
        self.assertEqual(
            self.client.post("/api/import?name=x.mp4", content=b"test").status_code, 401
        )
        token = self.admin.cookies[accounts.COOKIE]
        self.admin.post("/api/auth/logout")
        self.client.cookies.set(accounts.COOKIE, token)
        self.assertEqual(self.client.get("/api/clips").status_code, 401)

    def test_permissions_and_revocation(self):
        self.assertEqual(self.admin.post("/api/admin/users", json=self.operator).status_code, 201)
        response = self.client.post("/api/auth/login", json=self.operator)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        self.assertEqual(self.client.get("/api/job").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/users").status_code, 403)
        self.assertEqual(
            self.client.put(
                "/api/admin/settings", json={"hours": 3, "preview_days": 0}
            ).status_code,
            403,
        )
        self.assertEqual(self.admin.put("/api/admin/users/tester?active=false").status_code, 409)
        self.admin.put("/api/admin/users/traffic?active=false")
        self.assertEqual(self.client.get("/api/job").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json=self.operator).status_code, 401)

    def test_hash_lockout_and_expiry(self):
        self.assertNotIn(self.credentials["password"].encode(), accounts.STORE.read_bytes())
        with accounts.store() as db:
            db.execute("UPDATE sessions SET expires=0")
        self.assertEqual(self.admin.get("/api/job").status_code, 401)
        for _ in range(5):
            self.assertEqual(
                self.client.post(
                    "/api/auth/login", json={**self.operator, "name": "tester"}
                ).status_code,
                401,
            )
        self.assertEqual(
            self.client.post("/api/auth/login", json=self.credentials).status_code, 429
        )

    def test_settings_and_cameras(self):
        settings = {"hours": 2, "preview_days": 30}
        self.assertEqual(self.admin.put("/api/admin/settings", json=settings).json(), settings)
        self.assertEqual(accounts.policy(), settings)
        with patch.object(web, "FOOTAGE", accounts.STORE.parent):
            (web.FOOTAGE / "demo.mp4").touch()
            data = {"camera": "Gate 1", "conditions": "rain"}
            self.assertEqual(
                self.admin.put("/api/admin/cameras/demo.mp4", json=data).status_code, 200
            )
            self.assertEqual(self.admin.get("/api/cameras").json()["demo.mp4"]["camera"], "Gate 1")
