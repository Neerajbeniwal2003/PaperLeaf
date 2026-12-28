"""Repository for tags and usage counts."""

from __future__ import annotations

from database.connection import DatabaseManager
from models.tag import Tag


class TagRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def list_all_with_counts(self) -> list[Tag]:
        with self._db.read() as conn:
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
        with self._db.read() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM tags").fetchone()
        return int(row["cnt"]) if row else 0
