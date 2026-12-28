"""Key-value repository for typed application settings."""

from __future__ import annotations

from typing import Optional

from database.connection import DatabaseManager
from utils.dates import utc_now_iso


class SettingsRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?",
                (key,),
            ).fetchone()
        return row["value"] if row else default

    def get_all(self) -> dict[str, str]:
        with self._db.read() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def set(self, key: str, value: str) -> None:
        with self._db.transaction() as conn:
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
        now = utc_now_iso()
        with self._db.transaction() as conn:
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
