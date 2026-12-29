"""
MODULE OVERVIEW:
This file implements Screen 4 (Calendar) — an interactive monthly calendar view that
shows which days have diary entries (with mood-colored dots) and displays entries
for whichever date the user taps.

WHAT THIS FILE DOES:
1. Renders month navigation arrows (`‹`, `›`) and a "Today" jump pill.
2. Builds a 7-column calendar grid honoring the user's Monday/Sunday start-of-week setting.
3. Fetches lightweight `CalendarDaySummary` aggregates for the visible month only.
4. Lists all entries written on the selected date below the grid, with a quick `+` button
   to write a new entry pre-dated to that day.

IMPORTANT COMPONENTS:
- CalendarView.refresh: Fetches monthly summaries + selected day entries and rebuilds the view.
- CalendarView._change_month / _jump_today / _select_date: Month and date selection handlers.
- CalendarView._write_for_date / _open_entry: Opens `EditorView` via `AppState` callbacks.

CONNECTIONS:
- Depends on: `flet`, `models`, `AppState`, `EditorLaunchArgs`, `ui.components`, `ui.theme`,
  and `utils.dates`.
- Used by: `AppRouter` (`src/ui/router.py`).
"""

from __future__ import annotations

from datetime import date

import flet as ft

from models import CalendarDaySummary, Entry
from models.mood import get_mood
from state.app_state import AppState, EditorLaunchArgs
from ui.components.buttons import secondary_button
from ui.components.cards import cozy_card, entry_card
from ui.theme import Colors, Fonts, Radii, Spacing
from utils.dates import (
    build_month_grid,
    format_full_date,
    format_month_year,
    shift_month,
    weekday_labels,
)


