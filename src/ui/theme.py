"""
MODULE OVERVIEW:
This file defines Paperleaf's complete "Warm & Cozy" design system and converts it
into a Flet Material 3 `ft.Theme`, plus provides the `show_toast()` feedback helper.

WHAT THIS FILE DOES:
1. Centralizes all color hex codes (`Colors`), bundled font family names (`Fonts`, `FONT_ASSETS`),
   spacing tokens (`Spacing`), and corner-radius tokens (`Radii`).
2. Builds subtle walnut-tinted shadows (`soft_card_shadow`, `fab_shadow`).
3. Constructs the global `ft.Theme` covering colors, fonts, transitions, dialogs,
   date pickers, bottom sheets, snackbars, and the bottom navigation bar.
4. Provides `show_toast()` for calm floating confirmation/error messages.

IMPORTANT COMPONENTS:
- Colors / Fonts / FONT_ASSETS / Spacing / Radii: Design tokens used across every view.
- build_flet_theme: Returns the configured `ft.Theme` applied in `src/main.py`.
- show_toast: Displays a transient floating `ft.SnackBar` via `page.show_dialog()`.

CONNECTIONS:
- Depends on: `flet`.
- Used by: `src/main.py`, `AppRouter`, every file in `src/ui/components/`, and every view.
"""

from __future__ import annotations

import flet as ft


# SAFE MODIFICATION GUIDE (UI Appearance):
# To restyle Paperleaf globally without touching screen logic, adjust these hex values.
class Colors:
    # Surfaces — layered cream and ivory tones create paper depth.
    BG_CANVAS = "#FAF5EE"        # Warm Cream
    SURFACE_CARD = "#FFFDF9"     # Soft Ivory
    SURFACE_MUTED = "#F3EAE0"    # Alabaster Oat
    SURFACE_INPUT = "#F7F1E8"    # Recessed paper fill

    # Brand & Accents — warm cocoa and caramel tones.
    PRIMARY = "#7A553B"          # Warm Cocoa
    PRIMARY_PRESSED = "#5C3D28"  # Espresso Bark
    SECONDARY = "#B5835A"        # Muted Caramel
    PRIMARY_SOFT = "#EADCCB"     # Toasted Latte

    # Borders & Dividers — hairline stationery lines.
    BORDER = "#E2D5C5"           # Warm Sand
    BORDER_SUBTLE = "#ECE2D6"    # Faint ruled stationery line

    # Ink Hierarchy (WCAG AA checked for comfortable mobile reading contrast).
    TEXT_PRIMARY = "#2F241C"     # Deep Walnut
    TEXT_SECONDARY = "#6B5B4E"   # Muted Umber
    TEXT_MUTED = "#7A6A5D"       # Warm Stone
    TEXT_ON_PRIMARY = "#FFFDF9"  # Soft Ivory on Cocoa

    # Semantic feedback colors (muted to stay peaceful, never harsh neon).
    DANGER = "#A64B3C"           # Muted Rust
    DANGER_SOFT = "#F6E8E5"
    SUCCESS = "#5F7A5D"          # Muted Sage
    SUCCESS_SOFT = "#E7EFE6"

    # Shadows — `#AARRGGBB` hex where `14` (~8%) and `26` (~15%) set alpha transparency.
    SHADOW_WARM = "#142F241C"    # ~8% walnut ink
    SHADOW_FLOAT = "#262F241C"   # ~15% walnut ink for FAB


# Font family keys registered with `page.fonts` in `src/main.py`.
# Each static `.ttf` weight needs its own key because Flet requires static fonts.
class Fonts:
    SERIF_REGULAR = "Lora"
    SERIF_MEDIUM = "LoraMedium"
    SERIF_SEMIBOLD = "LoraSemiBold"
    SERIF_ITALIC = "LoraItalic"

    SANS_REGULAR = "DMSans"
    SANS_MEDIUM = "DMSansMedium"
    SANS_SEMIBOLD = "DMSansSemiBold"


# Maps each font family name above to its path relative to `src/assets/`.
FONT_ASSETS: dict[str, str] = {
    Fonts.SERIF_REGULAR: "fonts/Lora-Regular.ttf",
    Fonts.SERIF_MEDIUM: "fonts/Lora-Medium.ttf",
    Fonts.SERIF_SEMIBOLD: "fonts/Lora-SemiBold.ttf",
    Fonts.SERIF_ITALIC: "fonts/Lora-Italic.ttf",
    Fonts.SANS_REGULAR: "fonts/DMSans-Regular.ttf",
    Fonts.SANS_MEDIUM: "fonts/DMSans-Medium.ttf",
    Fonts.SANS_SEMIBOLD: "fonts/DMSans-SemiBold.ttf",
}


# Spacing scale (in logical pixels / dp) based on a 4dp grid for consistent rhythm.
class Spacing:
    XS = 4
    SM = 8
    MD = 12
    LG = 16
    SCREEN_X = 20
    XL = 24
    XXL = 32


# Corner-radius scale for cards, inputs, pills, buttons, and bottom sheets.
class Radii:
    BADGE = 10
    INPUT = 14
    BUTTON = 14
    CARD = 18
    PILL = 20
    SHEET = 24


