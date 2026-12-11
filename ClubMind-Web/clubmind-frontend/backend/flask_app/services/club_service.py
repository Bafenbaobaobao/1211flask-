"""Read operations for clubs."""
from ..database import get_db


def get_club(club_id: int) -> dict | None:
    row = get_db().execute(
        "SELECT * FROM clubs WHERE id = ?",
        (club_id,),
    ).fetchone()
    return dict(row) if row is not None else None
