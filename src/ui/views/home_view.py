"""
MODULE OVERVIEW:
This file implements Screen 1 (Home) — Paperleaf's calm daily landing screen.

WHAT THIS FILE DOES:
1. Shows a time-aware serif greeting (using optional `display_name`) and today's date.
2. Shows a Draft Recovery banner ONLY when an uncommitted draft exists, clearly showing
   whether it is a new draft or unsaved edits to an existing entry (plus its word count).
3. Displays the shuffleable daily writing prompt card.
4. Shows calm monthly totals (entries, words, unique days written).
5. Lists the 3 most recent entries (or a warm empty state for brand-new journals).

IMPORTANT COMPONENTS:
- HomeView.refresh: Reloads greeting, draft banner, prompt, stats, and recent entries.
- HomeView._build_draft_banner: Renders the tappable Resume Draft banner + discard `×`.
- HomeView._shuffle_prompt / _write_from_prompt / _open_entry: Navigation and prompt actions.

CONNECTIONS:
- Depends on: `flet`, `models`, `AppState`, `EditorLaunchArgs`, `ui.components`, `ui.theme`,
  `utils.dates`, and `utils.text`.
- Used by: `AppRouter` (`src/ui/router.py`).
"""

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
        # Load today's stable offline prompt once when the view is constructed.
        self._current_prompt: Optional[WritingPrompt] = state.entry_service.get_daily_prompt()
        # ft.ListView: Vertically scrollable list container with efficient lazy rendering.
        # Extra bottom padding (`96`) ensures content scrolls cleanly above the floating Write button.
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
        # Wrap only the body inside `ft.SafeArea` (not the bottom `NavigationBar`).
        self.root = ft.SafeArea(content=self._body_list, expand=True)

    def refresh(self) -> None:
        """Query fresh data from `EntryService` and rebuild the Home screen controls."""
        svc = self.state.entry_service
        settings = self.state.settings
        today = today_iso()

        # Greeting header (Lora serif heading + muted date subtitle).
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

        # Draft recovery banner (only visible when an uncommitted draft exists in SQLite).
        draft: Optional[Draft] = svc.get_active_draft()
        if draft is not None:
            controls.append(self._build_draft_banner(draft))

        # Daily prompt card.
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

        # Monthly calm stats strip (queried using SQL aggregates — fast even for huge journals).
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

        # Recent entries section (up to 3 latest saved pages) or warm first-launch empty state.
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
                            # Tab index 1 switches directly to History.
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
        """Render the warm-bordered banner letting users resume or discard an uncommitted draft."""
        label = draft.title.strip() if draft.title and draft.title.strip() else "Unfinished entry"
        # Use the single shared word-count helper so banner matches the Editor exactly.
        draft_words = format_word_count(count_words(draft.content))
        # Distinguish unsaved edits to an existing entry from a brand-new draft.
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
        """Ask for confirmation before permanently removing an uncommitted draft."""
        show_confirm_dialog(
            self.page,
            title="Discard draft?",
            message="Your unfinished writing will be removed permanently.",
            confirm_label="Discard",
            destructive=True,
            on_confirm=self._discard_draft,
        )

    def _discard_draft(self) -> None:
        """Delete only `active_draft` (leaves saved entries untouched) and refresh Home."""
        self.state.entry_service.discard_draft()
        self.refresh()
        self.page.update()

    def _shuffle_prompt(self) -> None:
        """Pick a different random prompt and redraw Home."""
        exclude = self._current_prompt.id if self._current_prompt else None
        self._current_prompt = self.state.entry_service.shuffle_prompt(exclude_id=exclude)
        self.refresh()
        self.page.update()

    def _write_from_prompt(self, prompt: WritingPrompt) -> None:
        """Open a fresh Editor page pre-linked to the displayed daily prompt."""
        self.state.open_editor(
            EditorLaunchArgs(initial_date=today_iso(), prompt_id=prompt.id)
        )

    def _open_entry(self, entry: Entry) -> None:
        """Open an existing saved entry in calm Reading View."""
        self.state.open_editor(
            EditorLaunchArgs(entry_id=entry.id, start_in_read_mode=True)
        )
