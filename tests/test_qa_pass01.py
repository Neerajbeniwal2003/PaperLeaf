"""
MODULE OVERVIEW:
This file holds regression tests from Functional QA Pass 01 covering word counts,
draft persistence across restarts, unrelated-draft protection, SQLite CRUD persistence,
History filters/search escaping, Calendar date handling, and navigation.

WHAT THIS FILE DOES:
1. Provides `FakePage` (lightweight test double replacing Flet's live GUI window).
2. Reproduces the exact 13 saved words vs 31 draft words scenario and confirms truthful labels.
3. Verifies drafts survive closing/reopening a real temporary SQLite file (`tmp_path`).
4. Verifies unrelated drafts are never overwritten silently or wiped when saving another entry.
5. Verifies History literal `%`/`_` escaping, sort order, tag filter closure fix, and DatePicker types.

IMPORTANT COMPONENTS:
- FakePage: Captures dialogs, views, and update calls without launching a GUI.
- _wire_app: Builds a complete isolated Paperleaf instance (DB → Repos → Services → State → Router).

CONNECTIONS:
- Depends on: `pytest`, `flet`, `database`, `models`, `services`, `state`, `ui`, and `utils`.
- Used by: Run via `pytest -v`.
"""

from __future__ import annotations

from datetime import date, datetime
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
from models import EntryFilter
from services import BackupService, EntryService, SettingsService
from state.app_state import AppState, EditorLaunchArgs
from ui import router
from ui.views.editor_view import EditorView
from utils.text import count_words, format_word_count


# Lightweight stand-in for `ft.Page` so UI view classes can be tested without opening a window.
class FakePage:
    def __init__(self) -> None:
        self.views: list[ft.View] = []
        self.services: list = []
        self.dialogs: list = []
        self.on_view_pop = None
        self.on_app_lifecycle_state_change = None
        self.on_close = None
        self.updates = 0

    def update(self) -> None:
        self.updates += 1

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        if self.dialogs:
            self.dialogs.pop()

    def run_task(self, fn):
        return None


def _wire_app(db_path: str | Path = ":memory:"):
    """Assemble the real app layers against an isolated test DB path or `:memory:`."""
    db = DatabaseManager(db_path)
    run_migrations(db)
    er = EntryRepository(db)
    tr = TagRepository(db)
    dr = DraftRepository(db)
    pr = PromptRepository(db)
    sr = SettingsRepository(db)
    es = EntryService(er, tr, dr, pr)
    ss = SettingsService(db, sr, er, tr)
    bs = BackupService(db, er)
    state = AppState(es, ss, bs)
    page = FakePage()
    picker = ft.FilePicker()
    app_router = router.AppRouter(page, state, picker)
    app_router.start()
    return db, state, page, picker, app_router


def test_word_count_consistency_and_resume_draft_status():
    """Reproduces the exact 13 saved words vs 31 draft words scenario."""
    db, state, page, picker, app_router = _wire_app()
    try:
        saved_text = "the day is new the this is the first prompt in this diary"
        draft_text = (
            "the day is new the this is the first prompt in this diary "
            "this is the first day in the diary app of this shit cant wait to enable this diary\n"
        )
        assert count_words(saved_text) == 13
        assert count_words(draft_text) == 31
        assert format_word_count(0) == "0 words"
        assert format_word_count(1) == "1 word"
        assert format_word_count(13) == "13 words"
        assert format_word_count(31) == "31 words"

        entry = state.entry_service.save_entry(
            entry_date="2026-12-28",
            title="new day new world",
            content=saved_text,
        )
        assert entry.word_count == 13

        # User edits entry #1 without pressing Save.
        state.entry_service.save_draft(
            entry_id=entry.id,
            entry_date="2026-12-28",
            title="new day new world",
            content=draft_text,
            mood=None,
            tags=["new app", "new day"],
            prompt_id=None,
        )

        # Home stats & saved entry card reflect committed entry (13 words).
        assert state.entry_service.get_month_stats(2026, 12).total_words == 13
        app_router.switch_tab(0)
        home_text = str(app_router._home_view._body_list.controls)
        assert "13 words" in home_text
        assert "Resume unsaved edits · 31 words" in home_text

        # Resuming the draft MUST show 'Draft · 31 words', NEVER 'Saved · 31 words'.
        editor = EditorView(page, state, picker, EditorLaunchArgs(resume_draft=True))
        assert editor._resumed_draft is True
        assert editor._dirty is True
        assert editor._title_field.value == "new day new world"
        assert editor._content_field.value == draft_text
        assert editor._status_text.value == "Draft · 31 words"

        # Opening the saved entry directly prompts user instead of hiding the draft.
        page.dialogs.clear()
        app_router.open_editor(EditorLaunchArgs(entry_id=entry.id, start_in_read_mode=True))
        assert len(page.dialogs) == 1
        assert isinstance(page.dialogs[0], ft.AlertDialog)
        assert page.dialogs[0].title.value == "Unsaved draft found"
        assert "31 words" in page.dialogs[0].content.value
        assert "13 words" in page.dialogs[0].content.value

        # Saving the draft commits 31 words everywhere & clears the draft.
        editor._save_entry()
        assert state.entry_service.get_active_draft() is None
        assert state.entry_service.get_entry(entry.id).word_count == 31
        assert state.entry_service.get_month_stats(2026, 12).total_words == 31
    finally:
        db.close()


