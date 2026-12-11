"""Health-check endpoint kept compatible with the existing frontend contract."""
import sqlite3
from datetime import datetime

from flask import Blueprint, current_app, jsonify

from ..database import get_db

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health():
    try:
        connection = get_db()
        club_count = connection.execute(
            "SELECT COUNT(*) AS n FROM clubs"
        ).fetchone()["n"]
    except (FileNotFoundError, sqlite3.Error):
        current_app.logger.exception("Flask health check could not access the ClubMind database")
        return jsonify(
            {
                "status": "error",
                "service": current_app.config["APP_NAME"],
                "database": "sqlite",
                "detail": "数据库文件不存在，或数据库尚未初始化。",
                "llm_configured": bool(
                    current_app.config["LLM_API_KEY"]
                    and current_app.config["LLM_BASE_URL"]
                ),
                "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
        ), 503

    return jsonify(
        {
            "status": "ok",
            "service": current_app.config["APP_NAME"],
            "database": "sqlite",
            "clubs": club_count,
            "llm_configured": bool(
                current_app.config["LLM_API_KEY"]
                and current_app.config["LLM_BASE_URL"]
            ),
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
    )
