"""SQLite connection helpers for Flask request contexts."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import current_app, g


def get_db() -> sqlite3.Connection:
    """Return one SQLite connection for the current request."""
    if "db" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        if db_path != ":memory:" and not Path(db_path).is_file():
            raise FileNotFoundError(f"SQLite database not found: {db_path}")

        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection

    return g.db


@contextmanager
def transaction():
    """Commit successful business operations and roll back failed ones."""
    # Flask async views may run on a different thread from WSGI teardown.
    # Keep this transaction's connection local and close it on its owner thread.
    db_path = current_app.config["DATABASE_PATH"]
    if db_path != ":memory:" and not Path(db_path).is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")
    connection = sqlite3.connect(db_path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def close_db(_error: BaseException | None = None) -> None:
    """Close the request-scoped connection when the app context ends."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()
