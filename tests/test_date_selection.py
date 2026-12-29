"""
MODULE OVERVIEW:
Regression tests for the one-day DatePicker timezone bug caused by Flet 1.2.2
converting picked local midnight datetimes to UTC over MsgPack.

WHAT THIS FILE DOES:
1. Tests `extract_calendar_date()` for UTC-aware, local-aware, naive, and date-only values
   including Dec 28, Dec 29, Jan 1, and month/year boundaries.
2. Tests `EditorView._open_date_picker()` updating both `entry_date` and `_date_text`
   accurately when Flet returns a UTC-converted local midnight timestamp.
3. Tests saving and reopening an entry with a manually selected date in SQLite,
   confirming existing entries keep their original dates untouched.

CONNECTIONS:
- Depends on: `datetime`, `types.SimpleNamespace`, `pytest`, `flet`, `database`, `services`,
  `state`, `EditorView`, `utils.dates`.
- Used by: Run via `pytest -v`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import flet as ft
import pytest

from database import DatabaseManager, run_migrations
from database.repositories import (
    DraftRepository,
    EntryRepository,
    PromptRepository,
    SettingsRepository,
    TagRepository,
)
from services import BackupService, EntryService, SettingsService
from state.app_state import AppState, EditorLaunchArgs
from ui.views.editor_view import EditorView
from utils.dates import extract_calendar_date, format_date_chip


class FakePage:
    def __init__(self) -> None:
        self.views: list = []
        self.services: list = []
        self.dialogs: list = []

    def update(self) -> None:
        pass

    def show_dialog(self, d) -> None:
        self.dialogs.append(d)

    def pop_dialog(self) -> None:
        if self.dialogs:
            self.dialogs.pop()

    def run_task(self, fn):
        return None


def _wire_state(db_path: str | Path = ":memory:"):
    db = DatabaseManager(db_path)
    run_migrations(db)
    er, tr, dr, pr, sr = (
        EntryRepository(db),
        TagRepository(db),
        DraftRepository(db),
        PromptRepository(db),
        SettingsRepository(db),
    )
    es = EntryService(er, tr, dr, pr)
    ss = SettingsService(db, sr, er, tr)
    bs = BackupService(db, er)
    return db, AppState(es, ss, bs)


def _as_flet_utc_midnight(local_day: date) -> datetime:
    """Simulate Flet 1.2.2's MsgPack encoding: local midnight converted to UTC."""
    local_tz = datetime.now().astimezone().tzinfo
    local_midnight = datetime(local_day.year, local_day.month, local_day.day, 0, 0, tzinfo=local_tz)
    return local_midnight.astimezone(timezone.utc)


@pytest.mark.parametrize(
    "chosen",
    [
        date(2026, 12, 29),  # Reported case: must stay Dec 29 (not Dec 28)
        date(2026, 12, 28),  # Reported case: must stay Dec 28 (not Dec 27)
        date(2027, 1, 1),    # Year boundary: must stay Jan 1 (not Dec 31)
        date(2026, 12, 31),  # End of year
        date(2026, 3, 1),    # Month boundary (non-leap year)
        date(2024, 2, 29),   # Leap day
        date(2024, 3, 1),    # Day after leap day
    ],
)
def test_extract_calendar_date_preserves_exact_local_day(chosen: date):
    # 1) Date-only value stays untouched.
    assert extract_calendar_date(chosen) == chosen
    # 2) Naive datetime keeps its calendar date.
    assert extract_calendar_date(datetime(chosen.year, chosen.month, chosen.day, 0, 0)) == chosen
    # 3) UTC-normalized local midnight (exact payload Flet 1.2.2 sends!) recovers `chosen`.
    assert extract_calendar_date(_as_flet_utc_midnight(chosen)) == chosen


def test_editor_date_picker_preserves_ist_utc_midnight_and_persists(tmp_path: Path):
    """Simulate picking Dec 29, Dec 28, and Jan 1 in EditorView and reopening from SQLite."""
    db_file = tmp_path / "dates.db"
    db, state = _wire_state(db_file)
    try:
        # Existing entry retains its original date untouched.
        existing = state.entry_service.save_entry(
            entry_date="2026-12-20",
            title="Existing memory",
            content="Original date must never shift.",
        )

        page = FakePage()
        picker = ft.FilePicker()
        editor = EditorView(page, state, picker, EditorLaunchArgs(initial_date="2026-12-28"))
        editor._open_date_picker()
        dp = page.dialogs[-1]
        assert isinstance(dp, ft.DatePicker)
        # Ensure we send date-only values into Flutter's DatePicker.
        assert type(dp.value) is date
        assert type(dp.current_date) is date

        for target in (date(2026, 12, 29), date(2026, 12, 28), date(2027, 1, 1)):
            dp.value = _as_flet_utc_midnight(target)
            dp.on_change(SimpleNamespace(control=dp))
            assert editor.entry_date == target.isoformat()
            assert editor._date_text.value == format_date_chip(target.isoformat())

        # Pick Dec 29, save to SQLite, close and reopen DB.
        dp.value = _as_flet_utc_midnight(date(2026, 12, 29))
        dp.on_change(SimpleNamespace(control=dp))
        editor._title_field.value = "Year end page"
        editor._content_field.value = "Picked December 29 and saved."
        editor._save_entry()
        saved_id = editor.entry_id
        existing_id = existing.id
    finally:
        db.close()

    # Reopen from disk and confirm both entries kept their exact YYYY-MM-DD dates.
    db2, state2 = _wire_state(db_file)
    try:
        reopened = state2.entry_service.get_entry(saved_id)
        assert reopened is not None
        assert reopened.entry_date == "2026-12-29"
        # Reading View displays the exact same date.
        read_ed = EditorView(FakePage(), state2, ft.FilePicker(), EditorLaunchArgs(entry_id=saved_id, start_in_read_mode=True))
        assert read_ed.entry_date == "2026-12-29"
        assert read_ed._date_text.value == format_date_chip("2026-12-29")
        # Calendar lookup finds it under Dec 29 (NOT Dec 28).
        assert len(state2.entry_service.list_by_date("2026-12-29")) == 1
        assert len(state2.entry_service.list_by_date("2026-12-28")) == 0
        # Existing entry remained untouched.
        assert state2.entry_service.get_entry(existing_id).entry_date == "2026-12-20"
    finally:
        db2.close()
