"""Read fictional campus activities from the lab's JSON data."""

import json
from pathlib import Path

from flask import current_app

SEED_PATH = Path(__file__).resolve().parents[1] / "lab4_seed.json"


def data_dir():
    configured = current_app.config.get("LAB4_DATA_DIR")
    return Path(configured) if configured else Path(current_app.instance_path) / "lab4"


def list_events():
    path = data_dir() / "activities.json"
    source = path if path.is_file() else SEED_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def find_event(event_id):
    return next((event for event in list_events() if event["id"] == event_id), None)
