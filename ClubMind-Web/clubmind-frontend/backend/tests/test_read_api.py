"""Contract tests for the first migrated read-only business APIs."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask_app import create_app


class ReadApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = str(Path(self.temp_dir.name) / "clubmind.db")
        connection = sqlite3.connect(self.database_path)
        connection.executescript(
            """
            CREATE TABLE clubs (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT,
                profile_json TEXT,
                created_at TEXT
            );
            CREATE TABLE events (
                id INTEGER PRIMARY KEY,
                club_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                event_date TEXT,
                venue TEXT,
                status TEXT,
                budget REAL,
                created_at TEXT
            );
            CREATE TABLE members (
                id INTEGER PRIMARY KEY,
                club_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                department TEXT,
                role TEXT,
                interests_json TEXT,
                skills_json TEXT,
                consent_scope TEXT,
                updated_at TEXT
            );

            INSERT INTO clubs VALUES (1, '音乐剧社', '艺术类', '{}', '2026-01-01');
            INSERT INTO events VALUES
                (1, 1, '春季招新', '', '2026-03-01', '', '策划中', 0, '2026-01-01'),
                (2, 1, '迎新演出', '', '2026-04-01', '', '策划中', 0, '2026-01-02');
            INSERT INTO members VALUES
                (1, 1, '小明', '计算机学院', '成员', '["摄影"]', '["剪辑"]', '社团管理可见', '2026-01-01'),
                (2, 1, '小红', '艺术学院', '负责人', '["音乐剧"]', '["表演"]', '社团管理可见', '2026-01-02');
            """
        )
        connection.commit()
        connection.close()

        app = create_app(
            {
                "TESTING": True,
                "APP_NAME": "ClubMind Test API",
                "DATABASE_PATH": self.database_path,
                "LLM_API_KEY": "",
                "LLM_BASE_URL": "",
                "CORS_ORIGINS": ["http://localhost:3000"],
            }
        )
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_get_club(self):
        response = self.client.get("/api/clubs/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["name"], "音乐剧社")

    def test_missing_club_keeps_fastapi_detail_contract(self):
        response = self.client.get("/api/clubs/999")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"detail": "社团不存在"})

    def test_list_events_preserves_order_and_filter(self):
        response = self.client.get("/api/events?club_id=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [event["title"] for event in response.get_json()],
            ["迎新演出", "春季招新"],
        )

    def test_list_members_decodes_interests_and_skills(self):
        response = self.client.get("/api/members?club_id=1")
        self.assertEqual(response.status_code, 200)
        members = response.get_json()
        self.assertEqual([member["name"] for member in members], ["小明", "小红"])
        self.assertEqual(members[0]["interests"], ["摄影"])
        self.assertEqual(members[0]["skills"], ["剪辑"])


if __name__ == "__main__":
    unittest.main()
