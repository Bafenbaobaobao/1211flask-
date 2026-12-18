"""Persist fictional campus activities in local JSON files."""

import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from uuid import uuid4

from flask import current_app

SEED_PATH = Path(__file__).resolve().parents[1] / "lab4_seed.json"
WRITE_LOCK = Lock()


def data_dir():
    configured = current_app.config.get("LAB4_DATA_DIR")
    return Path(configured) if configured else Path(current_app.instance_path) / "lab4"


def list_events():
    path = data_dir() / "activities.json"
    source = path if path.is_file() else SEED_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def find_event(event_id):
    return next((event for event in list_events() if event["id"] == event_id), None)


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    )
    temp_path = Path(temp.name)
    try:
        with temp:
            json.dump(data, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def publish_event(values):
    event = {"id": uuid4().hex, **values}
    with WRITE_LOCK:
        events = list_events()
        events.insert(0, event)
        _write_json(data_dir() / "activities.json", events)
    return event


def list_signups():
    path = data_dir() / "signups.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def signup_counts():
    return Counter(signup["event_id"] for signup in list_signups())


def register_signup(event, student_id):
    with WRITE_LOCK:
        signups = list_signups()
        event_signups = [signup for signup in signups if signup["event_id"] == event["id"]]
        if any(signup["student_id"] == student_id for signup in event_signups):
            return "该学号已报名此活动。"
        if len(event_signups) >= event["capacity"]:
            return "该活动名额已满。"
        signups.append({"event_id": event["id"], "student_id": student_id})
        _write_json(data_dir() / "signups.json", signups)
    return None
