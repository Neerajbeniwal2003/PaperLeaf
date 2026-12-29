"""
MODULE OVERVIEW:
This file implements Screen 5 (Settings) — real offline personalization preferences,
optional local PIN passcode management, backup export/import tools, storage stats,
and double-confirmed data wipe.

WHAT THIS FILE DOES:
1. Displays Personalize settings (Your name, Week starts on, Default history sort).
2. Displays Reading & Writing settings (Editor text size, Editor font style Sans/Serif).
3. Manages optional offline 4–6 digit PIN lock (enable, change, lock now, turn off).
4. Shows live local storage stats and exports/imports `.json`, `.db` snapshots, and `.md`
   via Android's Storage Access Framework (`ft.FilePicker`).
5. Provides a two-step "Delete all entries" confirmation requiring typing `DELETE`.

IMPORTANT COMPONENTS:
- SettingsView.refresh: Reloads `AppSettings` and `StorageStats` and rebuilds all sections.
- SettingsView._export_json / _export_sqlite / _export_markdown / _import_backup: Async SAF flows.
- SettingsView._open_set_pin_dialog / _open_disable_pin_dialog / _open_wipe_dialog: Modal dialogs.

CONNECTIONS:
- Depends on: `flet`, `pathlib`, `BackupImportPreview`, `LockService`, `AppState`,
  `ui.components`, `ui.theme`, and `utils.dates.today_iso`.
- Used by: `AppRouter` (`src/ui/router.py`) and smoke tests.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import flet as ft

from services import BackupImportPreview, LockService
from state.app_state import AppState
from ui.components.buttons import danger_button, primary_button
from ui.components.cards import cozy_card, section_header
from ui.theme import Colors, Fonts, Radii, Spacing, show_toast
from utils.dates import today_iso


class SettingsView:
    def __init__(
        self,
        page: ft.Page,
        state: AppState,
        file_picker: ft.FilePicker,
        on_settings_changed: Callable[[], None],
    ) -> None:
        self.page = page
        self.state = state
        # Shared `ft.FilePicker` service registered in `main.py` (`page.services`).
        self._file_picker = file_picker
        # Callback provided by `AppRouter` to notify Home, History, and Calendar when settings change.
        self._on_settings_changed = on_settings_changed

        self._body_list = ft.ListView(
            expand=True,
            spacing=Spacing.XL,
            padding=ft.Padding.only(
                left=Spacing.SCREEN_X,
                right=Spacing.SCREEN_X,
                top=Spacing.LG,
                bottom=32,
            ),
        )
        self.root = ft.SafeArea(content=self._body_list, expand=True)

    def refresh(self) -> None:
        """Reload preferences and DB stats from SQLite and rebuild all Settings sections."""
        s = self.state.reload_settings()
        stats = self.state.settings_service.get_storage_stats()

        header = ft.Column(
            controls=[
                ft.Text(
                    "Settings",
                    font_family=Fonts.SERIF_SEMIBOLD,
                    size=24,
                    color=Colors.TEXT_PRIMARY,
                ),
                ft.Text(
                    "Everything stays privately on this device.",
                    font_family=Fonts.SANS_REGULAR,
                    size=13.5,
                    color=Colors.TEXT_MUTED,
                ),
            ],
            spacing=2,
        )

        # Personalize section
        personalize_card = self._grouped_card([
            self._action_row(
                icon=ft.Icons.PERSON_OUTLINE_ROUNDED,
                title="Your name",
                subtitle=s.display_name or "Not set — greeting stays general",
                on_click=self._edit_display_name,
            ),
            self._divider(),
            self._segmented_row(
                icon=ft.Icons.CALENDAR_VIEW_WEEK_ROUNDED,
                title="Week starts on",
                options=[("monday", "Mon"), ("sunday", "Sun")],
                current=s.week_start,
                on_select=self._set_week_start,
            ),
            self._divider(),
            self._segmented_row(
                icon=ft.Icons.SORT_ROUNDED,
                title="Default history sort",
                options=[("newest", "Newest"), ("oldest", "Oldest")],
                current=s.default_sort,
                on_select=self._set_default_sort,
            ),
        ])

        # Reading & Writing section
        reading_card = self._grouped_card([
            self._segmented_row(
                icon=ft.Icons.FORMAT_SIZE_ROUNDED,
                title="Editor text size",
                options=[("compact", "Small"), ("normal", "Medium"), ("large", "Large")],
                current=s.text_scale,
                on_select=self._set_text_scale,
            ),
            self._divider(),
            self._segmented_row(
                icon=ft.Icons.FONT_DOWNLOAD_OUTLINED,
                title="Editor font style",
                options=[("sans", "Sans"), ("serif", "Serif")],
                current=s.editor_font,
                on_select=self._set_editor_font,
            ),
        ])

        # Privacy section — "Lock now" and "Turn off passcode" appear only while PIN is enabled.
        pin_rows: list[ft.Control] = [
            self._action_row(
                icon=ft.Icons.LOCK_OUTLINE_ROUNDED if not s.pin_enabled else ft.Icons.LOCK_ROUNDED,
                title="App passcode lock",
                subtitle="Enabled · 4–6 digit offline PIN" if s.pin_enabled else "Off — tap to set a local PIN",
                on_click=self._open_set_pin_dialog,
            )
        ]
        if s.pin_enabled:
            pin_rows.extend([
                self._divider(),
                self._action_row(
                    icon=ft.Icons.LOCK_OPEN_ROUNDED,
                    title="Lock now",
                    subtitle="Require passcode to return to your journal",
                    on_click=lambda _: self.state.show_lock_screen(),
                ),
                self._divider(),
                self._action_row(
                    icon=ft.Icons.NO_ENCRYPTION_GMAILERRORRED_OUTLINED,
                    title="Turn off passcode",
                    subtitle="Remove local PIN protection",
                    title_color=Colors.DANGER,
                    on_click=self._open_disable_pin_dialog,
                ),
            ])
        privacy_card = self._grouped_card(pin_rows)

        # Data & Backups section (uses `page.run_task` because `FilePicker` methods are async).
        storage_summary = (
            f"{stats.entry_count} entries · {stats.tag_count} tags · "
            f"{stats.total_words:,} words · {stats.formatted_size}"
        )
        data_card = self._grouped_card([
            ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.STORAGE_ROUNDED, size=20, color=Colors.PRIMARY),
                        ft.Column(
                            controls=[
                                ft.Text(
                                    "Local journal storage",
                                    font_family=Fonts.SANS_MEDIUM,
                                    size=14,
                                    color=Colors.TEXT_PRIMARY,
                                ),
                                ft.Text(
                                    storage_summary,
                                    font_family=Fonts.SANS_REGULAR,
                                    size=12.5,
                                    color=Colors.TEXT_SECONDARY,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding.symmetric(horizontal=16, vertical=13),
            ),
            self._divider(),
            self._action_row(
                icon=ft.Icons.DATA_OBJECT_ROUNDED,
                title="Export backup (.json)",
                subtitle="Full portable backup of entries, moods & tags",
                on_click=lambda _: self.page.run_task(self._export_json),
            ),
            self._divider(),
            self._action_row(
                icon=ft.Icons.SAVE_ALT_ROUNDED,
                title="Export database snapshot (.db)",
                subtitle="Safe SQLite online backup copy",
                on_click=lambda _: self.page.run_task(self._export_sqlite),
            ),
            self._divider(),
            self._action_row(
                icon=ft.Icons.ARTICLE_OUTLINED,
                title="Export readable journal (.md)",
                subtitle="Clean Markdown book of all your pages",
                on_click=lambda _: self.page.run_task(self._export_markdown),
            ),
            self._divider(),
            self._action_row(
                icon=ft.Icons.UPLOAD_FILE_ROUNDED,
                title="Restore / Import backup",
                subtitle="Import from a Paperleaf .json or .db file",
                on_click=lambda _: self.page.run_task(self._import_backup),
            ),
        ])

        # Danger zone
        danger_card = self._grouped_card([
            self._action_row(
                icon=ft.Icons.DELETE_SWEEP_OUTLINED,
                title="Delete all entries",
                subtitle="Permanently clear every diary entry on this device",
                title_color=Colors.DANGER,
                icon_color=Colors.DANGER,
                on_click=self._open_wipe_dialog,
            )
        ])

        about = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text(
                        "Paperleaf",
                        font_family=Fonts.SERIF_MEDIUM,
                        size=16,
                        color=Colors.TEXT_PRIMARY,
                    ),
                    ft.Text(
                        "Version 1.0.0 · Offline-first personal diary\nZero cloud accounts. Zero tracking.",
                        font_family=Fonts.SANS_REGULAR,
                        size=12,
                        color=Colors.TEXT_MUTED,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                spacing=3,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.only(top=8),
        )

        self._body_list.controls = [
            header,
            self._section("Personalize", personalize_card),
            self._section("Reading & Writing", reading_card),
            self._section("Privacy", privacy_card),
            self._section("Data & Backups", data_card),
            self._section("Danger Zone", danger_card),
            about,
        ]

    # --- Layout helpers ---
    def _section(self, title: str, card: ft.Control) -> ft.Column:
        """Pair an uppercase section heading with a grouped ivory card."""
        return ft.Column(
            controls=[section_header(title), card],
            spacing=8,
        )

    @staticmethod
    def _grouped_card(rows: list[ft.Control]) -> ft.Container:
        return cozy_card(
            content=ft.Column(controls=rows, spacing=0),
            padding=ft.Padding.symmetric(vertical=4),
        )

    @staticmethod
    def _divider() -> ft.Divider:
        # `leading_indent=48` aligns the divider cleanly under row text past the icon.
        return ft.Divider(height=1, color=Colors.BORDER_SUBTLE, leading_indent=48)

    @staticmethod
    def _action_row(
        icon: ft.IconData,
        title: str,
        subtitle: str,
        on_click: Callable,
        title_color: str = Colors.TEXT_PRIMARY,
        icon_color: str = Colors.PRIMARY,
    ) -> ft.Container:
        """Reusable Settings row with leading icon, title/subtitle, and trailing chevron."""
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(icon, size=20, color=icon_color),
                    ft.Column(
                        controls=[
                            ft.Text(
                                title,
                                font_family=Fonts.SANS_MEDIUM,
                                size=14,
                                color=title_color,
                            ),
                            ft.Text(
                                subtitle,
                                font_family=Fonts.SANS_REGULAR,
                                size=12,
                                color=Colors.TEXT_MUTED,
                            ),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, size=18, color=Colors.TEXT_MUTED),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=16, vertical=12),
            ink=True,
            on_click=on_click,
        )

    def _segmented_row(
        self,
        icon: ft.IconData,
        title: str,
        options: list[tuple[str, str]],
        current: str,
        on_select: Callable[[str], None],
    ) -> ft.Container:
        """Render a Settings row with tappable pill options (e.g. Mon / Sun)."""
        pills: list[ft.Control] = []
        for value, label in options:
            active = value == current
            pills.append(
                ft.Container(
                    content=ft.Text(
                        label,
                        font_family=Fonts.SANS_SEMIBOLD if active else Fonts.SANS_MEDIUM,
                        size=12,
                        color=Colors.TEXT_ON_PRIMARY if active else Colors.TEXT_SECONDARY,
                    ),
                    bgcolor=Colors.PRIMARY if active else Colors.SURFACE_MUTED,
                    border_radius=Radii.PILL,
                    padding=ft.Padding.symmetric(horizontal=11, vertical=6),
                    ink=True,
                    # Default parameter `v=value` prevents the loop-closure bug.
                    on_click=lambda _, v=value: on_select(v),
                )
            )
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Icon(icon, size=20, color=Colors.PRIMARY),
                            ft.Text(
                                title,
                                font_family=Fonts.SANS_MEDIUM,
                                size=14,
                                color=Colors.TEXT_PRIMARY,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                    ),
                    ft.Row(
                        controls=pills,
                        spacing=6,
                        wrap=True,
                    ),
                ],
                spacing=8,
            ),
            padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        )

    # --- Setting mutations ---
    def _set_week_start(self, value: str) -> None:
        self.state.settings_service.set_week_start(value)
        self._notify_and_refresh()

    def _set_default_sort(self, value: str) -> None:
        self.state.settings_service.set_default_sort(value)
        self._notify_and_refresh()

    def _set_text_scale(self, value: str) -> None:
        self.state.settings_service.set_text_scale(value)
        self._notify_and_refresh()

    def _set_editor_font(self, value: str) -> None:
        self.state.settings_service.set_editor_font(value)
        self._notify_and_refresh()

    def _notify_and_refresh(self) -> None:
        """Reload settings, update sibling views via router callback, and redraw Settings."""
        self.state.reload_settings()
        self._on_settings_changed()
        self.refresh()
        self.page.update()

    def _edit_display_name(self, _=None) -> None:
        """Open a dialog to edit the optional name used in the Home screen greeting."""
        name_field = ft.TextField(
            value=self.state.settings.display_name,
            hint_text="e.g. Neeraj",
            autofocus=True,
            max_length=32,
            filled=True,
            bgcolor=Colors.SURFACE_INPUT,
            border_color=Colors.BORDER,
            focused_border_color=Colors.PRIMARY,
            border_radius=Radii.INPUT,
        )

        def save(_=None):
            self.state.settings_service.set_display_name(name_field.value or "")
            self.page.pop_dialog()
            show_toast(self.page, "Name updated")
            self._notify_and_refresh()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Your name", font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.TEXT_PRIMARY),
            content=name_field,
            actions=[
                ft.TextButton(content=ft.Text("Cancel", color=Colors.TEXT_SECONDARY), on_click=lambda _: self.page.pop_dialog()),
                primary_button("Save", save, height=40),
            ],
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        )
        self.page.show_dialog(dialog)

    # --- PIN dialogs ---
    def _open_set_pin_dialog(self, _=None) -> None:
        """Open a dialog to create or change the 4–6 digit offline passcode."""
        pin_field = ft.TextField(
            label="New 4–6 digit passcode",
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            max_length=6,
            filled=True,
            bgcolor=Colors.SURFACE_INPUT,
            border_color=Colors.BORDER,
            focused_border_color=Colors.PRIMARY,
            border_radius=Radii.INPUT,
        )
        confirm_field = ft.TextField(
            label="Confirm passcode",
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            max_length=6,
            filled=True,
            bgcolor=Colors.SURFACE_INPUT,
            border_color=Colors.BORDER,
            focused_border_color=Colors.PRIMARY,
            border_radius=Radii.INPUT,
        )
        error_text = ft.Text("", color=Colors.DANGER, size=12.5, visible=False)

        def save_pin(_=None):
            p1 = (pin_field.value or "").strip()
            p2 = (confirm_field.value or "").strip()
            if not LockService.validate_pin(p1):
                error_text.value = "Enter 4 to 6 digits."
                error_text.visible = True
                self.page.update()
                return
            if p1 != p2:
                error_text.value = "Passcodes do not match."
                error_text.visible = True
                self.page.update()
                return
            # Store only the salted PBKDF2 hash, never the raw PIN digits.
            pin_hash, pin_salt = LockService.hash_pin(p1)
            self.state.settings_service.save_pin(pin_hash, pin_salt)
            self.state.unlocked = True
            self.page.pop_dialog()
            show_toast(self.page, "Passcode lock enabled")
            self._notify_and_refresh()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                "Change passcode" if self.state.settings.pin_enabled else "Set app passcode",
                font_family=Fonts.SERIF_MEDIUM,
                size=19,
                color=Colors.TEXT_PRIMARY,
            ),
            content=ft.Column(
                controls=[
                    ft.Text(
                        "Stored locally as a salted hash. If forgotten, the PIN cannot be recovered.",
                        size=12.5,
                        color=Colors.TEXT_MUTED,
                    ),
                    pin_field,
                    confirm_field,
                    error_text,
                ],
                spacing=10,
                tight=True,
            ),
            actions=[
                ft.TextButton(content=ft.Text("Cancel", color=Colors.TEXT_SECONDARY), on_click=lambda _: self.page.pop_dialog()),
                primary_button("Save PIN", save_pin, height=40),
            ],
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        )
        self.page.show_dialog(dialog)

    def _open_disable_pin_dialog(self, _=None) -> None:
        """Require entering the current passcode before disabling PIN protection."""
        current_field = ft.TextField(
            label="Enter current passcode",
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            max_length=6,
            filled=True,
            bgcolor=Colors.SURFACE_INPUT,
            border_color=Colors.BORDER,
            focused_border_color=Colors.PRIMARY,
            border_radius=Radii.INPUT,
        )
        error_text = ft.Text("", color=Colors.DANGER, size=12.5, visible=False)

        def disable(_=None):
            s = self.state.settings
            if not LockService.verify_pin(current_field.value or "", s.pin_hash, s.pin_salt):
                error_text.value = "Incorrect passcode."
                error_text.visible = True
                self.page.update()
                return
            self.state.settings_service.clear_pin()
            self.state.unlocked = True
            self.page.pop_dialog()
            show_toast(self.page, "Passcode lock turned off")
            self._notify_and_refresh()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Turn off passcode?", font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.TEXT_PRIMARY),
            content=ft.Column(controls=[current_field, error_text], spacing=8, tight=True),
            actions=[
                ft.TextButton(content=ft.Text("Cancel", color=Colors.TEXT_SECONDARY), on_click=lambda _: self.page.pop_dialog()),
                danger_button("Turn off", disable, height=40),
            ],
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        )
        self.page.show_dialog(dialog)

    # --- Export / Import (async because native OS file pickers wait for user choice) ---
    async def _export_json(self) -> None:
        path = await self._file_picker.save_file(
            dialog_title="Save Paperleaf JSON Backup",
            file_name=f"paperleaf_backup_{today_iso()}.json",
            allowed_extensions=["json"],
        )
        if not path:
            # User cancelled the OS dialog.
            return
        try:
            _, count = self.state.backup_service.export_json(path)
            show_toast(self.page, f"Exported {count} entries to JSON")
        except OSError as exc:
            show_toast(self.page, f"Export failed: {exc}", is_error=True)

    async def _export_sqlite(self) -> None:
        path = await self._file_picker.save_file(
            dialog_title="Save SQLite Database Snapshot",
            file_name=f"paperleaf_snapshot_{today_iso()}.db",
            allowed_extensions=["db"],
        )
        if not path:
            return
        try:
            self.state.backup_service.export_sqlite_snapshot(path)
            show_toast(self.page, "Database snapshot saved safely")
        except OSError as exc:
            show_toast(self.page, f"Snapshot failed: {exc}", is_error=True)

    async def _export_markdown(self) -> None:
        path = await self._file_picker.save_file(
            dialog_title="Export Readable Journal (Markdown)",
            file_name=f"paperleaf_journal_{today_iso()}.md",
            allowed_extensions=["md"],
        )
        if not path:
            return
        try:
            _, count = self.state.backup_service.export_markdown(path)
            show_toast(self.page, f"Exported {count} entries to Markdown")
        except OSError as exc:
            show_toast(self.page, f"Export failed: {exc}", is_error=True)

    async def _import_backup(self) -> None:
        files = await self._file_picker.pick_files(
            dialog_title="Choose Paperleaf Backup (.json or .db)",
            allowed_extensions=["json", "db", "sqlite", "sqlite3"],
            allow_multiple=False,
        )
        if not files or not files[0].path:
            return
        try:
            preview = self.state.backup_service.inspect_backup(Path(files[0].path))
        except ValueError as exc:
            show_toast(self.page, str(exc), is_error=True)
            return
        self._show_import_mode_dialog(preview)

    def _show_import_mode_dialog(self, preview: BackupImportPreview) -> None:
        """Ask the user whether to Merge (skip duplicates) or Replace existing entries."""
        def run_import(mode: str):
            self.page.pop_dialog()
            try:
                count = self.state.backup_service.import_backup(preview, mode=mode)
                action = "Restored" if mode == "replace" else "Added"
                show_toast(self.page, f"{action} {count} entries")
                self._notify_and_refresh()
            except ValueError as exc:
                show_toast(self.page, str(exc), is_error=True)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Import backup", font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.TEXT_PRIMARY),
            content=ft.Text(
                f"Found {preview.entry_count} entries in this {preview.file_kind.upper()} backup.\n\n"
                "Merge keeps existing entries and skips duplicates. Replace clears current entries first.",
                font_family=Fonts.SANS_REGULAR,
                size=14,
                color=Colors.TEXT_SECONDARY,
            ),
            actions=[
                ft.TextButton(content=ft.Text("Cancel", color=Colors.TEXT_SECONDARY), on_click=lambda _: self.page.pop_dialog()),
                ft.TextButton(content=ft.Text("Replace", color=Colors.DANGER, font_family=Fonts.SANS_SEMIBOLD), on_click=lambda _: run_import("replace")),
                primary_button("Merge", lambda _: run_import("merge"), height=40),
            ],
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        )
        self.page.show_dialog(dialog)

    # --- Danger Zone ---
    def _open_wipe_dialog(self, _=None) -> None:
        """Double-confirm permanent deletion by requiring the user to type `DELETE`."""
        confirm_field = ft.TextField(
            hint_text="Type DELETE to confirm",
            filled=True,
            bgcolor=Colors.SURFACE_INPUT,
            border_color=Colors.BORDER,
            focused_border_color=Colors.DANGER,
            border_radius=Radii.INPUT,
        )
        error_text = ft.Text("", color=Colors.DANGER, size=12.5, visible=False)

        def wipe(_=None):
            if (confirm_field.value or "").strip().upper() != "DELETE":
                error_text.value = "Please type DELETE exactly to proceed."
                error_text.visible = True
                self.page.update()
                return
            self.state.entry_service.delete_all_entries()
            self.page.pop_dialog()
            show_toast(self.page, "All diary entries deleted")
            self._notify_and_refresh()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Delete all entries?", font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.DANGER),
            content=ft.Column(
                controls=[
                    ft.Text(
                        "This permanently deletes every entry, tag, and draft from this device. Export a backup first if you want a copy.",
                        font_family=Fonts.SANS_REGULAR,
                        size=13.5,
                        color=Colors.TEXT_SECONDARY,
                    ),
                    confirm_field,
                    error_text,
                ],
                spacing=10,
                tight=True,
            ),
            actions=[
                ft.TextButton(content=ft.Text("Cancel", color=Colors.TEXT_SECONDARY), on_click=lambda _: self.page.pop_dialog()),
                danger_button("Delete all", wipe, height=40),
            ],
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        )
        self.page.show_dialog(dialog)
