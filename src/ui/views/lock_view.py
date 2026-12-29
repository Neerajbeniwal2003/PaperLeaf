"""
MODULE OVERVIEW:
This file implements the optional offline passcode lock screen shown when the user
has enabled PIN protection in Settings.

WHAT THIS FILE DOES:
1. Displays a centered calm lock emblem, Paperleaf wordmark, numeric PIN input, and Unlock button.
2. Verifies the typed PIN against the salted PBKDF2-HMAC-SHA256 hash stored in `AppSettings`.
3. Marks `state.unlocked = True` and invokes `on_unlocked()` when the PIN matches.

IMPORTANT COMPONENTS:
- LockView.reset: Clears any prior input and error text before displaying the lock screen.
- LockView._attempt_unlock: Checks the entered passcode via `LockService.verify_pin()`.

CONNECTIONS:
- Depends on: `flet`, `LockService`, `AppState`, `primary_button`, `ui.theme`.
- Used by: `AppRouter` (`src/ui/router.py`).
"""

from __future__ import annotations

from typing import Callable

import flet as ft

from services import LockService
from state.app_state import AppState
from ui.components.buttons import primary_button
from ui.theme import Colors, Fonts, Radii


class LockView:
    def __init__(self, page: ft.Page, state: AppState, on_unlocked: Callable[[], None]) -> None:
        self.page = page
        self.state = state
        # Callback provided by `AppRouter` to reveal the previously active tab on success.
        self._on_unlocked = on_unlocked

        # ft.TextField configured for masked numeric passcode entry.
        self._pin_field = ft.TextField(
            hint_text="Enter passcode",
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            text_align=ft.TextAlign.CENTER,
            max_length=6,
            autofocus=True,
            width=220,
            filled=True,
            bgcolor=Colors.SURFACE_CARD,
            border_color=Colors.BORDER,
            focused_border_color=Colors.PRIMARY,
            border_radius=Radii.INPUT,
            text_style=ft.TextStyle(
                font_family=Fonts.SERIF_SEMIBOLD,
                size=22,
                color=Colors.TEXT_PRIMARY,
                letter_spacing=6,
            ),
            # Pressing the keyboard Done/Enter key also submits the passcode.
            on_submit=self._attempt_unlock,
        )
        # Hidden error label revealed only when an incorrect PIN is submitted.
        self._error = ft.Text(
            "",
            font_family=Fonts.SANS_MEDIUM,
            size=13,
            color=Colors.DANGER,
            visible=False,
        )

        # ft.SafeArea: Adds automatic padding so content never hides behind notches,
        # status bars, or Android's bottom gesture bar.
        self.root = ft.SafeArea(
            expand=True,
            content=ft.Container(
                expand=True,
                bgcolor=Colors.BG_CANVAS,
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(horizontal=32),
                content=ft.Column(
                    controls=[
                        ft.Container(
                            content=ft.Icon(ft.Icons.LOCK_OUTLINE_ROUNDED, size=32, color=Colors.PRIMARY),
                            width=72,
                            height=72,
                            border_radius=36,
                            bgcolor=Colors.SURFACE_MUTED,
                            border=ft.Border.all(1, Colors.BORDER),
                            alignment=ft.Alignment.CENTER,
                        ),
                        ft.Text(
                            "Paperleaf",
                            font_family=Fonts.SERIF_SEMIBOLD,
                            size=26,
                            color=Colors.TEXT_PRIMARY,
                        ),
                        ft.Text(
                            "Your quiet space is locked.",
                            font_family=Fonts.SANS_REGULAR,
                            size=14,
                            color=Colors.TEXT_MUTED,
                        ),
                        ft.Container(height=8),
                        self._pin_field,
                        self._error,
                        ft.Container(
                            content=primary_button("Unlock", self._attempt_unlock, expand=True),
                            width=220,
                        ),
                    ],
                    spacing=12,
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ),
        )

    def reset(self) -> None:
        """Clear previous passcode input and error feedback when showing the lock screen."""
        self._pin_field.value = ""
        self._error.visible = False

    def _attempt_unlock(self, _=None) -> None:
        """Verify the entered passcode against the salted hash in `AppSettings`."""
        s = self.state.settings
        if LockService.verify_pin(self._pin_field.value or "", s.pin_hash, s.pin_salt):
            self._error.visible = False
            self.state.unlocked = True
            self._on_unlocked()
        else:
            self._error.value = "Incorrect passcode. Please try again."
            self._error.visible = True
            self._pin_field.value = ""
            self.page.update()
