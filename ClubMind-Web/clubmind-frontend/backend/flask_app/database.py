"""SQLite connection helpers for Flask request contexts."""
import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db() -> sqlite3.Connection:
    """Return one SQLite connection for the current request.

    The migration deliberately does not create an empty database when the
    configured database file is missing. This protects existing local data
    and makes a missing database visible instead of silently masking it.
    """
    if "db" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        if db_path != ":memory:" and not Path(db_path).is_file():
            raise FileNotFoundError(f"SQLite database not found: {db_path}")

        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection

    return g.db


def close_db(_error: BaseException | None = None) -> None:
    """Close the request-scoped connection when the app context ends."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()
