"""
MODULE OVERVIEW:
This file converts raw string rows from `app_settings` into a strongly typed
`AppSettings` object and provides safe setter methods plus storage statistics.

WHAT THIS FILE DOES:
1. Loads settings from `SettingsRepository` and falls back to safe defaults for any invalid values.
2. Saves individual settings (display name, week start, sort order, text scale, editor font).
3. Saves or clears PIN lock metadata atomically via `set_many()`.
4. Combines entry count, word total, tag count, and DB byte size into `StorageStats`.

IMPORTANT COMPONENTS:
- SettingsService.load: Returns a validated `AppSettings` dataclass.
- SettingsService.set_display_name / set_week_start / set_default_sort / set_text_scale / set_editor_font.
- SettingsService.save_pin / clear_pin / get_storage_stats.

CONNECTIONS:
- Depends on: `DatabaseManager`, `SettingsRepository`, `EntryRepository`, `TagRepository`,
  `AppSettings`, and `StorageStats`.
- Used by: `AppState`, `SettingsView`, and unit tests.
"""

from __future__ import annotations

from database.connection import DatabaseManager
from database.repositories import EntryRepository, SettingsRepository, TagRepository
from models.settings import AppSettings, StorageStats


class SettingsService:
    def __init__(
        self,
        db: DatabaseManager,
        settings_repo: SettingsRepository,
        entry_repo: EntryRepository,
        tag_repo: TagRepository,
    ) -> None:
        self._db = db
        self._settings = settings_repo
        self._entries = entry_repo
        self._tags = tag_repo

    def load(self) -> AppSettings:
        """Load all key-value preferences and validate each option against allowed choices."""
        raw = self._settings.get_all()
        # Validate each preference defensively so corrupt values fall back safely.
        week_start = raw.get("week_start", "monday")
        if week_start not in ("monday", "sunday"):
            week_start = "monday"

        default_sort = raw.get("default_sort", "newest")
        if default_sort not in ("newest", "oldest"):
            default_sort = "newest"

        text_scale = raw.get("text_scale", "normal")
        if text_scale not in ("compact", "normal", "large"):
            text_scale = "normal"

        editor_font = raw.get("editor_font", "sans")
        if editor_font not in ("sans", "serif"):
            editor_font = "sans"

        return AppSettings(
            display_name=raw.get("display_name", ""),
            week_start=week_start,
            default_sort=default_sort,
            text_scale=text_scale,
            editor_font=editor_font,
            # Require both the flag ("1") AND a non-empty hash so a broken setting can't lock the user out.
            pin_enabled=raw.get("pin_enabled", "0") == "1" and bool(raw.get("pin_hash")),
            pin_hash=raw.get("pin_hash", ""),
            pin_salt=raw.get("pin_salt", ""),
        )

    def set_display_name(self, name: str) -> AppSettings:
        """Trim and cap display name at 32 chars, save it, and return refreshed settings."""
        self._settings.set("display_name", (name or "").strip()[:32])
        return self.load()

    def set_week_start(self, week_start: str) -> AppSettings:
        value = "sunday" if week_start == "sunday" else "monday"
        self._settings.set("week_start", value)
        return self.load()

    def set_default_sort(self, sort_order: str) -> AppSettings:
        value = "oldest" if sort_order == "oldest" else "newest"
        self._settings.set("default_sort", value)
        return self.load()

    def set_text_scale(self, scale: str) -> AppSettings:
        value = scale if scale in ("compact", "normal", "large") else "normal"
        self._settings.set("text_scale", value)
        return self.load()

    def set_editor_font(self, font_style: str) -> AppSettings:
        value = "serif" if font_style == "serif" else "sans"
        self._settings.set("editor_font", value)
        return self.load()

    def save_pin(self, pin_hash: str, pin_salt: str) -> AppSettings:
        """Enable passcode protection by writing flag, hash, and salt in one transaction."""
        self._settings.set_many(
            {
                "pin_enabled": "1",
                "pin_hash": pin_hash,
                "pin_salt": pin_salt,
            }
        )
        return self.load()

    def clear_pin(self) -> AppSettings:
        """Disable passcode protection and erase stored hash/salt atomically."""
        self._settings.set_many(
            {
                "pin_enabled": "0",
                "pin_hash": "",
                "pin_salt": "",
            }
        )
        return self.load()

    def get_storage_stats(self) -> StorageStats:
        """Gather live entry, tag, word, and disk-size stats for Settings."""
        entry_count, total_words = self._entries.get_totals()
        return StorageStats(
            entry_count=entry_count,
            tag_count=self._tags.count(),
            total_words=total_words,
            db_size_bytes=self._db.db_size_bytes(),
            db_path=str(self._db.db_path),
        )
