"""
MODULE OVERVIEW:
This file implements Screen 2 (Diary Writing Editor & Reading View) — Paperleaf's
distraction-free full-screen sanctuary for writing, reading, editing, exporting,
and deleting a single diary entry.

WHAT THIS FILE DOES:
1. Opens in one of three modes: blank new page, resumed uncommitted draft (`Draft · N words`),
   or existing saved entry (calm Reading View with an "Edit entry" button).
2. Updates live word count on every keystroke via `count_words()` + `format_word_count()`.
3. Auto-saves unsaved edits to `active_draft` 1.2 seconds after typing pauses (`_autosave_after_delay`),
   and immediately flushes drafts on app pause/close (`flush_draft`) without clobbering unrelated drafts.
4. Supports editable entry date (`ft.DatePicker`), 7 moods (`show_mood_picker_sheet`),
   custom tags (`show_tag_picker_sheet`), favorite star toggle, Reading/Edit menu toggle,
   single-entry Markdown export (`ft.FilePicker`), and confirmed deletion.

DATA JOURNEY WHEN USER TAPS "SAVE":
1. `_save_btn` receives click → calls `_save_entry()`.
2. Pending auto-draft timer task is cancelled so it can't re-create a draft after saving.
3. `_save_entry()` reads `_title_field.value`, `_content_field.value`, `entry_date`, `mood`, `tags`, etc.
4. `EntryService.save_entry()` validates non-empty content, normalizes mood/tags, computes `word_count`.
5. `EntryRepository.create()` or `.update()` runs parameterized SQL inside an atomic transaction.
6. `EntryService` clears `active_draft` ONLY if it belonged to this same entry.
7. Toast confirms save, and `state.navigate_back()` pops `/editor` and refreshes the origin tab.

IMPORTANT COMPONENTS:
- EditorView._load_initial_state: Loads draft, saved entry, or prompt context.
- EditorView._status_label / _apply_mode_ui: Switches truthfully between Draft/Editing/Saved/Read modes.
- EditorView._on_text_change / _schedule_autosave / _persist_draft / flush_draft: Draft safety.
- EditorView._save_entry / _confirm_delete / _export_single_entry / handle_back: Core actions.

CONNECTIONS:
- Depends on: `asyncio`, `datetime`, `flet`, `models`, `AppState`, `EditorLaunchArgs`,
  `ui.components`, `ui.theme`, `utils.dates`, and `utils.text`.
- Used by: `AppRouter` (`src/ui/router.py`), `test_qa_pass01.py`, and `test_reading_view.py`.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from typing import Optional

import flet as ft

from models import Entry, WritingPrompt
from models.mood import get_mood
from state.app_state import AppState, EditorLaunchArgs
from ui.components.buttons import primary_button
from ui.components.chips import mood_pill, tag_badge
from ui.components.dialogs import (
    show_confirm_dialog,
    show_mood_picker_sheet,
    show_tag_picker_sheet,
)
from ui.theme import Colors, Fonts, Radii, Spacing, show_toast
from utils.dates import extract_calendar_date, format_date_chip, parse_iso_date, today_iso
from utils.text import count_words, format_word_count


class EditorView:
    def __init__(
        self,
        page: ft.Page,
        state: AppState,
        file_picker: ft.FilePicker,
        launch_args: EditorLaunchArgs,
    ) -> None:
        self.page = page
        self.state = state
        self._file_picker = file_picker
        # Local shorthand reference to `EntryService` to keep calls concise.
        self._svc = state.entry_service

        # Working editor state (kept in memory until Save or auto-draft writes to SQLite).
        self.entry_id: Optional[int] = None
        self.entry_date: str = launch_args.initial_date or today_iso()
        self.mood: Optional[str] = None
        self.tags: list[str] = []
        self.is_favorite: bool = False
        self.prompt_id: Optional[int] = launch_args.prompt_id
        self.prompt: Optional[WritingPrompt] = None
        self.read_mode: bool = False
        # Snapshot tuple of `(date, title, content, mood, tags)` used to detect unsaved edits.
        self._initial_snapshot: tuple = ()
        self._dirty: bool = False
        # True only when this editor session restored uncommitted text from `active_draft`.
        # Prevents the top bar from falsely saying "Saved" before the user taps Save.
        self._resumed_draft: bool = False
        # Background asyncio task handle for debounced auto-draft saving.
        self._draft_task: Optional[asyncio.Task] = None
        self._saved_once: bool = False

        # Populate working state from draft, existing entry, or prompt link.
        self._load_initial_state(launch_args)

        # --- Top bar controls ---
        self._status_text = ft.Text(
            self._status_label(),
            font_family=Fonts.SANS_MEDIUM,
            size=12,
            color=Colors.TEXT_MUTED,
        )
        self._fav_btn = ft.IconButton(
            icon=ft.Icons.STAR_ROUNDED if self.is_favorite else ft.Icons.STAR_OUTLINE_ROUNDED,
            icon_color=Colors.SECONDARY if self.is_favorite else Colors.TEXT_SECONDARY,
            icon_size=22,
            tooltip="Favorite",
            on_click=self._toggle_favorite,
        )
        # ft.PopupMenuButton: Three-dot overflow menu for Reading/Edit toggle, Export, and Delete.
        self._menu_btn = ft.PopupMenuButton(
            icon=ft.Icons.MORE_VERT_ROUNDED,
            icon_color=Colors.TEXT_SECONDARY,
            items=self._build_menu_items(),
        )

        # --- Date selector chip ---
        self._date_text = ft.Text(
            format_date_chip(self.entry_date),
            font_family=Fonts.SANS_MEDIUM,
            size=13,
            color=Colors.TEXT_PRIMARY,
        )
        self._date_chip = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.CALENDAR_TODAY_ROUNDED, size=14, color=Colors.PRIMARY),
                    self._date_text,
                    ft.Icon(ft.Icons.ARROW_DROP_DOWN_ROUNDED, size=18, color=Colors.TEXT_MUTED),
                ],
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=Colors.SURFACE_MUTED,
            border=ft.Border.all(1, Colors.BORDER),
            border_radius=Radii.PILL,
            padding=ft.Padding.symmetric(horizontal=12, vertical=7),
            ink=True,
            on_click=self._open_date_picker,
        )

        # --- Title & Body input fields (Edit Mode) ---
        # `ft.NoInputBorder()` creates a clean borderless stationery look (replaces deprecated `InputBorder.NONE`).
        self._title_field = ft.TextField(
            value="",
            hint_text="Title (optional)",
            hint_style=ft.TextStyle(
                font_family=Fonts.SERIF_REGULAR,
                size=22,
                color=Colors.TEXT_MUTED,
            ),
            text_style=ft.TextStyle(
                font_family=Fonts.SERIF_SEMIBOLD,
                size=22,
                color=Colors.TEXT_PRIMARY,
            ),
            border=ft.NoInputBorder(),
            cursor_color=Colors.PRIMARY,
            content_padding=ft.Padding.symmetric(vertical=4),
            on_change=self._on_text_change,
        )

        # Honor the user's Settings choices for Editor typeface (Sans vs Serif) and size scale.
        editor_font = (
            Fonts.SERIF_REGULAR
            if state.settings.editor_font == "serif"
            else Fonts.SANS_REGULAR
        )
        editor_size = state.body_font_size(16.0)

        self._content_field = ft.TextField(
            value="",
            hint_text="Begin writing your thoughts…",
            hint_style=ft.TextStyle(
                font_family=editor_font,
                size=editor_size,
                color=Colors.TEXT_MUTED,
            ),
            text_style=ft.TextStyle(
                font_family=editor_font,
                size=editor_size,
                color=Colors.TEXT_PRIMARY,
                # Line-height multiplier (1.62×) is valid inside `ft.TextStyle`.
                height=1.62,
            ),
            border=ft.NoInputBorder(),
            cursor_color=Colors.PRIMARY,
            multiline=True,
            min_lines=12,
            # `max_lines=None` allows the editor to expand vertically without clipping long entries.
            max_lines=None,
            content_padding=ft.Padding.symmetric(vertical=6),
            on_change=self._on_text_change,
        )

        # Prefill text fields with loaded draft or saved entry data.
        self._title_field.value = self._loaded_title
        self._content_field.value = self._loaded_content

        # --- Read-mode text controls (Reading View) ---
        self._read_title = ft.Text(
            "",
            font_family=Fonts.SERIF_SEMIBOLD,
            size=23,
            color=Colors.TEXT_PRIMARY,
        )
        # IMPORTANT FLET FIX:
        # Line spacing (`height=1.65`) MUST be inside `style=ft.TextStyle(...)`.
        # Passing `height=1.65` directly on `ft.Text(...)` sets `LayoutControl.height`
        # to 1.65 logical pixels, making the entire entry body invisible on Android!
        self._read_body = ft.Text(
            "",
            style=ft.TextStyle(
                font_family=editor_font,
                size=editor_size,
                color=Colors.TEXT_PRIMARY,
                height=1.65,
            ),
            # Lets users long-press and copy passages of their diary in Reading View.
            selectable=True,
        )

        self._prompt_container = ft.Container(visible=False)
        self._meta_tags_row = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self._mood_chip_host = ft.Container()
        self._save_btn = primary_button(
            "Save",
            on_click=self._save_entry,
            height=42,
            # Keep Save disabled until the body contains non-whitespace text.
            disabled=not bool(self._loaded_content.strip()),
        )
        self._edit_mode_btn = primary_button(
            "Edit entry",
            on_click=lambda _: self._set_read_mode(False),
            icon=ft.Icons.EDIT_OUTLINED,
            height=42,
        )

        # Toggle visibility between `_edit_area` and `_read_area` depending on `self.read_mode`.
        self._edit_area = ft.Column(
            controls=[
                self._title_field,
                ft.Divider(height=1, color=Colors.BORDER_SUBTLE),
                self._content_field,
            ],
            spacing=8,
        )
        self._read_area = ft.Column(
            controls=[
                self._read_title,
                ft.Divider(height=1, color=Colors.BORDER_SUBTLE),
                self._read_body,
            ],
            spacing=12,
        )

        # `ft.ListView` gives its children unbounded vertical height so long entries scroll smoothly
        # both in Reading View and above the Android soft keyboard in Edit Mode.
        self._scroll_body = ft.ListView(
            expand=True,
            spacing=14,
            padding=ft.Padding.only(
                left=Spacing.SCREEN_X,
                right=Spacing.SCREEN_X,
                top=12,
                bottom=28,
            ),
            controls=[
                ft.Row(
                    controls=[self._date_chip],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                self._prompt_container,
                self._edit_area,
                self._read_area,
                self._meta_tags_row,
            ],
        )

        self._bottom_bar = ft.Container(
            bgcolor=Colors.SURFACE_CARD,
            border=ft.Border.only(top=ft.BorderSide(1, Colors.BORDER_SUBTLE)),
            padding=ft.Padding.symmetric(horizontal=Spacing.LG, vertical=10),
        )

        self._top_bar = ft.Container(
            content=ft.Row(
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.ARROW_BACK_ROUNDED,
                        icon_color=Colors.TEXT_PRIMARY,
                        tooltip="Back",
                        on_click=self.handle_back,
                    ),
                    ft.Container(content=self._status_text, expand=True),
                    self._fav_btn,
                    self._menu_btn,
                ],
                spacing=2,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=Colors.SURFACE_CARD,
            border=ft.Border.only(bottom=ft.BorderSide(1, Colors.BORDER_SUBTLE)),
            padding=ft.Padding.symmetric(horizontal=6, vertical=4),
        )

        self.root = ft.SafeArea(
            expand=True,
            content=ft.Column(
                controls=[
                    self._top_bar,
                    ft.Container(
                        content=self._scroll_body,
                        bgcolor=Colors.SURFACE_CARD,
                        expand=True,
                    ),
                    self._bottom_bar,
                ],
                spacing=0,
                expand=True,
            ),
        )

        # Record the baseline snapshot AFTER filling fields so unchanged entries aren't flagged dirty.
        self._initial_snapshot = self._snapshot()
        # A resumed draft IS dirty relative to the saved database, so reflect that truthfully right away.
        if self._resumed_draft:
            self._dirty = True
            self._status_text.value = self._status_label()
        self._refresh_prompt_box()
        self._refresh_tags_and_mood()
        self._apply_mode_ui()

    def _load_initial_state(self, args: EditorLaunchArgs) -> None:
        """Load initial editor fields from either `active_draft`, a saved `Entry`, or a prompt."""
        self._loaded_title = ""
        self._loaded_content = ""

        if args.resume_draft:
            draft = self._svc.get_active_draft()
            if draft:
                self.entry_id = draft.entry_id
                self.entry_date = draft.entry_date
                self._loaded_title = draft.title or ""
                self._loaded_content = draft.content or ""
                self.mood = draft.mood
                self.tags = list(draft.tags)
                self.prompt_id = draft.prompt_id
                # Pull favorite state from the underlying saved entry when resuming edits to it.
                if self.entry_id:
                    existing = self._svc.get_entry(self.entry_id)
                    if existing:
                        self.is_favorite = existing.is_favorite
                self.prompt = self._svc.get_prompt(self.prompt_id)
                self.read_mode = False
                self._resumed_draft = True
                return

        if args.entry_id is not None:
            entry: Optional[Entry] = self._svc.get_entry(args.entry_id)
            if entry:
                self.entry_id = entry.id
                self.entry_date = entry.entry_date
                self._loaded_title = entry.title or ""
                self._loaded_content = entry.content
                self.mood = entry.mood
                self.tags = list(entry.tags)
                self.is_favorite = entry.is_favorite
                self.prompt_id = entry.prompt_id
                self.prompt = self._svc.get_prompt(entry.prompt_id)
                self.read_mode = args.start_in_read_mode
                return

        if args.prompt_id is not None:
            self.prompt = self._svc.get_prompt(args.prompt_id)

    def _build_menu_items(self) -> list[ft.PopupMenuItem]:
        """Build the overflow menu items based on current mode and whether the entry is saved."""
        items: list[ft.PopupMenuItem] = [
            ft.PopupMenuItem(
                icon=ft.Icons.EDIT_OUTLINED if self.read_mode else ft.Icons.MENU_BOOK_OUTLINED,
                content="Edit mode" if self.read_mode else "Reading view",
                on_click=lambda _: self._set_read_mode(not self.read_mode),
            ),
        ]
        # Only show Export and Delete for entries that already exist in SQLite.
        if self.entry_id is not None:
            items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.DOWNLOAD_OUTLINED,
                    content="Export as Markdown",
                    on_click=self._export_single_entry,
                )
            )
            # Empty PopupMenuItem renders a thin divider line inside the menu.
            items.append(ft.PopupMenuItem())
            items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                    content="Delete entry",
                    on_click=self._confirm_delete,
                )
            )
        return items

    def _snapshot(self) -> tuple:
        """Return an immutable snapshot of editable fields to compare against `_initial_snapshot`."""
        return (
            self.entry_date,
            (self._title_field.value or "").strip(),
            (self._content_field.value or "").strip(),
            self.mood,
            tuple(self.tags),
        )

    def _status_label(self) -> str:
        """Build the truthful top-bar status + live word count string."""
        content = self._loaded_content
        if hasattr(self, "_content_field"):
            content = self._content_field.value or ""
        word_str = format_word_count(count_words(content))
        if self._resumed_draft and not self._saved_once:
            return f"Draft · {word_str}"
        if self.read_mode:
            return f"Editing · {word_str}" if self._dirty else word_str
        if self._dirty:
            return f"Editing · {word_str}"
        if self._saved_once or self.entry_id is not None:
            return f"Saved · {word_str}"
        return f"New page · {word_str}"

    def _apply_mode_ui(self) -> None:
        """Synchronize visible widgets, read-view text, menu items, and bottom bar with `read_mode`."""
        self._edit_area.visible = not self.read_mode
        self._read_area.visible = self.read_mode
        self._date_chip.disabled = self.read_mode

        title_val = (self._title_field.value or "").strip()
        self._read_title.value = title_val or "Untitled entry"
        self._read_body.value = self._content_field.value or ""
        self._status_text.value = self._status_label()
        self._menu_btn.items = self._build_menu_items()

        if self.read_mode:
            self._bottom_bar.content = ft.Row(
                controls=[
                    ft.Text(
                        format_date_chip(self.entry_date),
                        font_family=Fonts.SANS_MEDIUM,
                        size=12.5,
                        color=Colors.TEXT_MUTED,
                    ),
                    self._edit_mode_btn,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        else:
            self._bottom_bar.content = ft.Row(
                controls=[
                    ft.Row(
                        controls=[
                            self._mood_chip_host,
                            ft.Container(
                                content=ft.Row(
                                    controls=[
                                        ft.Icon(ft.Icons.TAG_ROUNDED, size=15, color=Colors.PRIMARY),
                                        ft.Text(
                                            f"{len(self.tags)}" if self.tags else "Tags",
                                            font_family=Fonts.SANS_MEDIUM,
                                            size=12.5,
                                            color=Colors.TEXT_PRIMARY,
                                        ),
                                    ],
                                    spacing=4,
                                    tight=True,
                                ),
                                bgcolor=Colors.SURFACE_MUTED,
                                border=ft.Border.all(1, Colors.BORDER),
                                border_radius=Radii.PILL,
                                padding=ft.Padding.symmetric(horizontal=11, vertical=7),
                                ink=True,
                                on_click=self._open_tag_picker,
                            ),
                        ],
                        spacing=8,
                    ),
                    self._save_btn,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )

    def _set_read_mode(self, enabled: bool) -> None:
        """Toggle between serene Reading View and active Edit Mode."""
        if enabled and not (self._content_field.value or "").strip():
            return
        self.read_mode = enabled
        self._apply_mode_ui()
        self._refresh_tags_and_mood()
        self.page.update()

    def _refresh_prompt_box(self) -> None:
        """Display or hide the subtle linked daily prompt quote above the title."""
        if not self.prompt:
            self._prompt_container.visible = False
            return
        self._prompt_container.visible = True
        self._prompt_container.content = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(width=3, bgcolor=Colors.SECONDARY, border_radius=4),
                    ft.Text(
                        f"“{self.prompt.text}”",
                        font_family=Fonts.SERIF_ITALIC,
                        size=13.5,
                        color=Colors.TEXT_SECONDARY,
                        expand=True,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE_ROUNDED,
                        icon_size=16,
                        icon_color=Colors.TEXT_MUTED,
                        visible=not self.read_mode,
                        on_click=self._dismiss_prompt,
                    ),
                ],
                spacing=10,
                intrinsic_height=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=Colors.SURFACE_MUTED,
            border_radius=Radii.BUTTON,
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
        )

    def _dismiss_prompt(self, _=None) -> None:
        self.prompt = None
        self.prompt_id = None
        self._refresh_prompt_box()
        self.page.update()

    def _refresh_tags_and_mood(self) -> None:
        """Sync the bottom-bar Mood chip and the inline list of attached tag/mood pills."""
        mood_opt = get_mood(self.mood)
        if mood_opt:
            self._mood_chip_host.content = ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Container(width=8, height=8, border_radius=99, bgcolor=mood_opt.color),
                        ft.Text(
                            mood_opt.label,
                            font_family=Fonts.SANS_MEDIUM,
                            size=12.5,
                            color=Colors.TEXT_PRIMARY,
                        ),
                    ],
                    spacing=6,
                    tight=True,
                ),
                bgcolor=mood_opt.soft_bg,
                border=ft.Border.all(1, mood_opt.color),
                border_radius=Radii.PILL,
                padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                ink=True,
                on_click=self._open_mood_picker,
            )
        else:
            self._mood_chip_host.content = ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.SENTIMENT_SATISFIED_OUTLINED, size=15, color=Colors.PRIMARY),
                        ft.Text(
                            "Mood",
                            font_family=Fonts.SANS_MEDIUM,
                            size=12.5,
                            color=Colors.TEXT_PRIMARY,
                        ),
                    ],
                    spacing=5,
                    tight=True,
                ),
                bgcolor=Colors.SURFACE_MUTED,
                border=ft.Border.all(1, Colors.BORDER),
                border_radius=Radii.PILL,
                padding=ft.Padding.symmetric(horizontal=11, vertical=7),
                ink=True,
                on_click=self._open_mood_picker,
            )

        meta_items: list[ft.Control] = []
        if self.read_mode and self.mood:
            pill = mood_pill(self.mood)
            if pill:
                meta_items.append(pill)
        for tag in self.tags:
            meta_items.append(
                tag_badge(
                    tag,
                    on_remove=None if self.read_mode else (lambda _, name=tag: self._remove_tag(name)),
                )
            )
        self._meta_tags_row.controls = meta_items
        self._meta_tags_row.visible = bool(meta_items)

    def _on_text_change(self, _=None) -> None:
        """Runs on every keystroke in Title or Body: updates dirty state, word count, and draft timer."""
        self._dirty = self._snapshot() != self._initial_snapshot
        has_text = bool((self._content_field.value or "").strip())
        self._save_btn.disabled = not has_text
        self._status_text.value = self._status_label()
        self.page.update()
        self._schedule_autosave()

    def _schedule_autosave(self) -> None:
        """Debounce auto-draft writes so SQLite isn't written on every single keystroke."""
        if self._draft_task and not self._draft_task.done():
            self._draft_task.cancel()
        self._draft_task = self.page.run_task(self._autosave_after_delay)

    async def _autosave_after_delay(self) -> None:
        """Wait 1.2 seconds after typing pauses, then save the draft safely."""
        try:
            await asyncio.sleep(1.2)
            self._persist_draft()
        except asyncio.CancelledError:
            pass

    def _has_any_text(self) -> bool:
        """Return True if either Title or Body has non-whitespace characters."""
        return bool(
            (self._title_field.value or "").strip()
            or (self._content_field.value or "").strip()
        )

    def _has_unrelated_draft(self) -> bool:
        """Detect whether `active_draft` currently holds unsaved work for a DIFFERENT entry."""
        if self._resumed_draft:
            return False
        existing = self._svc.get_active_draft()
        if existing is None:
            return False
        return existing.entry_id != self.entry_id

    def _persist_draft(self, force: bool = False) -> bool:
        """Write current edits to `active_draft`, refusing to silently clobber an unrelated draft."""
        if self.read_mode or not self._dirty:
            return False
        if not force and self._has_unrelated_draft():
            return False
        self._svc.save_draft(
            entry_id=self.entry_id,
            entry_date=self.entry_date,
            title=self._title_field.value,
            content=self._content_field.value or "",
            mood=self.mood,
            tags=self.tags,
            prompt_id=self.prompt_id,
        )
        return True

    def flush_draft(self) -> None:
        """Immediately persist unsaved changes on app pause or window close."""
        if self._draft_task and not self._draft_task.done():
            self._draft_task.cancel()
        if self._dirty and self._has_any_text():
            self._persist_draft(force=False)

    def _open_date_picker(self, _=None) -> None:
        """Open Flet's native Material `ft.DatePicker` to change or backdate `entry_date`."""
        if self.read_mode:
            return
        current = parse_iso_date(self.entry_date)

        def on_change(e: ft.Event[ft.DatePicker]):
            val = e.control.value
            if val:
                # Convert UTC-aware datetimes returned by Flet back to the local calendar date
                # so picking Dec 29 in IST (UTC+05:30) stays Dec 29 instead of shifting to Dec 28.
                picked = extract_calendar_date(val)
                self.entry_date = picked.isoformat()
                self._date_text.value = format_date_chip(self.entry_date)
                self._dirty = self._snapshot() != self._initial_snapshot
                self._status_text.value = self._status_label()
                self._persist_draft()
                self.page.update()

        # Pass date-only objects (never UTC timestamps) so the picker highlights the exact day.
        # `max(date.today(), current)` avoids crashes if opened on a future Calendar date.
        picker = ft.DatePicker(
            value=current,
            current_date=date.today(),
            first_date=date(2000, 1, 1),
            last_date=max(date.today(), current),
            help_text="Choose entry date",
            confirm_text="Select",
            on_change=on_change,
        )
        self.page.show_dialog(picker)

    def _open_mood_picker(self, _=None) -> None:
        def on_select(mood_key: Optional[str]):
            self.mood = mood_key
            self._dirty = self._snapshot() != self._initial_snapshot
            self._refresh_tags_and_mood()
            self._status_text.value = self._status_label()
            self._persist_draft()
            self.page.update()

        show_mood_picker_sheet(self.page, self.mood, on_select)

    def _open_tag_picker(self, _=None) -> None:
        def on_done(final_tags: list[str]):
            self.tags = final_tags
            self._dirty = self._snapshot() != self._initial_snapshot
            self._refresh_tags_and_mood()
            self._apply_mode_ui()
            self._persist_draft()
            self.page.update()

        show_tag_picker_sheet(
            self.page,
            selected_tags=self.tags,
            existing_tags=self._svc.list_tags(),
            on_done=on_done,
        )

    def _remove_tag(self, name: str) -> None:
        self.tags = [t for t in self.tags if t.lower() != name.lower()]
        self._dirty = self._snapshot() != self._initial_snapshot
        self._refresh_tags_and_mood()
        self._apply_mode_ui()
        self._persist_draft()
        self.page.update()

    def _toggle_favorite(self, _=None) -> None:
        """Toggle favorite star immediately in the UI (and directly in SQLite if already saved)."""
        self.is_favorite = not self.is_favorite
        self._fav_btn.icon = (
            ft.Icons.STAR_ROUNDED if self.is_favorite else ft.Icons.STAR_OUTLINE_ROUNDED
        )
        self._fav_btn.icon_color = (
            Colors.SECONDARY if self.is_favorite else Colors.TEXT_SECONDARY
        )
        if self.entry_id is not None:
            self._svc.toggle_favorite(self.entry_id, self.is_favorite)
            show_toast(
                self.page,
                "Added to favorites" if self.is_favorite else "Removed from favorites",
            )
        self.page.update()

    def _save_entry(self, _=None) -> None:
        """Commit the entry to SQLite via `EntryService`, clear its draft, and return to origin."""
        if self._draft_task and not self._draft_task.done():
            self._draft_task.cancel()
        try:
            saved = self._svc.save_entry(
                entry_id=self.entry_id,
                entry_date=self.entry_date,
                title=self._title_field.value,
                content=self._content_field.value or "",
                mood=self.mood,
                tags=self.tags,
                is_favorite=self.is_favorite,
                prompt_id=self.prompt_id,
            )
        except ValueError as exc:
            show_toast(self.page, str(exc), is_error=True)
            return

        self.entry_id = saved.id
        self._saved_once = True
        self._resumed_draft = False
        self._dirty = False
        self._initial_snapshot = self._snapshot()
        self._menu_btn.items = self._build_menu_items()
        show_toast(self.page, "Saved to your journal")
        self.state.navigate_back()

    def _confirm_delete(self, _=None) -> None:
        if self.entry_id is None:
            return
        show_confirm_dialog(
            self.page,
            title="Delete this entry?",
            message="This diary entry will be permanently removed from your device.",
            confirm_label="Delete",
            destructive=True,
            on_confirm=self._delete_entry,
        )

    def _delete_entry(self) -> None:
        if self.entry_id is None:
            return
        if self._draft_task and not self._draft_task.done():
            self._draft_task.cancel()
        self._svc.delete_entry(self.entry_id)
        show_toast(self.page, "Entry deleted")
        self.state.navigate_back()

    def _export_single_entry(self, _=None) -> None:
        if self.entry_id is None:
            return
        self.page.run_task(self._export_single_async)

    async def _export_single_async(self) -> None:
        entry = self._svc.get_entry(self.entry_id) if self.entry_id else None
        if not entry:
            return
        default_name = f"paperleaf_{entry.entry_date}.md"
        path = await self._file_picker.save_file(
            dialog_title="Export Entry as Markdown",
            file_name=default_name,
            allowed_extensions=["md", "txt"],
        )
        if not path:
            return
        try:
            self.state.backup_service.export_single_entry_markdown(entry, path)
            show_toast(self.page, "Entry exported")
        except OSError as exc:
            show_toast(self.page, f"Export failed: {exc}", is_error=True)

    def handle_back(self, _=None) -> None:
        """Called by top-bar Back and Android hardware/gesture Back."""
        if self._draft_task and not self._draft_task.done():
            self._draft_task.cancel()
        # Save drafts even when only a title was entered (`_has_any_text()`).
        if self._dirty and self._has_any_text():
            # Never silently overwrite an unrelated saved draft — ask the user first.
            if self._has_unrelated_draft():
                def replace_and_back():
                    self._persist_draft(force=True)
                    show_toast(self.page, "Draft updated — resume anytime from Home")
                    self.state.navigate_back()

                show_confirm_dialog(
                    self.page,
                    title="Replace existing draft?",
                    message="You already have another unfinished draft saved. Replace it with these edits or keep your existing draft?",
                    confirm_label="Replace draft",
                    cancel_label="Keep existing",
                    destructive=False,
                    on_confirm=replace_and_back,
                    on_cancel=self.state.navigate_back,
                )
                return
            self._persist_draft(force=True)
            show_toast(self.page, "Draft saved — resume anytime from Home")
        elif self._dirty and not self._has_unrelated_draft():
            # If the user cleared all text on this draft, delete the empty draft cleanly.
            self._svc.discard_draft()
        self.state.navigate_back()