def test_draft_persists_across_reopen_and_title_only_draft(tmp_path: Path):
    """Verify drafts flush on app pause and title-only drafts survive pressing Back."""
    db_file = tmp_path / "qa_diary.db"

    # Session 1: create draft & flush on close/pause.
    db1, state1, page1, picker1, router1 = _wire_app(db_file)
    try:
        router1.open_editor(EditorLaunchArgs(initial_date="2026-12-28"))
        editor1 = router1._active_editor
        assert editor1 is not None
        editor1._title_field.value = "Evening tea thoughts"
        editor1._content_field.value = "Warm rain tapping softly outside."
        editor1._on_text_change()
        # Simulate Android pausing the app before the 1.2s debounce completes.
        router1._handle_lifecycle_change(SimpleNamespace(state=ft.AppLifecycleState.PAUSE))
    finally:
        db1.close()

    # Session 2: reopen fresh DB connection and verify draft survived.
    db2, state2, page2, picker2, router2 = _wire_app(db_file)
    try:
        draft = state2.entry_service.get_active_draft()
        assert draft is not None
        assert draft.title == "Evening tea thoughts"
        assert draft.content == "Warm rain tapping softly outside."

        resumed = EditorView(page2, state2, picker2, EditorLaunchArgs(resume_draft=True))
        assert resumed._title_field.value == "Evening tea thoughts"
        assert resumed._content_field.value == "Warm rain tapping softly outside."
        assert resumed._status_text.value == "Draft · 5 words"
    finally:
        db2.close()

    # Title-only draft must survive handle_back().
    db3, state3, page3, picker3, router3 = _wire_app(tmp_path / "title_only.db")
    try:
        router3.open_editor(EditorLaunchArgs(initial_date="2026-12-28"))
        ed = router3._active_editor
        assert ed is not None
        ed._title_field.value = "Only a title so far"
        ed._on_text_change()
        ed.handle_back()
        saved_draft = state3.entry_service.get_active_draft()
        assert saved_draft is not None
        assert saved_draft.title == "Only a title so far"
    finally:
        db3.close()


def test_unrelated_draft_not_overwritten_or_cleared():
    """Verify editing/saving Entry #2 or a new page never wipes Entry #1's pending draft."""
    db, state, page, picker, app_router = _wire_app()
    try:
        e1 = state.entry_service.save_entry(
            entry_date="2026-12-27", title="Entry 1", content="Original one"
        )
        e2 = state.entry_service.save_entry(
            entry_date="2026-12-28", title="Entry 2", content="Original two"
        )
        # Save draft for Entry 1.
        state.entry_service.save_draft(
            entry_id=e1.id,
            entry_date="2026-12-27",
            title="Entry 1",
            content="Draft words for entry one",
            mood=None,
            tags=[],
            prompt_id=None,
        )

        # Saving Entry 2 must NOT clear Entry 1's draft.
        state.entry_service.save_entry(
            entry_id=e2.id,
            entry_date="2026-12-28",
            title="Entry 2",
            content="Updated entry two",
        )
        draft = state.entry_service.get_active_draft()
        assert draft is not None
        assert draft.entry_id == e1.id
        assert draft.content == "Draft words for entry one"

        # Editing a new page must NOT silently overwrite Entry 1's draft on background flush.
        app_router.open_editor(EditorLaunchArgs(initial_date="2026-12-28"))
        ed = app_router._active_editor
        assert ed is not None
        ed._content_field.value = "New unrelated thought"
        ed._on_text_change()
        ed.flush_draft()
        assert state.entry_service.get_active_draft().entry_id == e1.id

        # Pressing Back prompts user before replacing unrelated draft.
        page.dialogs.clear()
        ed.handle_back()
        assert len(page.dialogs) == 1
        assert page.dialogs[0].title.value == "Replace existing draft?"
        # Existing draft stays intact until confirmed.
        assert state.entry_service.get_active_draft().entry_id == e1.id
    finally:
        db.close()


def test_entry_operations_persist_to_sqlite(tmp_path: Path):
    """Verify Create, Favorite, Edit, and Delete persist across closing and reopening SQLite."""
    db_path = tmp_path / "crud.db"
    db, state, page, picker, app_router = _wire_app(db_path)
    try:
        # Create.
        e = state.entry_service.save_entry(
            entry_date="2026-12-28",
            title="Cozy afternoon",
            content="Made spiced chai and listened to soft acoustic music.",
            mood="peaceful",
            tags=["Tea", "Music"],
            is_favorite=False,
        )
        # Toggle favorite.
        state.entry_service.toggle_favorite(e.id, True)
        # Edit.
        state.entry_service.save_entry(
            entry_id=e.id,
            entry_date="2026-12-28",
            title="Cozy afternoon updated",
            content="Made spiced chai and read two calm chapters.",
            mood="grateful",
            tags=["Tea", "Books"],
            is_favorite=True,
        )
        eid = e.id
    finally:
        db.close()

    # Reopen and verify persistence.
    db2, state2, *_ = _wire_app(db_path)
    try:
        reloaded = state2.entry_service.get_entry(eid)
        assert reloaded is not None
        assert reloaded.title == "Cozy afternoon updated"
        assert reloaded.mood == "grateful"
        assert reloaded.is_favorite is True
        assert reloaded.tags == ["Books", "Tea"]
        assert reloaded.word_count == 8

        state2.entry_service.delete_entry(eid)
        assert state2.entry_service.get_entry(eid) is None
        assert state2.entry_service.list_tags() == []
    finally:
        db2.close()


