"""
MODULE OVERVIEW:
Unit tests for Paperleaf Quick Write widget deep-link routing inside `AppRouter`.

WHAT THIS FILE DOES:
1. Verifies `is_quick_write_route()` recognizes widget URIs/paths and ignores normal routes.
2. Verifies normal launches open Home without pushing `/editor`.
3. Verifies cold-start widget launch opens a fresh blank Editor for today without
   creating a DB row or overwriting existing entries/unsaved drafts.
4. Verifies warm-launch widget tap while viewing a tab opens a fresh blank Editor,
   and while editing a dirty entry preserves that entry intact.
5. Verifies PIN-locked widget launches wait until unlock, then open a blank Editor.

CONNECTIONS:
- Depends on: `types.SimpleNamespace`, `flet`, `database`, `services`, `state`, `ui.router`.
- Used by: Run via `pytest -v`.
"""

from __future__ import annotations

from types import SimpleNamespace

import flet as ft

from database import DatabaseManager, run_migrations
from database.repositories import (
    DraftRepository,
    EntryRepository,
    PromptRepository,
    SettingsRepository,
    TagRepository,
)
from services import BackupService, EntryService, LockService, SettingsService
from state.app_state import AppState, EditorLaunchArgs
from ui.router import AppRouter, is_quick_write_route
from utils.dates import today_iso


class FakePage:
    def __init__(self, route: str = "/") -> None:
        self.route = route
        self.views: list[ft.View] = []
        self.services: list = []
        self.dialogs: list = []
        self.on_view_pop = None
        self.on_route_change = None
        self.on_app_lifecycle_state_change = None
        self.on_close = None

    def update(self) -> None:
        pass

    def show_dialog(self, d) -> None:
        self.dialogs.append(d)

    def pop_dialog(self) -> None:
        if self.dialogs:
            self.dialogs.pop()

    def run_task(self, fn):
        return None


def _make_app(route: str = "/", pin: str | None = None):
    db = DatabaseManager(":memory:")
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
    if pin:
        h, s = LockService.hash_pin(pin)
        ss.save_pin(h, s)
    state = AppState(es, ss, bs)
    page = FakePage(route=route)
    picker = ft.FilePicker()
    router = AppRouter(page, state, picker)
    return db, state, page, router


def test_is_quick_write_route():
    assert is_quick_write_route("/quickwrite") is True
    assert is_quick_write_route("/quickwrite/") is True
    assert is_quick_write_route("paperleaf://quickwrite/quickwrite") is True
    assert is_quick_write_route("paperleaf://quickwrite") is True
    assert is_quick_write_route("/") is False
    assert is_quick_write_route("") is False
    assert is_quick_write_route(None) is False
    assert is_quick_write_route("/settings") is False


def test_normal_launch_opens_home_only():
    db, state, page, router = _make_app(route="/")
    try:
        router.start()
        assert len(page.views) == 1
        assert page.views[0].route == "/"
        assert router._active_editor is None
    finally:
        db.close()


def test_cold_start_quick_write_opens_blank_editor_without_touching_db():
    db, state, page, router = _make_app(route="/quickwrite")
    try:
        # Existing saved entry and draft must remain untouched.
        existing = state.entry_service.save_entry(
            entry_date="2026-12-20", title="Keep me", content="Saved entry."
        )
        state.entry_service.save_draft(
            entry_id=existing.id,
            entry_date="2026-12-20",
            title="Keep me",
            content="Unsaved draft words",
            mood=None,
            tags=[],
            prompt_id=None,
        )

        router.start()
        assert len(page.views) == 2
        assert page.views[-1].route == "/editor"
        ed = router._active_editor
        assert ed is not None
        assert ed.entry_id is None
        assert ed.read_mode is False
        assert ed._title_field.value == ""
        assert ed._content_field.value == ""
        assert ed.entry_date == today_iso()
        # No new DB entry created just from tapping the widget.
        assert state.entry_service.get_month_stats().entry_count == 1
        # Existing draft preserved completely.
        draft = state.entry_service.get_active_draft()
        assert draft is not None
        assert draft.content == "Unsaved draft words"
    finally:
        db.close()


def test_warm_launch_quick_write_protects_dirty_editor():
    db, state, page, router = _make_app(route="/")
    try:
        router.start()
        router.switch_tab(2)  # Calendar
        # Warm widget tap while on Calendar opens blank Editor.
        router._handle_route_change(SimpleNamespace(route="paperleaf://quickwrite/quickwrite"))
        assert router._active_editor is not None
        ed = router._active_editor
        ed._content_field.value = "Writing something important"
        ed._on_text_change()
        assert ed._dirty is True

        # A second widget tap must NOT wipe or duplicate the active dirty editor!
        router._handle_route_change(SimpleNamespace(route="/quickwrite"))
        assert router._active_editor is ed
        assert ed._content_field.value == "Writing something important"
        assert len(page.views) == 2
    finally:
        db.close()


def test_pin_locked_quick_write_defers_until_unlock():
    db, state, page, router = _make_app(route="/quickwrite", pin="2580")
    try:
        router.start()
        # Must show lock gate first — never bypass passcode protection!
        assert len(page.views) == 1
        assert page.views[0].route == "/lock"
        assert router._pending_quick_write is True

        # Unlocking transitions straight into a fresh blank Editor page.
        router._unlock_and_show_app()
        assert len(page.views) == 2
        assert page.views[-1].route == "/editor"
        assert router._active_editor is not None
        assert router._active_editor.entry_id is None
        assert router._pending_quick_write is False
    finally:
        db.close()
