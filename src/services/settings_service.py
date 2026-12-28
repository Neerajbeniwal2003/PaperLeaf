"""Typed settings and local storage summary service."""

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
        raw = self._settings.get_all()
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
            pin_enabled=raw.get("pin_enabled", "0") == "1" and bool(raw.get("pin_hash")),
            pin_hash=raw.get("pin_hash", ""),
            pin_salt=raw.get("pin_salt", ""),
        )

    def set_display_name(self, name: str) -> AppSettings:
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
        self._settings.set_many(
            {
                "pin_enabled": "1",
                "pin_hash": pin_hash,
                "pin_salt": pin_salt,
            }
        )
        return self.load()

    def clear_pin(self) -> AppSettings:
        self._settings.set_many(
            {
                "pin_enabled": "0",
                "pin_hash": "",
                "pin_salt": "",
            }
        )
        return self.load()

    def get_storage_stats(self) -> StorageStats:
        entry_count, total_words = self._entries.get_totals()
        return StorageStats(
            entry_count=entry_count,
            tag_count=self._tags.count(),
            total_words=total_words,
            db_size_bytes=self._db.db_size_bytes(),
            db_path=str(self._db.db_path),
        )
