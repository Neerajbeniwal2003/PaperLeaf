"""Screen 2: Distraction-free Diary Writing Editor (full focus, no bottom nav)."""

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
from utils.dates import format_date_chip, parse_iso_date, today_iso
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
        self._svc = state.entry_service

        # Working state
        self.entry_id: Optional[int] = None
        self.entry_date: str = launch_args.initial_date or today_iso()
        self.mood: Optional[str] = None
        self.tags: list[str] = []
        self.is_favorite: bool = False
        self.prompt_id: Optional[int] = launch_args.prompt_id
        self.prompt: Optional[WritingPrompt] = None
        self.read_mode: bool = False
        self._initial_snapshot: tuple = ()
        self._dirty: bool = False
        self._resumed_draft: bool = False
        self._draft_task: Optional[asyncio.Task] = None
        self._saved_once: bool = False

        self._load_initial_state(launch_args)

        # Controls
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
        self._menu_btn = ft.PopupMenuButton(
            icon=ft.Icons.MORE_VERT_ROUNDED,
            icon_color=Colors.TEXT_SECONDARY,
            items=self._build_menu_items(),
        )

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
                height=1.62,
            ),
            border=ft.NoInputBorder(),
            cursor_color=Colors.PRIMARY,
            multiline=True,
            min_lines=12,
            max_lines=None,
            content_padding=ft.Padding.symmetric(vertical=6),
            on_change=self._on_text_change,
        )

        # Prefill text fields
        self._title_field.value = self._loaded_title
        self._content_field.value = self._loaded_content

        # Read-mode container (for comfortably viewing saved entries)
        self._read_title = ft.Text(
            "",
            font_family=Fonts.SERIF_SEMIBOLD,
            size=23,
            color=Colors.TEXT_PRIMARY,
        )
        self._read_body = ft.Text(
            "",
            style=ft.TextStyle(
                font_family=editor_font,
                size=editor_size,
                color=Colors.TEXT_PRIMARY,
                height=1.65,
            ),
            selectable=True,
        )

        self._prompt_container = ft.Container(visible=False)
        self._meta_tags_row = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self._mood_chip_host = ft.Container()
        self._save_btn = primary_button(
            "Save",
            on_click=self._save_entry,
            height=42,
            disabled=not bool(self._loaded_content.strip()),
        )
        self._edit_mode_btn = primary_button(
            "Edit entry",
            on_click=lambda _: self._set_read_mode(False),
            icon=ft.Icons.EDIT_OUTLINED,
            height=42,
        )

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

        self._initial_snapshot = self._snapshot()
        if self._resumed_draft:
            self._dirty = True
            self._status_text.value = self._status_label()
        self._refresh_prompt_box()
        self._refresh_tags_and_mood()
        self._apply_mode_ui()

    def _load_initial_state(self, args: EditorLaunchArgs) -> None:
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
        items: list[ft.PopupMenuItem] = [
            ft.PopupMenuItem(
                icon=ft.Icons.EDIT_OUTLINED if self.read_mode else ft.Icons.MENU_BOOK_OUTLINED,
                content="Edit mode" if self.read_mode else "Reading view",
                on_click=lambda _: self._set_read_mode(not self.read_mode),
            ),
        ]
        if self.entry_id is not None:
            items.append(
                ft.PopupMenuItem(
                    icon=ft.Icons.DOWNLOAD_OUTLINED,
                    content="Export as Markdown",
                    on_click=self._export_single_entry,
                )
            )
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
        return (
            self.entry_date,
            (self._title_field.value or "").strip(),
            (self._content_field.value or "").strip(),
            self.mood,
            tuple(self.tags),
        )

    def _status_label(self) -> str:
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
        if enabled and not (self._content_field.value or "").strip():
            return
        self.read_mode = enabled
        self._apply_mode_ui()
        self._refresh_tags_and_mood()
        self.page.update()

    def _refresh_prompt_box(self) -> None:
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
        self._dirty = self._snapshot() != self._initial_snapshot
        has_text = bool((self._content_field.value or "").strip())
        self._save_btn.disabled = not has_text
        self._status_text.value = self._status_label()
        self.page.update()
        self._schedule_autosave()

    def _schedule_autosave(self) -> None:
        if self._draft_task and not self._draft_task.done():
            self._draft_task.cancel()
        self._draft_task = self.page.run_task(self._autosave_after_delay)

    async def _autosave_after_delay(self) -> None:
        try:
            await asyncio.sleep(1.2)
            self._persist_draft()
        except asyncio.CancelledError:
            pass

    def _has_any_text(self) -> bool:
        return bool(
            (self._title_field.value or "").strip()
            or (self._content_field.value or "").strip()
        )

    def _has_unrelated_draft(self) -> bool:
        if self._resumed_draft:
            return False
        existing = self._svc.get_active_draft()
        if existing is None:
            return False
        return existing.entry_id != self.entry_id

    def _persist_draft(self, force: bool = False) -> bool:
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
        if self.read_mode:
            return
        current = parse_iso_date(self.entry_date)

        def on_change(e: ft.Event[ft.DatePicker]):
            val = e.control.value
            if val:
                picked = val.date() if isinstance(val, datetime) else val
                self.entry_date = picked.isoformat()
                self._date_text.value = format_date_chip(self.entry_date)
                self._dirty = self._snapshot() != self._initial_snapshot
                self._status_text.value = self._status_label()
                self._persist_draft()
                self.page.update()

        picker = ft.DatePicker(
            value=current,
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
        if self._dirty and self._has_any_text():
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
            self._svc.discard_draft()
        self.state.navigate_back()
