"""Regression checks for the Flask classroom activity flow."""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from flask_app import create_app


class Lab4EventsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = Path(folder.name)
        self.app = create_app({
            "TESTING": True,
            "LAB4_DATA_DIR": self.data_dir,
            "DATABASE_PATH": self.data_dir / "missing.db",
        })
        self.client = self.app.test_client()
        self.events_url = "/lab4/events"

    def publish_event(self, **changes):
        values = {
            "title": "测试活动", "club": "校园摄影社", "date": "2027-01-14T13:30",
            "capacity": "2", "location": "操场", "description": "教学演示",
        }
        values.update(changes)
        return self.client.post(f"{self.events_url}/new", data=values)

    def test_search_matches_activity_title_and_club(self):
        self.publish_event(title="Campus Media Lab", club="采编部")
        by_title = self.client.get(self.events_url, query_string={"q": " media "})
        self.assertIn("Campus Media Lab", by_title.text)
        self.assertNotIn("校园摄影工作坊", by_title.text)
        by_club = self.client.get(self.events_url, query_string={"q": "摄影社"})
        self.assertIn("校园摄影工作坊", by_club.text)
        self.assertNotIn("校园广播开放日", by_club.text)

    def test_search_with_no_matches_offers_reset(self):
        response = self.client.get(self.events_url, query_string={"q": "没有这场活动"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("没有符合「没有这场活动」的活动", response.text)
        self.assertIn(f'href="{self.events_url}">清除搜索', response.text)

    def test_invalid_publish_rejects_input_without_writing_json(self):
        response = self.publish_event(title=" ", date="2027-02-31T10:00", capacity="0")
        self.assertEqual(response.status_code, 400)
        self.assertIn("活动名称须填写", response.text)
        self.assertIn("请填写有效的活动日期和时间", response.text)
        self.assertIn("活动人数须为", response.text)
        self.assertFalse((self.data_dir / "activities.json").exists())

    def test_published_activity_remains_visible_in_a_new_app_instance(self):
        response = self.publish_event()
        self.assertEqual(response.status_code, 303)
        restarted = create_app({"TESTING": True, "LAB4_DATA_DIR": self.data_dir}).test_client()
        self.assertIn("测试活动", restarted.get(response.location).text)
        self.assertIn("测试活动", restarted.get(self.events_url).text)
        self.assertEqual(restarted.get(f"{self.events_url}/missing").status_code, 404)

    def test_invalid_duplicate_and_full_signups_do_not_add_records(self):
        path = f"{self.publish_event(capacity='1').location}/signup"
        invalid = self.client.post(path, data={"student_id": "abc"})
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("请输入 11 位数字的学号", invalid.text)
        self.assertFalse((self.data_dir / "signups.json").exists())

        confirmed = self.client.post(path, data={"student_id": " 20260000001 "}, follow_redirects=True)
        self.assertIn("报名成功", confirmed.text)
        duplicate = self.client.post(path, data={"student_id": "20260000001"})
        full = self.client.post(path, data={"student_id": "20260000002"})
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("已报名此活动", duplicate.text)
        self.assertEqual(full.status_code, 409)
        self.assertIn("名额已满", full.text)
        saved = json.loads((self.data_dir / "signups.json").read_text(encoding="utf-8"))
        self.assertEqual([item["student_id"] for item in saved], ["20260000001"])

    def test_concurrent_requests_cannot_both_take_the_last_seat(self):
        path = f"{self.publish_event(capacity='1').location}/signup"

        def submit(student_id):
            return self.app.test_client().post(path, data={"student_id": student_id}).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(submit, ["20260000001", "20260000002"]))
        self.assertCountEqual(statuses, [303, 409])
