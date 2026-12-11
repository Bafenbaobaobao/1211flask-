"""Read operations for events."""
from ..database import get_db


def list_events(club_id: int = 1) -> list[dict]:
    rows = get_db().execute(
        """
        SELECT * FROM events
        WHERE club_id = ?
        ORDER BY event_date DESC, id DESC
        """,
        (club_id,),
    ).fetchall()
    return [dict(row) for row in rows]
