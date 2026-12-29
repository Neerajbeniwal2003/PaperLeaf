"""
MODULE OVERVIEW:
This file queries tags and calculates how many diary entries use each tag.

WHAT THIS FILE DOES:
1. Lists all tags ordered by most frequently used, then alphabetically.
2. Returns the total count of unique tags for Settings storage stats.

IMPORTANT COMPONENTS:
- TagRepository.list_all_with_counts: Returns `list[Tag]` with `entry_count`.
- TagRepository.count: Returns total integer tag count.

CONNECTIONS:
- Depends on: `DatabaseManager`, `Tag` (`models/tag.py`).
- Used by: `EntryService` and `SettingsService`.
"""

from __future__ import annotations

from database.connection import DatabaseManager
from models.tag import Tag


class TagRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def list_all_with_counts(self) -> list[Tag]:
        """Return every tag along with the number of diary entries linked to it."""
        with self._db.read() as conn:
            # LEFT JOIN + GROUP BY + COUNT computes how many entries reference each tag.
            rows = conn.execute(
                """
                SELECT
                    t.id,
                    t.name,
                    t.display_name,
                    t.created_at,
                    COUNT(et.entry_id) AS entry_count
                FROM tags t
                LEFT JOIN entry_tags et ON et.tag_id = t.id
                GROUP BY t.id
                ORDER BY entry_count DESC, t.display_name COLLATE NOCASE ASC
                """
            ).fetchall()
        return [
            Tag(
                id=int(r["id"]),
                name=r["name"],
                display_name=r["display_name"],
                created_at=r["created_at"],
                entry_count=int(r["entry_count"]),
            )
            for r in rows
        ]

    def count(self) -> int:
        """Return total number of rows in the `tags` table."""
        with self._db.read() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM tags").fetchone()
        return int(row["cnt"]) if row else 0
