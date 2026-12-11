"""Tests for assistant, conversation and shared data endpoints."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from flask_app import create_app


SCHEMA = """
CREATE TABLE clubs (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE members (
    id INTEGER PRIMARY KEY, club_id INTEGER, name TEXT, department TEXT, role TEXT,
    interests_json TEXT, skills_json TEXT, consent_scope TEXT, updated_at TEXT
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY, club_id INTEGER, title TEXT, description TEXT, event_date TEXT,
    venue TEXT, status TEXT, budget REAL, created_at TEXT
);
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY, club_id INTEGER, title TEXT, owner TEXT, due_date TEXT,
    status TEXT, source TEXT, related_event_id INTEGER, created_at TEXT
);
CREATE TABLE records (
    id INTEGER PRIMARY KEY, club_id INTEGER, section TEXT, title TEXT, subtitle TEXT,
    status TEXT, record_date TEXT, owner TEXT, tag TEXT, source TEXT, created_at TEXT
);
CREATE TABLE memories (
    id INTEGER PRIMARY KEY, club_id INTEGER, occurred_at TEXT, category TEXT, title TEXT,
    summary TEXT, source TEXT, tags_json TEXT, related_type TEXT, related_id INTEGER
);
CREATE TABLE conversations (
    id TEXT PRIMARY KEY, club_id INTEGER, title TEXT, channel TEXT, created_at TEXT, updated_at TEXT
);
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT, role TEXT, content TEXT,
    channel TEXT, created_at TEXT
);
CREATE TABLE pending_actions (
    id TEXT PRIMARY KEY, club_id INTEGER, conversation_id TEXT, action_type TEXT,
    payload_json TEXT, status TEXT, created_at TEXT
);
CREATE TABLE agent_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, club_id INTEGER, conversation_id TEXT,
    agent_name TEXT, status TEXT, input_json TEXT, output_json TEXT, error TEXT,
    duration_ms INTEGER, created_at TEXT
);
CREATE TABLE knowledge (
    id INTEGER PRIMARY KEY, club_id INTEGER, title TEXT, category TEXT, content TEXT,
    tags_json TEXT, source TEXT, created_at TEXT
);
INSERT INTO clubs(id, name) VALUES (1, '音乐剧社');
INSERT INTO records VALUES (1,1,'finance','预算记录','','待处理','2026-12-11','','预算','测试','2026-12-11');
INSERT INTO tasks VALUES (1,1,'排练场地确认','社长','2026-12-12','待处理','测试',NULL,'2026-12-11');
INSERT INTO memories VALUES (1,1,'2026-12-11','活动决策','迎新活动','已讨论迎新活动','网页端','["活动"]','event',1);
"""


class AssistantApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = str(Path(self.temp_dir.name) / "clubmind.db")
        connection = sqlite3.connect(self.database_path)
        connection.executescript(SCHEMA)
        connection.commit()
        connection.close()

        app = create_app({
            "TESTING": True,
            "APP_NAME": "ClubMind Test API",
            "DATABASE_PATH": self.database_path,
            "LLM_API_KEY": "",
            "LLM_BASE_URL": "",
            "CORS_ORIGINS": ["http://localhost:3000"],
        })
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_frontend_sync_read_endpoints(self):
        self.assertEqual(self.client.get("/api/records?club_id=1").status_code, 200)
        self.assertEqual(self.client.get("/api/tasks?club_id=1").status_code, 200)
        memories = self.client.get("/api/memories?club_id=1&limit=100")
        self.assertEqual(memories.status_code, 200)
        self.assertEqual(memories.get_json()[0]["title"], "迎新活动")

    def test_assistant_chat_persists_conversation_without_llm_key(self):
        async def no_llm(_messages):
            return None

        with patch("flask_app.routes.assistant.call_llm", new=AsyncMock(side_effect=no_llm)):
            response = self.client.post(
                "/api/assistant/chat",
                json={"club_id": 1, "conversation_id": None, "message": "你好", "channel": "web"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["conversation_id"])
        self.assertIn("我已收到你的需求", payload["reply"])
        self.assertEqual(self.client.get("/api/conversations?club_id=1").status_code, 200)
        detail = self.client.get(f"/api/conversations/{payload['conversation_id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.get_json()["messages"]), 2)

    def test_invalid_chat_message_returns_422(self):
        response = self.client.post("/api/assistant/chat", json={"message": ""})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
