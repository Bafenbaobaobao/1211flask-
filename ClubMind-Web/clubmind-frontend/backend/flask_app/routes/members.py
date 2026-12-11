"""Member query endpoints."""
from flask import Blueprint, jsonify, request

from ..services.member_service import list_members

members_bp = Blueprint("members", __name__)


@members_bp.get("/api/members")
def members_list():
    club_id = request.args.get("club_id", default=1, type=int)
    return jsonify(list_members(club_id))