class CalendarView:
    def __init__(self, page: ft.Page, state: AppState) -> None:
        self.page = page
        self.state = state
        # Default both the visible month and the selected day to today.
        today = date.today()
        self._year: int = today.year
        self._month: int = today.month
        self._selected_date: date = today

        self._body_list = ft.ListView(
            expand=True,
            spacing=Spacing.XL,
            padding=ft.Padding.only(
                left=Spacing.SCREEN_X,
                right=Spacing.SCREEN_X,
                top=Spacing.LG,
                bottom=28,
            ),
        )
        self.root = ft.SafeArea(content=self._body_list, expand=True)

    def refresh(self) -> None:
        """Query the visible month's dot summaries and the selected date's full entries."""
        svc = self.state.entry_service
        summaries: dict[str, CalendarDaySummary] = svc.get_calendar_summaries(
            self._year, self._month
        )
        selected_iso = self._selected_date.isoformat()
        day_entries: list[Entry] = svc.list_by_date(selected_iso)
        week_start = self.state.settings.week_start
        today = date.today()

        # Month header row: previous arrow, centered month/year title, next arrow, "Today" button.
        month_header = ft.Row(
            controls=[
                ft.IconButton(
                    icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
                    icon_color=Colors.TEXT_PRIMARY,
                    tooltip="Previous month",
                    on_click=lambda _: self._change_month(-1),
                ),
                ft.Text(
                    format_month_year(self._year, self._month),
                    font_family=Fonts.SERIF_SEMIBOLD,
                    size=20,
                    color=Colors.TEXT_PRIMARY,
                    text_align=ft.TextAlign.CENTER,
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                    icon_color=Colors.TEXT_PRIMARY,
                    tooltip="Next month",
                    on_click=lambda _: self._change_month(1),
                ),
                ft.Container(
                    content=ft.Text(
                        "Today",
                        font_family=Fonts.SANS_SEMIBOLD,
                        size=12,
                        color=Colors.PRIMARY,
                    ),
                    bgcolor=Colors.PRIMARY_SOFT,
                    border_radius=Radii.PILL,
                    padding=ft.Padding.symmetric(horizontal=11, vertical=6),
                    ink=True,
                    on_click=self._jump_today,
                ),
            ],
            spacing=2,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        # Weekday header row (7 equal columns via `expand=True`).
        weekday_row = ft.Row(
            controls=[
                ft.Container(
                    content=ft.Text(
                        lbl,
                        font_family=Fonts.SANS_SEMIBOLD,
                        size=11.5,
                        color=Colors.TEXT_MUTED,
                    ),
                    alignment=ft.Alignment.CENTER,
                    expand=True,
                    height=28,
                )
                for lbl in weekday_labels(week_start)
            ],
            spacing=2,
        )

        # Build week rows from the 2D calendar grid (`None` represents blank padding days).
        weeks = build_month_grid(self._year, self._month, week_start)
        grid_rows: list[ft.Control] = [weekday_row]

        for week in weeks:
            cells: list[ft.Control] = []
            for cell_date in week:
                if cell_date is None:
                    # Empty spacer cell keeps the remaining days aligned under the right weekday column.
                    cells.append(ft.Container(expand=True, height=46))
                    continue

                iso = cell_date.isoformat()
                summary = summaries.get(iso)
                is_selected = cell_date == self._selected_date
                is_today = cell_date == today

                # Choose dot tint: ivory on the selected cocoa circle, mood color (or caramel) otherwise.
                dot_color = None
                if summary is not None:
                    mood_opt = get_mood(summary.primary_mood)
                    if is_selected:
                        dot_color = Colors.TEXT_ON_PRIMARY
                    else:
                        dot_color = mood_opt.color if mood_opt else Colors.SECONDARY

                # Show up to 3 small dots indicating multiple entries on the same day.
                dots: list[ft.Control] = []
                if summary is not None and dot_color:
                    dot_count = min(summary.entry_count, 3)
                    dots = [
                        ft.Container(
                            width=4.5,
                            height=4.5,
                            border_radius=99,
                            bgcolor=dot_color,
                        )
                        for _ in range(dot_count)
                    ]

                cell = ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Text(
                                str(cell_date.day),
                                font_family=(
                                    Fonts.SANS_SEMIBOLD
                                    if (is_selected or is_today or summary)
                                    else Fonts.SANS_REGULAR
                                ),
                                size=14,
                                color=(
                                    Colors.TEXT_ON_PRIMARY
                                    if is_selected
                                    else (Colors.PRIMARY if is_today else Colors.TEXT_PRIMARY)
                                ),
                            ),
                            ft.Row(
                                controls=dots,
                                spacing=2,
                                alignment=ft.MainAxisAlignment.CENTER,
                                height=6,
                            ),
                        ],
                        spacing=2,
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=Colors.PRIMARY if is_selected else Colors.SURFACE_CARD,
                    # Delicate hairline ring highlights today's date when another day is selected.
                    border=(
                        ft.Border.all(1.2, Colors.PRIMARY)
                        if (is_today and not is_selected)
                        else None
                    ),
                    border_radius=Radii.BADGE + 4,
                    height=46,
                    expand=True,
                    ink=True,
                    # Default parameter `d=cell_date` captures THIS cell's exact date in the lambda.
                    on_click=lambda _, d=cell_date: self._select_date(d),
                )
                cells.append(cell)
            grid_rows.append(ft.Row(controls=cells, spacing=2))

        calendar_card = cozy_card(
            content=ft.Column(controls=grid_rows, spacing=4),
            padding=ft.Padding.symmetric(horizontal=10, vertical=12),
        )

        # Selected day header + quick "+" button to write an entry for that exact day.
        day_header = ft.Row(
            controls=[
                ft.Column(
                    controls=[
                        ft.Text(
                            format_full_date(selected_iso),
                            font_family=Fonts.SERIF_MEDIUM,
                            size=18,
                            color=Colors.TEXT_PRIMARY,
                        ),
                        ft.Text(
                            (
                                f"{len(day_entries)} {'entry' if len(day_entries) == 1 else 'entries'}"
                                if day_entries
                                else "Quiet day"
                            ),
                            font_family=Fonts.SANS_REGULAR,
                            size=12.5,
                            color=Colors.TEXT_MUTED,
                        ),
                    ],
                    spacing=1,
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.ADD_ROUNDED,
                    icon_color=Colors.TEXT_ON_PRIMARY,
                    bgcolor=Colors.PRIMARY,
                    tooltip="Write for this day",
                    on_click=lambda _: self._write_for_date(selected_iso),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        # Show cards for the selected day, or a calm placeholder prompt if none exist yet.
        if day_entries:
            entries_section: ft.Control = ft.Column(
                controls=[
                    entry_card(e, on_tap=self._open_entry, show_date_badge=False)
                    for e in day_entries
                ],
                spacing=Spacing.MD,
            )
        else:
            entries_section = cozy_card(
                content=ft.Column(
                    controls=[
                        ft.Text(
                            "No entry written for this day yet.",
                            font_family=Fonts.SANS_REGULAR,
                            size=14,
                            color=Colors.TEXT_SECONDARY,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        secondary_button(
                            "Write for this day",
                            icon=ft.Icons.EDIT_OUTLINED,
                            on_click=lambda _: self._write_for_date(selected_iso),
                        ),
                    ],
                    spacing=12,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=Colors.SURFACE_MUTED,
                border_color=Colors.BORDER_SUBTLE,
                with_shadow=False,
                padding=ft.Padding.symmetric(horizontal=20, vertical=24),
            )

        self._body_list.controls = [
            month_header,
            calendar_card,
            ft.Column(controls=[day_header, entries_section], spacing=Spacing.MD),
        ]

    def _change_month(self, delta: int) -> None:
        """Move calendar forward (+1) or backward (-1) by one month."""
        self._year, self._month = shift_month(self._year, self._month, delta)
        self.refresh()
        self.page.update()

    def _jump_today(self, _=None) -> None:
        """Reset visible month and selection back to today's date."""
        today = date.today()
        self._year = today.year
        self._month = today.month
        self._selected_date = today
        self.refresh()
        self.page.update()

    def _select_date(self, chosen: date) -> None:
        """Select a tapped day cell and refresh the entries list beneath the grid."""
        self._selected_date = chosen
        self.refresh()
        self.page.update()

    def _write_for_date(self, iso_date: str) -> None:
        """Open a blank Editor page pre-dated to the selected calendar day."""
        self.state.open_editor(EditorLaunchArgs(initial_date=iso_date))

    def _open_entry(self, entry: Entry) -> None:
        """Open an existing entry from the selected day in Reading View."""
        self.state.open_editor(
            EditorLaunchArgs(entry_id=entry.id, start_in_read_mode=True)
        )
