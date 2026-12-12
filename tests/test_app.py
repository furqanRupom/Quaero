"""Smoke tests for the Flask app, accounts, and SQLite history."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory(prefix="quaero-tests-")
os.environ["QUAERO_DATA_DIR"] = _TMP.name
os.environ["QUAERO_DB_PATH"] = str(Path(_TMP.name) / "quaero.db")
os.environ["QUAERO_LOG_LEVEL"] = "ERROR"

from app import create_app  # noqa: E402
from routes import auth as auth_routes  # noqa: E402
from services import config_service, database  # noqa: E402


def sample_run(run_id: str = "test-run") -> dict:
    return {
        "version": 1,
        "run": {
            "id": run_id,
            "started_at": "2026-12-12T10:00:00+00:00",
            "finished_at": "2026-12-12T10:01:00+00:00",
            "duration_seconds": 60.0,
            "profile": {
                "role_title": "Frontend Developer",
                "proficiency_level": "Junior",
                "work_preferences": ["remote"],
                "locations": ["Worldwide"],
                "target_titles": ["Frontend Developer"],
                "target_skills": ["React", "TypeScript"],
                "target_job_types": ["full-time"],
                "skill_count": 2,
            },
        },
        "jobs": [
            {
                "id": "job-1",
                "title": "Frontend Developer",
                "company": "Example",
                "location": "Remote",
                "job_type": "full-time",
                "work_mode": "remote",
                "url": "https://example.test/job-1",
                "source": "LinkedIn",
                "source_group": "LinkedIn",
                "posted_date": "2026-12-11",
                "match_score": 91,
                "matched_skills": ["React"],
                "match_summary": "Strong match.",
                "score_breakdown": {"skills_pct": 100},
            }
        ],
        "stats": {
            "raw_jobs": 1,
            "unique_jobs": 1,
            "matched_jobs": 1,
            "near_misses": 0,
        },
        "rejection_log": {},
        "near_misses": [],
        "sources": {
            "linkedin": {
                "label": "LinkedIn",
                "status": "ok",
                "count": 1,
                "error": None,
            }
        },
    }


class AccountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app()
        cls.app.config.update(TESTING=True)
        database.init_db()
        cls.client = cls.app.test_client()

    def setUp(self) -> None:
        with database._connection() as connection:
            connection.execute("DELETE FROM search_jobs")
            connection.execute("DELETE FROM search_runs")
            connection.execute("DELETE FROM users")
            connection.execute(
                "DELETE FROM app_meta WHERE key = ?", (database.JSON_MIGRATION_KEY,)
            )
        for path in (
            config_service.USER_CONFIG_PATH,
            config_service.LEGACY_RESULTS_PATH,
        ):
            path.unlink(missing_ok=True)
        shutil.rmtree(config_service.DATA_DIR / "users", ignore_errors=True)
        shutil.rmtree(config_service.DATA_DIR / "search_state", ignore_errors=True)
        auth_routes._attempts.clear()
        self.app.extensions["quaero_search_managers"].clear()
        self.client = self.app.test_client()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def csrf(self, client, path: str) -> str:
        page = client.get(path)
        self.assertEqual(page.status_code, 200)
        match = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
        self.assertIsNotNone(match, f"No CSRF token on {path}")
        return match.group(1).decode()

    def register(
        self,
        username: str = "alice",
        password: str = "password123",
        client=None,
    ):
        client = client or self.app.test_client()
        token = self.csrf(client, "/register")
        response = client.post(
            "/register",
            data={
                "csrf_token": token,
                "username": username,
                "password": password,
                "confirm_password": password,
            },
        )
        return client, response

    def login(self, username: str, password: str, client=None):
        client = client or self.app.test_client()
        token = self.csrf(client, "/login")
        response = client.post(
            "/login",
            data={
                "csrf_token": token,
                "username": username,
                "password": password,
            },
        )
        return client, response

    def logout(self, client):
        token = self.csrf(client, "/")
        return client.post("/logout", data={"csrf_token": token})

    # ------------------------------------------------------------------
    # Public routes and access control
    # ------------------------------------------------------------------

    def test_healthz_is_public(self) -> None:
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_pages_require_login(self) -> None:
        for path in ("/", "/results", "/settings"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])

    def test_api_requires_login(self) -> None:
        response = self.client.get("/api/history")
        self.assertEqual(response.status_code, 401)
        response = self.client.get("/api/config")
        self.assertEqual(response.status_code, 401)

    # ------------------------------------------------------------------
    # Registration, login, and logout
    # ------------------------------------------------------------------

    def test_register_creates_account_and_signs_in(self) -> None:
        client, response = self.register("alice")
        self.assertEqual(response.status_code, 302)

        page = client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"alice", page.data)

        record = database.get_user_by_username("alice")
        self.assertIsNotNone(record)
        self.assertNotIn("password123", record["password_hash"])

    def test_register_rejects_duplicate_username(self) -> None:
        self.register("alice")
        _client, response = self.register("ALICE", client=self.app.test_client())
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"already taken", response.data)
        self.assertEqual(database.count_users(), 1)

    def test_register_validates_password_match(self) -> None:
        client = self.app.test_client()
        token = self.csrf(client, "/register")
        response = client.post(
            "/register",
            data={
                "csrf_token": token,
                "username": "alice",
                "password": "password123",
                "confirm_password": "different123",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"do not match", response.data)
        self.assertEqual(database.count_users(), 0)

    def test_login_and_logout(self) -> None:
        self.register("alice")

        client, response = self.login("alice", "password123")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(client.get("/").status_code, 200)

        response = self.logout(client)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        self.assertEqual(client.get("/").status_code, 302)

    def test_login_rejects_wrong_password(self) -> None:
        self.register("alice")
        client, response = self.login("alice", "wrong-password")
        self.assertEqual(response.status_code, 401)
        self.assertIn(b"do not match", response.data)

    def test_login_next_cannot_redirect_off_site(self) -> None:
        self.register("alice")
        client = self.app.test_client()
        token = self.csrf(client, "/login?next=https://example.com/steal")
        response = client.post(
            "/login",
            data={
                "csrf_token": token,
                "username": "alice",
                "password": "password123",
                "next": "https://example.com/steal",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("example.com", response.headers["Location"])
        self.assertTrue(response.headers["Location"].endswith("/"))

    def test_login_requires_csrf(self) -> None:
        self.register("alice")
        client = self.app.test_client()
        response = client.post(
            "/login", data={"username": "alice", "password": "password123"}
        )
        self.assertEqual(response.status_code, 401)
        self.assertIn(b"session expired", response.data)

    # ------------------------------------------------------------------
    # Search history
    # ------------------------------------------------------------------

    def test_save_and_read_run(self) -> None:
        client, _response = self.register("alice")
        user = database.get_user_by_username("alice")

        database.save_run(sample_run(), user["id"])

        stored = database.get_run("test-run", user["id"])
        self.assertIsNotNone(stored)
        self.assertEqual(
            stored["run"]["profile"]["target_skills"], ["React", "TypeScript"]
        )
        self.assertEqual(len(stored["jobs"]), 1)

        response = client.get("/api/results?run_id=test-run")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["run"]["id"], "test-run")

    def test_history_api(self) -> None:
        client, _response = self.register("alice")
        user = database.get_user_by_username("alice")
        database.save_run(sample_run(), user["id"])

        response = client.get("/api/history?limit=10")
        body = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["runs"][0]["id"], "test-run")

        response = client.get("/api/history/test-run")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()["jobs"]), 1)

    def test_delete_and_clear_history(self) -> None:
        client, _response = self.register("alice")
        user = database.get_user_by_username("alice")
        database.save_run(sample_run("first"), user["id"])
        database.save_run(sample_run("second"), user["id"])

        response = client.delete("/api/history/first")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(database.get_run("first", user["id"]))
        self.assertEqual(database.count_runs(user["id"]), 1)

        response = client.post("/api/results/clear")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(database.count_runs(user["id"]), 0)

    def test_history_is_private_per_account(self) -> None:
        alice_client, _response = self.register("alice")
        bob_client, _response = self.register("bob")
        alice = database.get_user_by_username("alice")
        bob = database.get_user_by_username("bob")

        database.save_run(sample_run("alice-run"), alice["id"])
        database.save_run(sample_run("bob-run"), bob["id"])

        response = alice_client.get("/api/history")
        self.assertEqual(response.get_json()["total"], 1)
        self.assertEqual(response.get_json()["runs"][0]["id"], "alice-run")

        response = alice_client.get("/api/history/bob-run")
        self.assertEqual(response.status_code, 404)

        response = alice_client.delete("/api/history/bob-run")
        self.assertEqual(response.status_code, 404)
        self.assertIsNotNone(database.get_run("bob-run", bob["id"]))

    def test_settings_are_private_per_account(self) -> None:
        self.register("alice")
        self.register("bob")
        alice = database.get_user_by_username("alice")
        bob = database.get_user_by_username("bob")

        config_service.save_user_config(
            {"profile": {"role_title": "Alice Engineer"}}, alice["id"]
        )

        self.assertEqual(
            config_service.get_effective_config(alice["id"])["profile"]["role_title"],
            "Alice Engineer",
        )
        self.assertNotEqual(
            config_service.get_effective_config(bob["id"])["profile"]["role_title"],
            "Alice Engineer",
        )

    def test_unknown_run_returns_404(self) -> None:
        client, _response = self.register("alice")
        response = client.get("/api/results?run_id=missing")
        self.assertEqual(response.status_code, 404)
        response = client.get("/api/history/missing")
        self.assertEqual(response.status_code, 404)

    # ------------------------------------------------------------------
    # Migration of the old single-user data
    # ------------------------------------------------------------------

    def test_first_account_claims_legacy_data(self) -> None:
        with database._connection() as connection:
            connection.execute(
                "INSERT INTO search_runs (id, finished_at, created_at) "
                "VALUES ('legacy-run', '2026-12-01T00:00:00+00:00', "
                "'2026-12-01T00:00:00+00:00')"
            )
        config_service.write_json_atomic(
            config_service.USER_CONFIG_PATH,
            {"profile": {"role_title": "Legacy Engineer"}},
        )

        self.register("first")
        first = database.get_user_by_username("first")
        self.assertTrue(database.run_exists("legacy-run", first["id"]))
        self.assertEqual(
            config_service.get_effective_config(first["id"])["profile"]["role_title"],
            "Legacy Engineer",
        )

        self.register("second", client=self.app.test_client())
        self.assertFalse(
            database.run_exists(
                "legacy-run", database.get_user_by_username("second")["id"]
            )
        )


if __name__ == "__main__":
    unittest.main()