def soft_card_shadow() -> list[ft.BoxShadow]:
    """Return a subtle downward paper shadow used on `cozy_card`."""
    # ft.BoxShadow:
    # Describes a soft drop shadow around an `ft.Container`.
    # `blur_radius` softens the edge; `offset=ft.Offset(0, 3)` shifts it 3dp downward.
    return [
        ft.BoxShadow(
            spread_radius=0,
            blur_radius=12,
            color=Colors.SHADOW_WARM,
            offset=ft.Offset(0, 3),
        )
    ]


def fab_shadow() -> list[ft.BoxShadow]:
    """Return a slightly stronger shadow for floating action buttons."""
    return [
        ft.BoxShadow(
            spread_radius=0,
            blur_radius=16,
            color=Colors.SHADOW_FLOAT,
            offset=ft.Offset(0, 6),
        )
    ]


def build_flet_theme() -> ft.Theme:
    """Build Material 3 theme anchored to the Warm & Cozy cream palette."""
    # ft.Theme:
    # Global visual styling object attached to `page.theme`.
    # Defines default font, Material 3 ColorScheme, transitions, and component themes.
    return ft.Theme(
        font_family=Fonts.SANS_REGULAR,
        # ft.ColorScheme maps semantic Material roles (primary, surface, outline, error) to our hex colors.
        color_scheme=ft.ColorScheme(
            primary=Colors.PRIMARY,
            on_primary=Colors.TEXT_ON_PRIMARY,
            primary_container=Colors.PRIMARY_SOFT,
            on_primary_container=Colors.TEXT_PRIMARY,
            secondary=Colors.SECONDARY,
            on_secondary=Colors.TEXT_ON_PRIMARY,
            surface=Colors.SURFACE_CARD,
            on_surface=Colors.TEXT_PRIMARY,
            on_surface_variant=Colors.TEXT_SECONDARY,
            outline=Colors.BORDER,
            outline_variant=Colors.BORDER_SUBTLE,
            error=Colors.DANGER,
            on_error=Colors.TEXT_ON_PRIMARY,
            surface_container=Colors.SURFACE_MUTED,
            surface_container_lowest=Colors.SURFACE_CARD,
            surface_container_low=Colors.BG_CANVAS,
            surface_container_high=Colors.PRIMARY_SOFT,
        ),
        scaffold_bgcolor=Colors.BG_CANVAS,
        # Smooth slide transitions matching mobile expectations on Android and iOS.
        page_transitions=ft.PageTransitionsTheme(
            android=ft.PageTransitionTheme.CUPERTINO,
            ios=ft.PageTransitionTheme.CUPERTINO,
        ),
        # Theme applied automatically to every `ft.DatePicker`.
        date_picker_theme=ft.DatePickerTheme(
            bgcolor=Colors.SURFACE_CARD,
            header_bgcolor=Colors.PRIMARY,
            header_foreground_color=Colors.TEXT_ON_PRIMARY,
            divider_color=Colors.BORDER_SUBTLE,
        ),
        # Theme applied automatically to every `ft.AlertDialog`.
        # ft.TextStyle controls font family, size, color, and (when needed) line height.
        dialog_theme=ft.DialogTheme(
            bgcolor=Colors.SURFACE_CARD,
            title_text_style=ft.TextStyle(
                font_family=Fonts.SERIF_MEDIUM,
                size=20,
                color=Colors.TEXT_PRIMARY,
            ),
            content_text_style=ft.TextStyle(
                font_family=Fonts.SANS_REGULAR,
                size=14.5,
                color=Colors.TEXT_SECONDARY,
            ),
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        ),
        # Theme for modal bottom sheets (Mood picker, Tag picker, Tag filter).
        bottom_sheet_theme=ft.BottomSheetTheme(
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(
                radius=ft.BorderRadius.only(top_left=Radii.SHEET, top_right=Radii.SHEET)
            ),
        ),
        # Note: Flet 1.x spells this theme property `snackbar_theme` (lowercase `b`).
        snackbar_theme=ft.SnackBarTheme(
            bgcolor=Colors.TEXT_PRIMARY,
            content_text_style=ft.TextStyle(
                font_family=Fonts.SANS_MEDIUM,
                size=13.5,
                color=Colors.SURFACE_CARD,
            ),
            shape=ft.RoundedRectangleBorder(radius=Radii.BUTTON),
            behavior=ft.SnackBarBehavior.FLOATING,
        ),
        # Theme for the bottom `ft.NavigationBar` hosting Home, History, Calendar, and Settings.
        navigation_bar_theme=ft.NavigationBarTheme(
            bgcolor=Colors.SURFACE_CARD,
            indicator_color=Colors.PRIMARY_SOFT,
            indicator_shape=ft.RoundedRectangleBorder(radius=Radii.PILL),
            height=68,
            elevation=0,
        ),
    )


def show_toast(page: ft.Page, message: str, is_error: bool = False) -> None:
    """Display a calm, transient floating snackbar."""
    # ft.SnackBar:
    # A brief message banner that pops up at the bottom and auto-dismisses after `duration` ms.
    snack = ft.SnackBar(
        content=ft.Text(
            message,
            color=Colors.SURFACE_CARD,
            font_family=Fonts.SANS_MEDIUM,
            size=13.5,
        ),
        bgcolor=Colors.DANGER if is_error else Colors.TEXT_PRIMARY,
        behavior=ft.SnackBarBehavior.FLOATING,
        margin=ft.Margin.only(left=16, right=16, bottom=16),
        duration=2600,
    )
    # In Flet 1.2.2, SnackBars, AlertDialogs, BottomSheets, and DatePickers all open via `show_dialog()`.
    page.show_dialog(snack)
