"""
MODULE OVERVIEW:
This file renders the calm centered empty-state view shown when there are no diary
entries yet or when a search/filter produces zero matches.

WHAT THIS FILE DOES:
1. Displays a soft circular icon badge, serif heading, descriptive subtitle, and optional CTA button.

IMPORTANT COMPONENTS:
- empty_state: Reusable helper returning a padded `ft.Container`.

CONNECTIONS:
- Depends on: `flet`, `ui.components.buttons` (`primary_button`, `secondary_button`), `ui.theme`.
- Used by: `HomeView` and `HistoryView`.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from ui.components.buttons import primary_button, secondary_button
from ui.theme import Colors, Fonts, Radii


def empty_state(
    icon: ft.IconData,
    title: str,
    subtitle: str,
    cta_label: Optional[str] = None,
    on_cta: Optional[Callable] = None,
    cta_secondary: bool = False,
) -> ft.Container:
    """Build a friendly empty-state placeholder with an optional action button."""
    controls: list[ft.Control] = [
        # Soft rounded icon badge echoing a notebook seal.
        ft.Container(
            content=ft.Icon(icon, size=32, color=Colors.PRIMARY),
            width=68,
            height=68,
            border_radius=Radii.PILL + 12,
            bgcolor=Colors.SURFACE_MUTED,
            border=ft.Border.all(1, Colors.BORDER),
            alignment=ft.Alignment.CENTER,
        ),
        ft.Text(
            title,
            font_family=Fonts.SERIF_MEDIUM,
            size=19,
            color=Colors.TEXT_PRIMARY,
            text_align=ft.TextAlign.CENTER,
        ),
        ft.Text(
            subtitle,
            font_family=Fonts.SANS_REGULAR,
            size=14,
            color=Colors.TEXT_SECONDARY,
            text_align=ft.TextAlign.CENTER,
            # Limit line width so paragraphs stay comfortably readable.
            width=260,
        ),
    ]
    if cta_label and on_cta:
        # Use a softer secondary button for actions like "Clear filters".
        btn = (
            secondary_button(cta_label, on_cta)
            if cta_secondary
            else primary_button(cta_label, on_cta, icon=ft.Icons.EDIT_OUTLINED)
        )
        controls.append(ft.Container(content=btn, margin=ft.Margin.only(top=8)))

    return ft.Container(
        content=ft.Column(
            controls=controls,
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        alignment=ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(horizontal=24, vertical=36),
    )
