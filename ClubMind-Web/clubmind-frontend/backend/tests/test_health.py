"""Unit tests for the first Flask migration endpoint."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask_app import create_app


class HealthEndpointTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = str(Path(self.temp_dir.name) / "clubmind.db")

        connection = sqlite3.connect(self.database_path)
        connection.execute(
            "CREATE TABLE clubs (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"
        )
        connection.execute("INSERT INTO clubs (id, name) VALUES (1, '音乐剧社')")
        connection.commit()
        connection.close()

        app = create_app(
            {
                "TESTING": True,
                "APP_NAME": "ClubMind Test API",
                "DATABASE_PATH": self.database_path,
                "LLM_API_KEY": "test-key",
                "LLM_BASE_URL": "https://example.test/v1",
                "CORS_ORIGINS": ["http://localhost:3000"],
            }
        )
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_health_returns_existing_database_status(self):
        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["database"], "sqlite")
        self.assertEqual(payload["clubs"], 1)
        self.assertTrue(payload["llm_configured"])
        self.assertIn("time", payload)

    def test_health_reports_missing_database_without_creating_it(self):
        missing_path = str(Path(self.temp_dir.name) / "missing.db")
        app = create_app(
            {
                "TESTING": True,
                "APP_NAME": "ClubMind Test API",
                "DATABASE_PATH": missing_path,
                "LLM_API_KEY": "",
                "LLM_BASE_URL": "",
                "CORS_ORIGINS": ["http://localhost:3000"],
            }
        )

        response = app.test_client().get("/api/health")

        self.assertEqual(response.status_code, 503)
        self.assertFalse(Path(missing_path).exists())


if __name__ == "__main__":
    unittest.main()