def test_history_filters_search_sort_and_tag_closure():
    """Verify escaped LIKE search, sorting, facets, and History tag-sheet closure fix."""
    db, state, page, picker, app_router = _wire_app()
    try:
        state.entry_service.save_entry(
            entry_date="2026-12-25",
            title="Holiday morning",
            content="100% peaceful energy with family_time.",
            mood="happy",
            tags=["Family", "Winter"],
            is_favorite=True,
        )
        state.entry_service.save_entry(
            entry_date="2026-12-26",
            title="Rainy walk",
            content="Quiet umbrella walk through wet leaves.",
            mood="peaceful",
            tags=["Rain"],
            is_favorite=False,
        )

        # Literal % and _ in search must NOT act as SQL wildcards.
        assert state.entry_service.count_filtered(EntryFilter(search_query="100%")) == 1
        assert state.entry_service.count_filtered(EntryFilter(search_query="family_time")) == 1
        assert state.entry_service.count_filtered(EntryFilter(search_query="familyXtime")) == 0

        # Sort newest vs oldest.
        newest = state.entry_service.list_filtered(EntryFilter(sort_order="newest"))
        oldest = state.entry_service.list_filtered(EntryFilter(sort_order="oldest"))
        assert newest[0].entry_date == "2026-12-26"
        assert oldest[0].entry_date == "2026-12-25"

        # Favorites, mood, and tag filters.
        assert state.entry_service.count_filtered(EntryFilter(favorite_only=True)) == 1
        assert state.entry_service.count_filtered(EntryFilter(mood="peaceful")) == 1
        assert state.entry_service.count_filtered(EntryFilter(tag_name="rain")) == 1
        assert state.entry_service.count_filtered(EntryFilter(search_query="nonexistent")) == 0

        # Verify tag filter sheet closure captures each tag's own selected state.
        hv = app_router._history_view
        hv._tag_filter = "winter"
        hv._tag_filter_display = "Winter"
        page.dialogs.clear()
        hv._open_tag_filter_sheet()
        sheet = page.dialogs[-1]
        # Inside sheet: [handle, header_row, items_column].
        tag_items = sheet.content.content.controls[2].controls
        assert len(tag_items) == 3
        # Click the first tag (not selected) — must select it, NOT clear filter!
        first_tag_text = tag_items[0].content.controls[0].value.lstrip("#").lower()
        assert first_tag_text != "winter"
        tag_items[0].on_click(None)
        assert hv._tag_filter == first_tag_text
        assert hv._tag_filter_display.lower() == first_tag_text
    finally:
        db.close()


def test_calendar_and_datepicker_and_navigation():
    """Verify Calendar summaries, DatePicker date/datetime handling, and bottom tab switching."""
    db, state, page, picker, app_router = _wire_app()
    try:
        # Future date entry from Calendar must not crash DatePicker.
        future_iso = "2026-12-31"
        state.entry_service.save_entry(
            entry_date=future_iso,
            title="New Year Eve",
            content="Looking forward to a calm new year.",
            mood="inspired",
        )
        cal = app_router._calendar_view
        cal._year, cal._month = 2026, 12
        cal._select_date(date(2026, 12, 31))
        summaries = state.entry_service.get_calendar_summaries(2026, 12)
        assert summaries[future_iso].entry_count == 1
        assert summaries[future_iso].primary_mood == "inspired"

        # Verify Editor DatePicker handles both date and datetime without AttributeError.
        app_router.open_editor(EditorLaunchArgs(initial_date=future_iso))
        ed = app_router._active_editor
        assert ed is not None
        page.dialogs.clear()
        ed._open_date_picker()
        dp = page.dialogs[-1]
        assert isinstance(dp, ft.DatePicker)
        assert dp.last_date >= date(2026, 12, 31)
        # Simulate `datetime.date` object.
        dp.value = date(2026, 12, 20)
        dp.on_change(SimpleNamespace(control=dp))
        assert ed.entry_date == "2026-12-20"
        # Simulate `datetime.datetime` object.
        dp.value = datetime(2026, 12, 22, 18, 30)
        dp.on_change(SimpleNamespace(control=dp))
        assert ed.entry_date == "2026-12-22"

        # Navigate across all 4 bottom nav destinations cleanly.
        for idx in (0, 1, 2, 3, 0):
            app_router.switch_tab(idx)
            assert state.active_tab == idx
            assert app_router._nav_bar.selected_index == idx
            assert app_router._fab.visible is (idx == 0)
    finally:
        db.close()
