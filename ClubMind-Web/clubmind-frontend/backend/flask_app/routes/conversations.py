"""Conversation history endpoints shared by web, mini-program and QQ clients."""
import re

from flask import Blueprint, abort, jsonify, request

from ..database import get_db
from ..services.assistant_service import get_run_detail

conversations_bp = Blueprint("conversations", __name__)


@conversations_bp.get("/api/conversations")
def list_conversations():
    club_id = request.args.get("club_id", default=1, type=int)
    limit = min(max(request.args.get("limit", default=20, type=int), 1), 50)
    rows = get_db().execute(
        "SELECT id,title,channel,created_at,updated_at FROM conversations "
        "WHERE club_id=? ORDER BY updated_at DESC LIMIT ?",
        (club_id, limit),
    ).fetchall()

    result = []
    connection = get_db()
    for row in rows:
        count = connection.execute(
            "SELECT COUNT(*) AS n FROM messages WHERE conversation_id=?",
            (row["id"],),
        ).fetchone()["n"]
        last = connection.execute(
            "SELECT content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 1",
            (row["id"],),
        ).fetchone()
        result.append({
            **dict(row),
            "message_count": count,
            "preview": re.sub(r"\\s+", " ", last["content"])[:80] if last else "",
        })
    return jsonify(result)


@conversations_bp.get("/api/conversations/<conversation_id>")
def get_conversation_detail(conversation_id: str):
    connection = get_db()
    conversation = connection.execute(
        "SELECT * FROM conversations WHERE id=?",
        (conversation_id,),
    ).fetchone()
    if conversation is None:
        abort(404, description="会话不存在")

    rows = connection.execute(
        "SELECT role,content,channel,created_at FROM messages "
        "WHERE conversation_id=? ORDER BY id",
        (conversation_id,),
    ).fetchall()
    return jsonify({"conversation": dict(conversation), "messages": [dict(row) for row in rows]})


@conversations_bp.get("/api/conversations/<conversation_id>/messages")
def get_conversation_messages(conversation_id: str):
    rows = get_db().execute(
        "SELECT role,content,channel,created_at FROM messages "
        "WHERE conversation_id=? ORDER BY id",
        (conversation_id,),
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@conversations_bp.get("/api/runs/<run_id>")
def get_run_trace(run_id: str):
    trace = get_run_detail(get_db(), run_id)
    if not trace:
        abort(404, description="编排记录不存在")
    return jsonify({"run_id": run_id, "steps": trace})
