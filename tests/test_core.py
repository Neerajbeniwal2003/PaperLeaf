"""
MODULE OVERVIEW:
This file holds unit tests for Paperleaf's pure-Python backend layers (database,
repositories, services, backup round-trips, PIN hashing, and utility helpers).

WHAT THIS FILE DOES:
1. Provides a reusable pytest fixture (`app_services`) wired to an isolated `:memory:` SQLite DB.
2. Tests entry CRUD, tag deduplication, orphan tag cleanup, monthly stats, and calendar summaries.
3. Tests draft saving/clearing, empty-entry rejection, JSON/SQLite/Markdown backup round-trips,
   settings validation, PBKDF2 PIN lock, and date/text helpers.

IMPORTANT COMPONENTS:
- app_services: Pytest fixture yielding fresh in-memory services and tearing down the DB after each test.
- test_entry_crud_tags_and_stats / test_draft_lifecycle / test_empty_entry_rejected.
- test_backup_json_sqlite_markdown_roundtrip / test_settings_and_pin_lock / test_utils.

CONNECTIONS:
- Depends on: `pytest`, `database`, `models`, `services`, and `utils`.
- Used by: Run locally via `pytest -v` (never touches `.data/paperleaf.db`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from database import DatabaseManager, run_migrations
from database.repositories import (
    DraftRepository,
    EntryRepository,
    PromptRepository,
    SettingsRepository,
    TagRepository,
)
from models import EntryFilter
from services import BackupService, EntryService, LockService, SettingsService
from utils.dates import build_month_grid, greeting_for_hour, shift_month, weekday_labels
from utils.text import count_words, deduplicate_tags, make_snippet


# `@pytest.fixture` builds fresh dependencies before a test and runs cleanup after `yield`.
@pytest.fixture
def app_services():
    # Use `:memory:` so tests run instantaneously and never touch real user diary data.
    db = DatabaseManager(":memory:")
    run_migrations(db)
    entry_repo = EntryRepository(db)
    tag_repo = TagRepository(db)
    draft_repo = DraftRepository(db)
    prompt_repo = PromptRepository(db)
    settings_repo = SettingsRepository(db)

    entry_service = EntryService(entry_repo, tag_repo, draft_repo, prompt_repo)
    settings_service = SettingsService(db, settings_repo, entry_repo, tag_repo)
    backup_service = BackupService(db, entry_repo)
    yield {
        "db": db,
        "entry_service": entry_service,
        "settings_service": settings_service,
        "backup_service": backup_service,
    }
    # Always close the SQLite connection after the test finishes.
    db.close()


def test_entry_crud_tags_and_stats(app_services):
    """Verify Create, Read, Update, Delete, orphan tag cleanup, search, stats, and calendar."""
    svc: EntryService = app_services["entry_service"]

    created = svc.save_entry(
        entry_date="2026-12-28",
        title="Rainy tea by the window",
        content="Listened to soft rain while sipping warm cardamom tea.",
        mood="peaceful",
        tags=["Rain", "rain", "Home"],
        is_favorite=True,
    )
    assert created.id is not None
    assert created.word_count == 9
    assert created.is_favorite is True
    # Duplicate "rain" is removed and tags are returned alphabetically.
    assert created.tags == ["Home", "Rain"]

    stats = svc.get_month_stats(2026, 12)
    assert stats.entry_count == 1
    assert stats.total_words == 9
    assert stats.days_written == 1

    # Update replaces tags; unused "Home" and "Rain" tags should be pruned automatically.
    updated = svc.save_entry(
        entry_id=created.id,
        entry_date="2026-12-28",
        title="Quiet evening",
        content="Updated reflection with more calm words.",
        mood="grateful",
        tags=["Evening"],
        is_favorite=False,
    )
    assert updated.id == created.id
    assert updated.mood == "grateful"
    assert updated.is_favorite is False
    assert [t.display_name for t in svc.list_tags()] == ["Evening"]

    # Search by keyword, mood filter, and tag filter.
    found = svc.list_filtered(EntryFilter(search_query="evening"))
    assert len(found) == 1
    assert svc.count_filtered(EntryFilter(mood="peaceful")) == 0
    assert svc.count_filtered(EntryFilter(tag_name="evening")) == 1

    # Calendar summary reflects updated mood.
    cal = svc.get_calendar_summaries(2026, 12)
    assert cal["2026-12-28"].entry_count == 1
    assert cal["2026-12-28"].primary_mood == "grateful"

    # Deleting the last entry using "Evening" must also remove that orphan tag.
    svc.delete_entry(created.id)
    assert svc.get_entry(created.id) is None
    assert svc.list_tags() == []


def test_draft_lifecycle(app_services):
    """Verify drafts save, load, and clear automatically when the matching entry is saved."""
    svc: EntryService = app_services["entry_service"]
    assert svc.get_active_draft() is None

    svc.save_draft(
        entry_id=None,
        entry_date="2026-12-28",
        title="Half finished",
        content="Still thinking...",
        mood="reflective",
        tags=["notes"],
        prompt_id=1,
    )
    draft = svc.get_active_draft()
    assert draft is not None
    assert draft.title == "Half finished"
    assert draft.tags == ["notes"]

    # Saving the finalized entry clears the matching draft automatically.
    svc.save_entry(
        entry_date=draft.entry_date,
        title=draft.title,
        content=draft.content,
        mood=draft.mood,
        tags=draft.tags,
        prompt_id=draft.prompt_id,
    )
    assert svc.get_active_draft() is None


def test_empty_entry_rejected(app_services):
    """Whitespace-only body text must raise ValueError instead of saving blank entries."""
    svc: EntryService = app_services["entry_service"]
    with pytest.raises(ValueError):
        svc.save_entry(entry_date="2026-12-28", content="   ")


# `tmp_path` is a built-in pytest fixture providing a clean temporary directory per test.
def test_backup_json_sqlite_markdown_roundtrip(app_services, tmp_path: Path):
    """Verify JSON, Markdown, and SQLite snapshot export, wipe, replace, and merge."""
    svc: EntryService = app_services["entry_service"]
    backup: BackupService = app_services["backup_service"]

    svc.save_entry(
        entry_date="2026-12-26",
        title="Winter morning",
        content="Crisp air and sunlight through the curtains.",
        mood="happy",
        tags=["Winter", "Morning"],
        is_favorite=True,
    )
    svc.save_entry(
        entry_date="2026-12-27",
        title="Slow Sunday",
        content="Read two chapters beside a lamp.",
        mood="peaceful",
        tags=["Books"],
    )

    json_path = tmp_path / "paperleaf_backup.json"
    md_path = tmp_path / "paperleaf_journal.md"
    db_path = tmp_path / "paperleaf_snapshot.db"

    _, json_count = backup.export_json(json_path)
    _, md_count = backup.export_markdown(md_path)
    backup.export_sqlite_snapshot(db_path)

    assert json_count == 2
    assert md_count == 2
    assert "# Paperleaf Journal" in md_path.read_text(encoding="utf-8")

    # Wipe and restore from JSON.
    svc.delete_all_entries()
    assert svc.list_recent() == []

    preview = backup.inspect_backup(json_path)
    assert preview.entry_count == 2
    imported = backup.import_backup(preview, mode="replace")
    assert imported == 2

    # Merging the same backup again must skip existing duplicates.
    skipped_merge = backup.import_backup(preview, mode="merge")
    assert skipped_merge == 0

    # Wipe and restore from SQLite online snapshot.
    svc.delete_all_entries()
    db_preview = backup.inspect_backup(db_path)
    assert db_preview.entry_count == 2
    restored = backup.import_backup(db_preview, mode="replace")
    assert restored == 2


def test_settings_and_pin_lock(app_services):
    """Verify typed settings defaults, persistence, and salted PBKDF2 PIN lock helpers."""
    settings_svc: SettingsService = app_services["settings_service"]
    s = settings_svc.load()
    assert s.week_start == "monday"
    assert s.editor_font == "sans"
    assert s.pin_enabled is False

    settings_svc.set_display_name("Neeraj")
    settings_svc.set_week_start("sunday")
    settings_svc.set_editor_font("serif")
    settings_svc.set_text_scale("large")

    pin_hash, pin_salt = LockService.hash_pin("2580")
    assert LockService.verify_pin("2580", pin_hash, pin_salt) is True
    assert LockService.verify_pin("0000", pin_hash, pin_salt) is False
    assert LockService.validate_pin("12") is False

    updated = settings_svc.save_pin(pin_hash, pin_salt)
    assert updated.display_name == "Neeraj"
    assert updated.week_start == "sunday"
    assert updated.editor_font == "serif"
    assert updated.text_scale == "large"
    assert updated.pin_enabled is True

    cleared = settings_svc.clear_pin()
    assert cleared.pin_enabled is False


def test_utils():
    """Verify word counting, tag deduplication, snippets, greetings, and calendar math."""
    assert count_words("One   two\nthree") == 3
    assert deduplicate_tags(["Tea", "tea", "  #Warm  ", ""]) == ["Tea", "Warm"]
    assert make_snippet("First line\nSecond cozy line", title=None) == "Second cozy line"
    assert greeting_for_hour(9, "Neeraj") == "Good morning, Neeraj"
    assert greeting_for_hour(15) == "Good afternoon"
    assert shift_month(2026, 12, 1) == (2027, 1)
    assert shift_month(2026, 1, -1) == (2025, 12)
    assert weekday_labels("sunday")[0] == "S"
    grid = build_month_grid(2026, 12, "monday")
    assert len(grid) >= 4
