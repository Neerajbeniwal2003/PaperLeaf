"""Reusable Mood pills, Tag chips, and filter badge components."""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from models.mood import MoodOption, get_mood
from ui.theme import Colors, Fonts, Radii


def mood_pill(
    mood_key: Optional[str],
    compact: bool = False,
) -> Optional[ft.Container]:
    """Render a soft tinted pill with an organic dot for a mood."""
    mood: Optional[MoodOption] = get_mood(mood_key)
    if not mood:
        return None
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Container(
                    width=7 if compact else 8,
                    height=7 if compact else 8,
                    border_radius=99,
                    bgcolor=mood.color,
                ),
                ft.Text(
                    mood.label,
                    font_family=Fonts.SANS_MEDIUM,
                    size=11.5 if compact else 12.5,
                    color=Colors.TEXT_PRIMARY,
                ),
            ],
            spacing=5,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=mood.soft_bg,
        border_radius=Radii.PILL,
        padding=ft.Padding.symmetric(horizontal=9 if compact else 11, vertical=3 if compact else 5),
    )


def tag_badge(label: str, on_remove: Optional[Callable] = None) -> ft.Container:
    controls: list[ft.Control] = [
        ft.Text(
            f"#{label}",
            font_family=Fonts.SANS_MEDIUM,
            size=11.5,
            color=Colors.TEXT_SECONDARY,
        )
    ]
    if on_remove is not None:
        controls.append(
            ft.GestureDetector(
                content=ft.Icon(ft.Icons.CLOSE_ROUNDED, size=13, color=Colors.TEXT_MUTED),
                on_tap=on_remove,
            )
        )
    return ft.Container(
        content=ft.Row(controls=controls, spacing=4, tight=True),
        bgcolor=Colors.SURFACE_MUTED,
        border_radius=Radii.PILL,
        padding=ft.Padding.symmetric(horizontal=9, vertical=4),
    )


def filter_chip(
    label: str,
    selected: bool,
    on_click: Callable,
    dot_color: Optional[str] = None,
    icon: Optional[ft.IconData] = None,
) -> ft.Container:
    content_items: list[ft.Control] = []
    if dot_color:
        content_items.append(
            ft.Container(width=7, height=7, border_radius=99, bgcolor=dot_color)
        )
    if icon:
        content_items.append(
            ft.Icon(
                icon,
                size=14,
                color=Colors.TEXT_ON_PRIMARY if selected else Colors.PRIMARY,
            )
        )
    content_items.append(
        ft.Text(
            label,
            font_family=Fonts.SANS_MEDIUM,
            size=12.5,
            color=Colors.TEXT_ON_PRIMARY if selected else Colors.TEXT_PRIMARY,
        )
    )
    return ft.Container(
        content=ft.Row(
            controls=content_items,
            spacing=5,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=Colors.PRIMARY if selected else Colors.SURFACE_CARD,
        border=ft.Border.all(1, Colors.PRIMARY if selected else Colors.BORDER),
        border_radius=Radii.PILL,
        padding=ft.Padding.symmetric(horizontal=13, vertical=7),
        ink=True,
        on_click=on_click,
    )
