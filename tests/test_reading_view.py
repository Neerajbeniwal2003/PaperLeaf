"""
MODULE OVERVIEW:
This file holds regression tests preventing the Android invisible-body bug caused by
passing line spacing to `ft.Text(height=...)` instead of `style=ft.TextStyle(height=...)`.

WHAT THIS FILE DOES:
1. Parametrizes Reading View tests across 0, 1, 50, 339, and 1,000-word entries.
2. Confirms `_read_body.height` is always `None` (no pixel box clipping) while `style.height` is `1.65`.
3. Walks every `ft.Text` inside `entry_card` and `prompt_card` to ensure none set `LayoutControl.height`.

IMPORTANT COMPONENTS:
- _walk_controls: Recursively traverses a Flet control tree.
- test_reading_view_renders_full_body_without_pixel_height_clip.
- test_cards_text_controls_never_set_layout_height_for_line_spacing.

CONNECTIONS:
- Depends on: `flet`, `pytest`, `database`, `models`, `services`, `state`, `cards`, `EditorView`, `utils`.
- Used by: Run via `pytest -v`.
"""

from __future__ import annotations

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
from models import WritingPrompt
from services import BackupService, EntryService, SettingsService
from state.app_state import AppState, EditorLaunchArgs
from ui.components.cards import entry_card, prompt_card
from ui.views.editor_view import EditorView
from utils.text import count_words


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


def _make_state():
    """Create a fresh in-memory `AppState` for isolated UI control assertions."""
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
    return db, AppState(es, ss, bs)


def _walk_controls(ctrl):
    """Generator yielding a Flet control and all nested child controls recursively."""
    yield ctrl
    for attr in ("content", "controls", "leading", "title", "subtitle", "trailing"):
        child = getattr(ctrl, attr, None)
        if isinstance(child, list):
            for c in child:
                if c is not None:
                    yield from _walk_controls(c)
        elif child is not None and isinstance(child, ft.Control):
            yield from _walk_controls(child)


# `@pytest.mark.parametrize` runs this test function once for each listed word count.
@pytest.mark.parametrize("word_total", [0, 1, 50, 339, 1000])
def test_reading_view_renders_full_body_without_pixel_height_clip(word_total: int):
    """Ensure Reading View preserves full untruncated text and leaves `ft.Text.height` as `None`."""
    db, state = _make_state()
    try:
        page = FakePage()
        picker = ft.FilePicker()

        if word_total == 0:
            editor = EditorView(
                page,
                state,
                picker,
                EditorLaunchArgs(initial_date="2026-12-28"),
            )
            assert editor._read_body.height is None
            assert editor._read_body.style is not None
            assert editor._read_body.style.height == 1.65
            assert editor._read_body.value == ""
            return

        body = " ".join(f"word{i}" for i in range(1, word_total + 1))
        assert count_words(body) == word_total
        entry = state.entry_service.save_entry(
            entry_date="2026-12-28",
            title="another one" if word_total == 339 else f"{word_total}-word test",
            content=body,
        )

        editor = EditorView(
            page,
            state,
            picker,
            EditorLaunchArgs(entry_id=entry.id, start_in_read_mode=True),
        )
        assert editor.read_mode is True
        assert editor._read_area.visible is True
        assert editor._edit_area.visible is False
        assert editor._read_body.value == body
        assert editor._read_body.height is None  # Must NEVER use LayoutControl pixel height!
        assert editor._read_body.style is not None
        assert editor._read_body.style.height == 1.65
        assert isinstance(editor._scroll_body, ft.ListView)
        assert editor._scroll_body.expand is True
        assert editor._read_title.value == entry.title
    finally:
        db.close()


def test_cards_text_controls_never_set_layout_height_for_line_spacing():
    """Guard against accidentally passing `height=1.x` directly to `ft.Text` in card components."""
    db, state = _make_state()
    try:
        entry = state.entry_service.save_entry(
            entry_date="2026-12-28",
            title="another one",
            content="A calm cup of warm tea beside the rainy window this afternoon.",
        )
        card = entry_card(entry, on_tap=lambda _: None)
        pcard = prompt_card(
            WritingPrompt(id=1, text="What brought you peace today?", category="calm"),
            on_write=lambda _: None,
            on_shuffle=lambda: None,
        )
        for root in (card, pcard):
            for ctrl in _walk_controls(root):
                if isinstance(ctrl, ft.Text):
                    assert ctrl.height is None, (
                        f"ft.Text({ctrl.value!r}) has LayoutControl.height={ctrl.height}; "
                        "use style=ft.TextStyle(height=...) for line spacing!"
                    )
    finally:
        db.close()
