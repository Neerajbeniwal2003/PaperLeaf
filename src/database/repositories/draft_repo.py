"""Repository for the singleton uncommitted writing draft."""

from __future__ import annotations

import json
from typing import Optional

from database.connection import DatabaseManager
from models.entry import Draft
from utils.dates import utc_now_iso


class DraftRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get(self) -> Optional[Draft]:
        with self._db.read() as conn:
            row = conn.execute("SELECT * FROM active_draft WHERE id = 1").fetchone()
        if not row:
            return None
        try:
            tags = json.loads(row["tags_json"]) if row["tags_json"] else []
            if not isinstance(tags, list):
                tags = []
        except json.JSONDecodeError:
            tags = []
        return Draft(
            entry_id=row["entry_id"],
            entry_date=row["entry_date"],
            title=row["title"],
            content=row["content"] or "",
            mood=row["mood"],
            tags=[str(t) for t in tags],
            prompt_id=row["prompt_id"],
            updated_at=row["updated_at"],
        )

    def save(self, draft: Draft) -> None:
        now = utc_now_iso()
        with self._db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO active_draft (
                    id, entry_id, entry_date, title, content,
                    mood, tags_json, prompt_id, updated_at
                )
                VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    entry_id = excluded.entry_id,
                    entry_date = excluded.entry_date,
                    title = excluded.title,
                    content = excluded.content,
                    mood = excluded.mood,
                    tags_json = excluded.tags_json,
                    prompt_id = excluded.prompt_id,
                    updated_at = excluded.updated_at
                """,
                (
                    draft.entry_id,
                    draft.entry_date,
                    draft.title,
                    draft.content,
                    draft.mood,
                    json.dumps(draft.tags),
                    draft.prompt_id,
                    now,
                ),
            )

    def clear(self) -> None:
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM active_draft WHERE id = 1")
