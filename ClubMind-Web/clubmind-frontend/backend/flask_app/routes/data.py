"""Read-only endpoints for records, tasks, memories and knowledge."""
import json

from flask import Blueprint, jsonify, request

from ..database import get_db

data_bp = Blueprint("data", __name__)


@data_bp.get("/api/records")
def list_records():
    club_id = request.args.get("club_id", default=1, type=int)
    section = request.args.get("section", default=None, type=str)
    if section:
        rows = get_db().execute(
            "SELECT * FROM records WHERE club_id=? AND section=? ORDER BY id DESC",
            (club_id, section),
        ).fetchall()
    else:
        rows = get_db().execute(
            "SELECT * FROM records WHERE club_id=? ORDER BY id DESC",
            (club_id,),
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@data_bp.get("/api/tasks")
def list_tasks():
    club_id = request.args.get("club_id", default=1, type=int)
    rows = get_db().execute(
        "SELECT * FROM tasks WHERE club_id=? ORDER BY "
        "CASE WHEN due_date IS NULL OR due_date='' THEN 1 ELSE 0 END, due_date, id DESC",
        (club_id,),
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@data_bp.get("/api/memories")
def list_memories():
    club_id = request.args.get("club_id", default=1, type=int)
    query = request.args.get("q", default="", type=str)
    limit = min(max(request.args.get("limit", default=50, type=int), 1), 200)

    if query:
        from .assistant import find_relevant_memories
        return jsonify(find_relevant_memories(get_db(), club_id, query, limit))

    rows = get_db().execute(
        "SELECT * FROM memories WHERE club_id=? ORDER BY occurred_at DESC LIMIT ?",
        (club_id, limit),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["tags"] = json.loads(item.get("tags_json") or "[]")
        result.append(item)
    return jsonify(result)


@data_bp.get("/api/knowledge")
def list_knowledge():
    club_id = request.args.get("club_id", default=1, type=int)
    query = request.args.get("q", default="", type=str)
    limit = min(max(request.args.get("limit", default=50, type=int), 1), 200)

    if query:
        from .assistant import find_relevant_knowledge
        return jsonify(find_relevant_knowledge(get_db(), club_id, query, min(limit, 4)))

    rows = get_db().execute(
        "SELECT * FROM knowledge WHERE club_id=? ORDER BY category,id LIMIT ?",
        (club_id, limit),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["tags"] = json.loads(item.pop("tags_json", "[]") or "[]")
        result.append(item)
    return jsonify(result)
