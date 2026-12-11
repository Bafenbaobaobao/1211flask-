"""Event query endpoints."""
from flask import Blueprint, jsonify, request

from ..services.event_service import list_events

events_bp = Blueprint("events", __name__)


@events_bp.get("/api/events")
def events_list():
    club_id = request.args.get("club_id", default=1, type=int)
    return jsonify(list_events(club_id))
