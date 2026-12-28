"""Reusable button helpers matching the Warm & Cozy design system."""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from ui.theme import Colors, Fonts, Radii


def primary_button(
    label: str,
    on_click: Callable,
    icon: Optional[ft.IconData] = None,
    height: float = 48,
    expand: bool = False,
    disabled: bool = False,
) -> ft.FilledButton:
    return ft.FilledButton(
        content=ft.Text(
            label,
            font_family=Fonts.SANS_SEMIBOLD,
            size=14.5,
            color=Colors.TEXT_ON_PRIMARY if not disabled else Colors.TEXT_MUTED,
        ),
        icon=icon,
        icon_color=Colors.TEXT_ON_PRIMARY,
        bgcolor=Colors.PRIMARY,
        color=Colors.TEXT_ON_PRIMARY,
        disabled=disabled,
        expand=expand,
        height=height,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=Radii.BUTTON),
            padding=ft.Padding.symmetric(horizontal=20, vertical=12),
            elevation=0,
            bgcolor={
                ft.ControlState.DEFAULT: Colors.PRIMARY,
                ft.ControlState.PRESSED: Colors.PRIMARY_PRESSED,
                ft.ControlState.DISABLED: Colors.BORDER,
            },
        ),
        on_click=on_click,
    )


def secondary_button(
    label: str,
    on_click: Callable,
    icon: Optional[ft.IconData] = None,
    height: float = 44,
    bgcolor: str = Colors.SURFACE_MUTED,
) -> ft.Button:
    return ft.Button(
        content=ft.Text(
            label,
            font_family=Fonts.SANS_MEDIUM,
            size=13.5,
            color=Colors.TEXT_PRIMARY,
        ),
        icon=icon,
        icon_color=Colors.PRIMARY,
        bgcolor=bgcolor,
        color=Colors.TEXT_PRIMARY,
        height=height,
        elevation=0,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=Radii.BUTTON),
            padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            side=ft.BorderSide(width=1, color=Colors.BORDER),
        ),
        on_click=on_click,
    )


def danger_button(
    label: str,
    on_click: Callable,
    height: float = 44,
) -> ft.FilledButton:
    return ft.FilledButton(
        content=ft.Text(
            label,
            font_family=Fonts.SANS_SEMIBOLD,
            size=14,
            color=Colors.TEXT_ON_PRIMARY,
        ),
        bgcolor=Colors.DANGER,
        color=Colors.TEXT_ON_PRIMARY,
        height=height,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=Radii.BUTTON),
            padding=ft.Padding.symmetric(horizontal=18, vertical=10),
            elevation=0,
        ),
        on_click=on_click,
    )
