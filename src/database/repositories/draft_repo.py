"""
MODULE OVERVIEW:
This file handles all SQLite operations for the single uncommitted writing draft
stored in the `active_draft` table.

WHAT THIS FILE DOES:
1. Loads the current draft (if any) and converts its JSON tags string back into a Python list.
2. Saves or updates the singleton draft row (`id = 1`) using SQLite's `ON CONFLICT ... DO UPDATE`.
3. Clears the draft row once saved or discarded.

IMPORTANT COMPONENTS:
- DraftRepository.get: Returns `Draft` or `None`.
- DraftRepository.save: Upserts row `id = 1` atomically.
- DraftRepository.clear: Deletes row `id = 1`.

CONNECTIONS:
- Depends on: `DatabaseManager`, `Draft` (`models/entry.py`), `utc_now_iso` (`utils/dates.py`).
- Used by: `EntryService` (`src/services/entry_service.py`).
"""

from __future__ import annotations

import json
from typing import Optional

from database.connection import DatabaseManager
from models.entry import Draft
from utils.dates import utc_now_iso


class DraftRepository:
    # Receive the shared `DatabaseManager` via dependency injection so tests can pass `:memory:`.
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get(self) -> Optional[Draft]:
        """Fetch the saved uncommitted draft row (`id = 1`), or None if empty."""
        with self._db.read() as conn:
            # `.fetchone()` returns one `sqlite3.Row` object or `None` if no row exists.
            row = conn.execute("SELECT * FROM active_draft WHERE id = 1").fetchone()
        if not row:
            return None
        # Tags are stored in SQLite as a JSON text array, e.g. '["Tea", "Rain"]'.
        try:
            tags = json.loads(row["tags_json"]) if row["tags_json"] else []
            # Guard against unexpected JSON shapes (e.g. a dict or string instead of a list).
            if not isinstance(tags, list):
                tags = []
        except json.JSONDecodeError:
            # Fail safely to an empty tag list rather than crashing on corrupted JSON.
            tags = []
        # Map database column values into a clean `Draft` dataclass.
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
        """Insert or replace the single active draft row (`id = 1`)."""
        now = utc_now_iso()
        with self._db.transaction() as conn:
            # Parameterized SQL (`?` placeholders) safely handles quotes, newlines, and emojis
            # while completely preventing SQL injection.
            # `ON CONFLICT(id) DO UPDATE` performs an "upsert" (insert first time, update after).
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
                    # Serialize the Python list of tag names into a JSON string for storage.
                    json.dumps(draft.tags),
                    draft.prompt_id,
                    now,
                ),
            )

    def clear(self) -> None:
        """Delete the active draft row once it is saved or explicitly discarded."""
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM active_draft WHERE id = 1")
