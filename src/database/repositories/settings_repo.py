"""
MODULE OVERVIEW:
This file stores and retrieves user preferences (and hashed PIN metadata) in the
SQLite `app_settings` key-value table.

WHAT THIS FILE DOES:
1. Reads single keys or the entire settings dictionary.
2. Inserts or updates single keys (`set`) or batches of keys atomically (`set_many`).

IMPORTANT COMPONENTS:
- SettingsRepository.get / get_all / set / set_many.

CONNECTIONS:
- Depends on: `DatabaseManager`, `utc_now_iso` (`utils/dates.py`).
- Used by: `SettingsService` (`src/services/settings_service.py`).
"""

from __future__ import annotations

from typing import Optional

from database.connection import DatabaseManager
from utils.dates import utc_now_iso


class SettingsRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Fetch one setting value by key, returning `default` if absent."""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?",
                (key,),
            ).fetchone()
        return row["value"] if row else default

    def get_all(self) -> dict[str, str]:
        """Return all stored settings as a plain `{key: value}` dictionary."""
        with self._db.read() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def set(self, key: str, value: str) -> None:
        """Insert or update a single setting key inside a transaction."""
        with self._db.transaction() as conn:
            # `ON CONFLICT(key) DO UPDATE` updates the existing row if the key already exists.
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, value, utc_now_iso()),
            )

    def set_many(self, values: dict[str, str]) -> None:
        """Insert or update multiple settings together atomically (e.g. PIN enabled/hash/salt)."""
        now = utc_now_iso()
        with self._db.transaction() as conn:
            # `executemany` ensures e.g. `pin_enabled`, `pin_hash`, and `pin_salt` commit together.
            conn.executemany(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                [(k, v, now) for k, v in values.items()],
            )
