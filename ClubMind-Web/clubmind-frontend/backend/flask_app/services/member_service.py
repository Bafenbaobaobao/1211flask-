"""Read operations for club members."""
import json

from ..database import get_db


def list_members(club_id: int = 1) -> list[dict]:
    rows = get_db().execute(
        """
        SELECT * FROM members
        WHERE club_id = ?
        ORDER BY name
        """,
        (club_id,),
    ).fetchall()

    result = []
    for row in rows:
        member = dict(row)
        member["interests"] = json.loads(member["interests_json"])
        member["skills"] = json.loads(member["skills_json"])
        result.append(member)
    return result
