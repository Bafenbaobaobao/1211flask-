"""Club query endpoints."""
from flask import Blueprint, jsonify

from ..services.club_service import get_club

clubs_bp = Blueprint("clubs", __name__)


@clubs_bp.get("/api/clubs/<int:club_id>")
def club_detail(club_id: int):
    club = get_club(club_id)
    if club is None:
        return jsonify({"detail": "社团不存在"}), 404
    return jsonify(club)
