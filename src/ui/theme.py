"""Warm & Cozy Design System tokens and Flet theme builders for Paperleaf."""

from __future__ import annotations

import flet as ft


class Colors:
    # Surfaces
    BG_CANVAS = "#FAF5EE"        # Warm Cream
    SURFACE_CARD = "#FFFDF9"     # Soft Ivory
    SURFACE_MUTED = "#F3EAE0"    # Alabaster Oat
    SURFACE_INPUT = "#F7F1E8"    # Recessed paper fill

    # Brand & Accents
    PRIMARY = "#7A553B"          # Warm Cocoa
    PRIMARY_PRESSED = "#5C3D28"  # Espresso Bark
    SECONDARY = "#B5835A"        # Muted Caramel
    PRIMARY_SOFT = "#EADCCB"     # Toasted Latte

    # Borders & Dividers
    BORDER = "#E2D5C5"           # Warm Sand
    BORDER_SUBTLE = "#ECE2D6"    # Faint ruled stationery line

    # Ink Hierarchy (WCAG AA checked)
    TEXT_PRIMARY = "#2F241C"     # Deep Walnut
    TEXT_SECONDARY = "#6B5B4E"   # Muted Umber
    TEXT_MUTED = "#7A6A5D"       # Warm Stone
    TEXT_ON_PRIMARY = "#FFFDF9"  # Soft Ivory on Cocoa

    # Semantic
    DANGER = "#A64B3C"           # Muted Rust
    DANGER_SOFT = "#F6E8E5"
    SUCCESS = "#5F7A5D"          # Muted Sage
    SUCCESS_SOFT = "#E7EFE6"

    # Shadows (walnut tint, never harsh black)
    SHADOW_WARM = "#142F241C"    # ~8% walnut ink
    SHADOW_FLOAT = "#262F241C"   # ~15% walnut ink for FAB


class Fonts:
    SERIF_REGULAR = "Lora"
    SERIF_MEDIUM = "LoraMedium"
    SERIF_SEMIBOLD = "LoraSemiBold"
    SERIF_ITALIC = "LoraItalic"

    SANS_REGULAR = "DMSans"
    SANS_MEDIUM = "DMSansMedium"
    SANS_SEMIBOLD = "DMSansSemiBold"


FONT_ASSETS: dict[str, str] = {
    Fonts.SERIF_REGULAR: "fonts/Lora-Regular.ttf",
    Fonts.SERIF_MEDIUM: "fonts/Lora-Medium.ttf",
    Fonts.SERIF_SEMIBOLD: "fonts/Lora-SemiBold.ttf",
    Fonts.SERIF_ITALIC: "fonts/Lora-Italic.ttf",
    Fonts.SANS_REGULAR: "fonts/DMSans-Regular.ttf",
    Fonts.SANS_MEDIUM: "fonts/DMSans-Medium.ttf",
    Fonts.SANS_SEMIBOLD: "fonts/DMSans-SemiBold.ttf",
}


class Spacing:
    XS = 4
    SM = 8
    MD = 12
    LG = 16
    SCREEN_X = 20
    XL = 24
    XXL = 32


class Radii:
    BADGE = 10
    INPUT = 14
    BUTTON = 14
    CARD = 18
    PILL = 20
    SHEET = 24


def soft_card_shadow() -> list[ft.BoxShadow]:
    return [
        ft.BoxShadow(
            spread_radius=0,
            blur_radius=12,
            color=Colors.SHADOW_WARM,
            offset=ft.Offset(0, 3),
        )
    ]


def fab_shadow() -> list[ft.BoxShadow]:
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
    return ft.Theme(
        font_family=Fonts.SANS_REGULAR,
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
        page_transitions=ft.PageTransitionsTheme(
            android=ft.PageTransitionTheme.CUPERTINO,
            ios=ft.PageTransitionTheme.CUPERTINO,
        ),
        date_picker_theme=ft.DatePickerTheme(
            bgcolor=Colors.SURFACE_CARD,
            header_bgcolor=Colors.PRIMARY,
            header_foreground_color=Colors.TEXT_ON_PRIMARY,
            divider_color=Colors.BORDER_SUBTLE,
        ),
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
        bottom_sheet_theme=ft.BottomSheetTheme(
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(
                radius=ft.BorderRadius.only(top_left=Radii.SHEET, top_right=Radii.SHEET)
            ),
        ),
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
    page.show_dialog(snack)
