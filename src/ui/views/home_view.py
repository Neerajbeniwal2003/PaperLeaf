"""Screen 1: Home — Peaceful daily landing screen."""

from __future__ import annotations

from typing import Optional

import flet as ft

from models import Draft, Entry, WritingPrompt
from state.app_state import AppState, EditorLaunchArgs
from ui.components.cards import entry_card, prompt_card, section_header, stat_pill
from ui.components.dialogs import show_confirm_dialog
from ui.components.empty_state import empty_state
from ui.theme import Colors, Fonts, Radii, Spacing
from utils.dates import format_full_date, greeting_for_hour, today_iso
from utils.text import count_words, format_word_count


class HomeView:
    def __init__(self, page: ft.Page, state: AppState) -> None:
        self.page = page
        self.state = state
        self._current_prompt: Optional[WritingPrompt] = state.entry_service.get_daily_prompt()
        self._body_list = ft.ListView(
            expand=True,
            spacing=Spacing.XL,
            padding=ft.Padding.only(
                left=Spacing.SCREEN_X,
                right=Spacing.SCREEN_X,
                top=Spacing.LG,
                bottom=96,
            ),
        )
        self.root = ft.SafeArea(content=self._body_list, expand=True)

    def refresh(self) -> None:
        svc = self.state.entry_service
        settings = self.state.settings
        today = today_iso()

        header = ft.Column(
            controls=[
                ft.Text(
                    greeting_for_hour(display_name=settings.display_name),
                    font_family=Fonts.SERIF_SEMIBOLD,
                    size=26,
                    color=Colors.TEXT_PRIMARY,
                ),
                ft.Text(
                    format_full_date(today),
                    font_family=Fonts.SANS_REGULAR,
                    size=14,
                    color=Colors.TEXT_MUTED,
                ),
            ],
            spacing=3,
        )

        controls: list[ft.Control] = [header]

        # Draft recovery banner (only shown when an uncommitted draft exists)
        draft: Optional[Draft] = svc.get_active_draft()
        if draft is not None:
            controls.append(self._build_draft_banner(draft))

        # Daily prompt card
        if self._current_prompt is None:
            self._current_prompt = svc.get_daily_prompt()
        if self._current_prompt is not None:
            controls.append(
                prompt_card(
                    self._current_prompt,
                    on_write=self._write_from_prompt,
                    on_shuffle=self._shuffle_prompt,
                )
            )

        # Monthly calm stats strip
        stats = svc.get_month_stats()
        stats_row = ft.Row(
            controls=[
                stat_pill(str(stats.entry_count), "entries"),
                stat_pill(f"{stats.total_words:,}", "words"),
                stat_pill(str(stats.days_written), "days"),
            ],
            spacing=Spacing.MD,
        )
        controls.append(
            ft.Column(
                controls=[
                    section_header("This Month"),
                    stats_row,
                ],
                spacing=10,
            )
        )

        # Recent entries or calm empty state
        recent: list[Entry] = svc.list_recent(limit=3)
        if recent:
            entry_cards = [
                entry_card(e, on_tap=self._open_entry)
                for e in recent
            ]
            controls.append(
                ft.Column(
                    controls=[
                        section_header(
                            "Recent Entries",
                            action_label="See all",
                            on_action=lambda: self.state.switch_tab(1),
                        ),
                        ft.Column(controls=entry_cards, spacing=Spacing.MD),
                    ],
                    spacing=10,
                )
            )
        else:
            controls.append(
                empty_state(
                    icon=ft.Icons.MENU_BOOK_OUTLINED,
                    title="A quiet page awaits.",
                    subtitle="Capture a thought, a small joy, or simply how today felt. Everything stays privately on this device.",
                    cta_label="Write your first entry",
                    on_cta=lambda _: self.state.open_editor(EditorLaunchArgs(initial_date=today)),
                )
            )

        self._body_list.controls = controls

    def _build_draft_banner(self, draft: Draft) -> ft.Container:
        label = draft.title.strip() if draft.title and draft.title.strip() else "Unfinished entry"
        draft_words = format_word_count(count_words(draft.content))
        heading = (
            f"Resume unsaved edits · {draft_words}"
            if draft.entry_id is not None
            else f"Resume draft · {draft_words}"
        )
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Icon(ft.Icons.EDIT_NOTE_ROUNDED, size=20, color=Colors.PRIMARY),
                        width=38,
                        height=38,
                        border_radius=Radii.BADGE,
                        bgcolor=Colors.PRIMARY_SOFT,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(
                                heading,
                                font_family=Fonts.SANS_SEMIBOLD,
                                size=13,
                                color=Colors.TEXT_PRIMARY,
                            ),
                            ft.Text(
                                label,
                                font_family=Fonts.SANS_REGULAR,
                                size=12.5,
                                color=Colors.TEXT_SECONDARY,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.CLOSE_ROUNDED,
                        icon_size=18,
                        icon_color=Colors.TEXT_MUTED,
                        tooltip="Discard draft",
                        on_click=self._confirm_discard_draft,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=Colors.SURFACE_CARD,
            border=ft.Border.all(1, Colors.SECONDARY),
            border_radius=Radii.CARD,
            padding=ft.Padding.only(left=12, right=6, top=10, bottom=10),
            ink=True,
            on_click=lambda _: self.state.open_editor(EditorLaunchArgs(resume_draft=True)),
        )

    def _confirm_discard_draft(self, _=None) -> None:
        show_confirm_dialog(
            self.page,
            title="Discard draft?",
            message="Your unfinished writing will be removed permanently.",
            confirm_label="Discard",
            destructive=True,
            on_confirm=self._discard_draft,
        )

    def _discard_draft(self) -> None:
        self.state.entry_service.discard_draft()
        self.refresh()
        self.page.update()

    def _shuffle_prompt(self) -> None:
        exclude = self._current_prompt.id if self._current_prompt else None
        self._current_prompt = self.state.entry_service.shuffle_prompt(exclude_id=exclude)
        self.refresh()
        self.page.update()

    def _write_from_prompt(self, prompt: WritingPrompt) -> None:
        self.state.open_editor(
            EditorLaunchArgs(initial_date=today_iso(), prompt_id=prompt.id)
        )

    def _open_entry(self, entry: Entry) -> None:
        self.state.open_editor(
            EditorLaunchArgs(entry_id=entry.id, start_in_read_mode=True)
        )
