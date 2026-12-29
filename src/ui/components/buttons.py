"""
MODULE OVERVIEW:
This file provides factory functions for Paperleaf's three styled button variants.

WHAT THIS FILE DOES:
1. Creates consistent primary (Warm Cocoa), secondary (outlined Oat), and danger (Muted Rust) buttons.
2. Uses Flet 1.x's `ft.FilledButton` and `ft.Button` (note: `ElevatedButton` was removed in Flet 1.x).

IMPORTANT COMPONENTS:
- primary_button: Main call-to-action button (Save, Unlock, Write your first entry).
- secondary_button: Soft secondary action button (Load more, Write for this day).
- danger_button: Destructive confirmation button (Delete, Turn off, Delete all).

CONNECTIONS:
- Depends on: `flet` and `ui.theme` (`Colors`, `Fonts`, `Radii`).
- Used by: `dialogs.py`, `empty_state.py`, `EditorView`, `HistoryView`, `CalendarView`,
  `SettingsView`, and `LockView`.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from ui.theme import Colors, Fonts, Radii


# FEATURE MODIFICATION GUIDE:
# To change button appearance (color, radius, padding, height), edit the properties here.
# To change what happens on tap, edit the `on_click` handler passed by the calling view.
def primary_button(
    label: str,
    on_click: Callable,
    icon: Optional[ft.IconData] = None,
    height: float = 48,
    expand: bool = False,
    disabled: bool = False,
) -> ft.FilledButton:
    """Create the primary Warm Cocoa filled button."""
    # ft.FilledButton:
    # A solid high-emphasis Material 3 button for the screen's main action.
    # `content` holds a control (here `ft.Text`); `on_click` runs when the user taps it.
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
        # ft.ButtonStyle allows per-state colors (normal, pressed, disabled) using a dict.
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
    """Create a calm outlined secondary button."""
    # ft.Button: Standard Flet 1.x button widget (replaces legacy `ft.ElevatedButton`).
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
            # Hairline border matches Paperleaf's stationery card outlines.
            side=ft.BorderSide(width=1, color=Colors.BORDER),
        ),
        on_click=on_click,
    )


def danger_button(
    label: str,
    on_click: Callable,
    height: float = 44,
) -> ft.FilledButton:
    """Create a muted-rust confirmation button for destructive actions."""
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
