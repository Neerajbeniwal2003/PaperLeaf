"""
MODULE OVERVIEW:
This file builds Paperleaf's paper-inspired card components used across Home,
History, Calendar, and Settings.

WHAT THIS FILE DOES:
1. Provides `cozy_card()` as the base ivory container with hairline border and warm shadow.
2. Provides `entry_card()` to preview one saved diary entry (date badge, title, snippet,
   favorite star, mood/tags, or consistent word count via `format_word_count`).
3. Provides `stat_pill()` for the Home monthly overview numbers.
4. Provides `prompt_card()` with a caramel left accent bar, shuffle button, and write action.
5. Provides `section_header()` for uppercase tracked labels with optional trailing link.

IMPORTANT COMPONENTS:
- cozy_card / entry_card / stat_pill / prompt_card / section_header.

CONNECTIONS:
- Depends on: `flet`, `models` (`Entry`, `WritingPrompt`), `ui.components.chips`,
  `ui.theme`, `utils.dates`, and `utils.text`.
- Used by: `HomeView`, `HistoryView`, `CalendarView`, `SettingsView`, and `test_reading_view.py`.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from models import Entry, WritingPrompt
from ui.components.chips import mood_pill, tag_badge
from ui.theme import Colors, Fonts, Radii, Spacing, soft_card_shadow
from utils.dates import day_number, weekday_short
from utils.text import format_word_count, make_snippet


def cozy_card(
    content: ft.Control,
    padding: Optional[ft.Padding] = None,
    on_click: Optional[Callable] = None,
    bgcolor: str = Colors.SURFACE_CARD,
    border_color: str = Colors.BORDER,
    with_shadow: bool = True,
) -> ft.Container:
    """Base warm ivory card with subtle hairline border and soft shadow."""
    # ft.Container is used instead of `ft.Card` so we have exact control over the
    # 1px warm border, custom corner radius, and soft walnut-tinted drop shadow.
    return ft.Container(
        content=content,
        bgcolor=bgcolor,
        border=ft.Border.all(1, border_color),
        border_radius=Radii.CARD,
        padding=padding or ft.Padding.symmetric(horizontal=18, vertical=16),
        shadow=soft_card_shadow() if with_shadow else None,
        ink=on_click is not None,
        on_click=on_click,
    )


def entry_card(
    entry: Entry,
    on_tap: Callable[[Entry], None],
    show_date_badge: bool = True,
    snippet_chars: int = 110,
) -> ft.Container:
    """Paper-inspired diary entry preview card."""
    # Top row: entry title (expands to fill space) + optional favorite star icon.
    title_row_controls: list[ft.Control] = [
        ft.Text(
            entry.display_title,
            font_family=Fonts.SERIF_MEDIUM,
            size=16.5,
            color=Colors.TEXT_PRIMARY,
            max_lines=1,
            # Adds "…" at the end if the title is wider than one line.
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
        )
    ]
    if entry.is_favorite:
        # ft.Icon draws a Material vector glyph (here a rounded star).
        title_row_controls.append(
            ft.Icon(ft.Icons.STAR_ROUNDED, size=17, color=Colors.SECONDARY)
        )

    body_controls: list[ft.Control] = [
        ft.Row(
            controls=title_row_controls,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )
    ]

    snippet = make_snippet(entry.content, title=entry.title, max_chars=snippet_chars)
    if snippet:
        # IMPORTANT FLET GOTCHA:
        # Always set line spacing via `style=ft.TextStyle(height=1.42)`, NOT `ft.Text(height=1.42)`.
        # On `ft.Text`, `height=` sets a fixed pixel box height (which would squash text to 1.42 px!).
        body_controls.append(
            ft.Text(
                snippet,
                style=ft.TextStyle(
                    font_family=Fonts.SANS_REGULAR,
                    size=13.5,
                    color=Colors.TEXT_SECONDARY,
                    height=1.42,
                ),
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
        )

    # Bottom metadata row: mood pill, up to 2 tags, "+N" overflow, or word count fallback.
    meta_controls: list[ft.Control] = []
    pill = mood_pill(entry.mood, compact=True)
    if pill:
        meta_controls.append(pill)
    for t in entry.tags[:2]:
        meta_controls.append(tag_badge(t))
    if len(entry.tags) > 2:
        meta_controls.append(
            ft.Text(
                f"+{len(entry.tags) - 2}",
                font_family=Fonts.SANS_MEDIUM,
                size=11.5,
                color=Colors.TEXT_MUTED,
            )
        )
    # Show formatted word count when the entry has neither a mood nor tags.
    if not meta_controls:
        meta_controls.append(
            ft.Text(
                format_word_count(entry.word_count),
                font_family=Fonts.SANS_REGULAR,
                size=12,
                color=Colors.TEXT_MUTED,
            )
        )

    body_controls.append(
        ft.Row(
            controls=meta_controls,
            spacing=6,
            # `wrap=True` moves extra pills onto a second line on narrow Android screens.
            wrap=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
    )

    # ft.Column stacks title, snippet, and metadata vertically.
    text_column = ft.Column(controls=body_controls, spacing=6, expand=True)

    if show_date_badge:
        # Tear-off calendar badge showing day number above weekday abbreviation ("28 / MON").
        date_badge = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text(
                        day_number(entry.entry_date),
                        font_family=Fonts.SERIF_SEMIBOLD,
                        size=18,
                        color=Colors.PRIMARY,
                    ),
                    ft.Text(
                        weekday_short(entry.entry_date),
                        font_family=Fonts.SANS_SEMIBOLD,
                        size=10,
                        color=Colors.TEXT_MUTED,
                    ),
                ],
                spacing=0,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            width=48,
            padding=ft.Padding.symmetric(vertical=8),
            bgcolor=Colors.SURFACE_MUTED,
            border_radius=Radii.BADGE,
        )
        inner = ft.Row(
            controls=[date_badge, text_column],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
    else:
        inner = text_column

    return cozy_card(
        content=inner,
        padding=ft.Padding.symmetric(horizontal=14, vertical=14),
        # Lambda adapts Flet's click event `(e)` into our simpler callback `on_tap(entry)`.
        on_click=lambda _: on_tap(entry),
    )


def stat_pill(value: str, label: str) -> ft.Container:
    """Calm monthly stat pill for Home overview."""
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(
                    value,
                    font_family=Fonts.SERIF_SEMIBOLD,
                    size=20,
                    color=Colors.PRIMARY,
                ),
                ft.Text(
                    label,
                    font_family=Fonts.SANS_MEDIUM,
                    size=11.5,
                    color=Colors.TEXT_SECONDARY,
                ),
            ],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=Colors.SURFACE_CARD,
        border=ft.Border.all(1, Colors.BORDER_SUBTLE),
        border_radius=Radii.CARD,
        padding=ft.Padding.symmetric(horizontal=10, vertical=13),
        # `expand=True` lets all 3 pills share the Row width equally.
        expand=True,
    )


def prompt_card(
    prompt: WritingPrompt,
    on_write: Callable[[WritingPrompt], None],
    on_shuffle: Callable[[], None],
) -> ft.Container:
    """Warm paper prompt card with soft caramel left accent bar."""
    return ft.Container(
        content=ft.Row(
            controls=[
                # Thin vertical caramel bar along the left edge (works because `intrinsic_height=True`).
                ft.Container(
                    width=3.5,
                    bgcolor=Colors.SECONDARY,
                    border_radius=4,
                    margin=ft.Margin.only(top=2, bottom=2),
                ),
                ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Row(
                                    controls=[
                                        ft.Icon(
                                            ft.Icons.AUTO_AWESOME_ROUNDED,
                                            size=14,
                                            color=Colors.SECONDARY,
                                        ),
                                        ft.Text(
                                            "DAILY PROMPT",
                                            font_family=Fonts.SANS_SEMIBOLD,
                                            size=10.5,
                                            color=Colors.TEXT_MUTED,
                                        ),
                                    ],
                                    spacing=5,
                                ),
                                # ft.IconButton: Compact tappable icon with tooltip and ripple.
                                ft.IconButton(
                                    icon=ft.Icons.REFRESH_ROUNDED,
                                    icon_size=18,
                                    icon_color=Colors.TEXT_SECONDARY,
                                    tooltip="Another prompt",
                                    padding=0,
                                    width=32,
                                    height=32,
                                    on_click=lambda _: on_shuffle(),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        # Line spacing placed inside `ft.TextStyle(height=1.45)` (not `ft.Text.height`).
                        ft.Text(
                            f"“{prompt.text}”",
                            style=ft.TextStyle(
                                font_family=Fonts.SERIF_ITALIC,
                                size=15.5,
                                color=Colors.TEXT_PRIMARY,
                                height=1.45,
                            ),
                        ),
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.Text(
                                        "Write about this",
                                        font_family=Fonts.SANS_SEMIBOLD,
                                        size=12.5,
                                        color=Colors.PRIMARY,
                                    ),
                                    ft.Icon(
                                        ft.Icons.ARROW_FORWARD_ROUNDED,
                                        size=14,
                                        color=Colors.PRIMARY,
                                    ),
                                ],
                                spacing=4,
                                tight=True,
                            ),
                            padding=ft.Padding.only(top=4),
                            ink=True,
                            on_click=lambda _: on_write(prompt),
                        ),
                    ],
                    spacing=6,
                    expand=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.START,
            # `intrinsic_height=True` stretches the vertical accent bar to match the Column's height.
            intrinsic_height=True,
        ),
        bgcolor=Colors.SURFACE_MUTED,
        border=ft.Border.all(1, Colors.BORDER),
        border_radius=Radii.CARD,
        padding=ft.Padding.only(left=14, right=14, top=12, bottom=14),
    )


def section_header(
    title: str,
    action_label: Optional[str] = None,
    on_action: Optional[Callable] = None,
) -> ft.Row:
    """Render an uppercase section heading with an optional trailing action link."""
    controls: list[ft.Control] = [
        ft.Text(
            title.upper(),
            font_family=Fonts.SANS_SEMIBOLD,
            size=11,
            color=Colors.TEXT_MUTED,
        )
    ]
    if action_label and on_action:
        controls.append(
            ft.GestureDetector(
                content=ft.Row(
                    controls=[
                        ft.Text(
                            action_label,
                            font_family=Fonts.SANS_SEMIBOLD,
                            size=12.5,
                            color=Colors.PRIMARY,
                        ),
                        ft.Icon(ft.Icons.ARROW_FORWARD_ROUNDED, size=14, color=Colors.PRIMARY),
                    ],
                    spacing=3,
                    tight=True,
                ),
                on_tap=lambda _: on_action(),
            )
        )
    return ft.Row(
        controls=controls,
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
