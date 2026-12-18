"""Jinja pages for the ClubMind campus activity lab."""

from flask import Blueprint, render_template

from ..services.lab4_events import list_events

lab4_events_bp = Blueprint("lab4_events", __name__, url_prefix="/lab4/events")


@lab4_events_bp.get("")
def index():
    return render_template("lab4/index.html", events=list_events())
