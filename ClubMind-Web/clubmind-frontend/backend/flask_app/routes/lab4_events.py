"""Jinja pages for the ClubMind campus activity lab."""

from flask import Blueprint, abort, render_template

from ..services.lab4_events import find_event, list_events

lab4_events_bp = Blueprint("lab4_events", __name__, url_prefix="/lab4/events")


@lab4_events_bp.get("")
def index():
    return render_template("lab4/index.html", events=list_events())


@lab4_events_bp.get("/<event_id>")
def detail(event_id):
    event = find_event(event_id)
    if event is None:
        abort(404)
    return render_template("lab4/detail.html", event=event)
