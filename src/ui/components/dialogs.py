"""Reusable dialogs and bottom sheets (confirm, mood picker, tag picker)."""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from models.mood import MOODS
from models.tag import Tag
from ui.components.buttons import danger_button, primary_button
from ui.components.chips import tag_badge
from ui.theme import Colors, Fonts, Radii
from utils.text import deduplicate_tags, normalize_tag


def show_confirm_dialog(
    page: ft.Page,
    *,
    title: str,
    message: str,
    confirm_label: str = "Confirm",
    cancel_label: str = "Cancel",
    destructive: bool = False,
    on_confirm: Callable[[], None],
    on_cancel: Optional[Callable[[], None]] = None,
) -> None:
    def close(_=None):
        page.pop_dialog()
        if on_cancel is not None:
            on_cancel()

    def confirm(_=None):
        page.pop_dialog()
        on_confirm()

    confirm_btn = (
        danger_button(confirm_label, confirm)
        if destructive
        else primary_button(confirm_label, confirm, height=42)
    )

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(title, font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.TEXT_PRIMARY),
        content=ft.Text(
            message,
            font_family=Fonts.SANS_REGULAR,
            size=14,
            color=Colors.TEXT_SECONDARY,
        ),
        actions=[
            ft.TextButton(
                content=ft.Text(cancel_label, color=Colors.TEXT_SECONDARY, font_family=Fonts.SANS_MEDIUM),
                on_click=close,
            ),
            confirm_btn,
        ],
        actions_alignment=ft.MainAxisAlignment.END,
        bgcolor=Colors.SURFACE_CARD,
        shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
    )
    page.show_dialog(dialog)


def show_mood_picker_sheet(
    page: ft.Page,
    current_mood: Optional[str],
    on_select: Callable[[Optional[str]], None],
) -> None:
    def pick(mood_key: Optional[str]):
        page.pop_dialog()
        on_select(mood_key)

    tiles: list[ft.Control] = []
    for m in MOODS:
        is_active = m.key == current_mood
        tiles.append(
            ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Container(width=12, height=12, border_radius=99, bgcolor=m.color),
                        ft.Text(
                            m.label,
                            font_family=Fonts.SANS_SEMIBOLD if is_active else Fonts.SANS_MEDIUM,
                            size=14,
                            color=Colors.TEXT_PRIMARY,
                            expand=True,
                        ),
                        ft.Icon(
                            ft.Icons.CHECK_ROUNDED,
                            size=18,
                            color=Colors.PRIMARY,
                            visible=is_active,
                        ),
                    ],
                    spacing=12,
                ),
                bgcolor=m.soft_bg if is_active else Colors.SURFACE_INPUT,
                border=ft.Border.all(1.2 if is_active else 1, m.color if is_active else Colors.BORDER_SUBTLE),
                border_radius=Radii.BUTTON,
                padding=ft.Padding.symmetric(horizontal=16, vertical=12),
                ink=True,
                on_click=lambda _, k=m.key: pick(k),
            )
        )

    sheet = ft.BottomSheet(
        content=ft.Container(
            content=ft.Column(
                controls=[
                    ft.Container(
                        width=40,
                        height=4,
                        border_radius=4,
                        bgcolor=Colors.BORDER,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Row(
                        controls=[
                            ft.Text(
                                "How did today feel?",
                                font_family=Fonts.SERIF_MEDIUM,
                                size=19,
                                color=Colors.TEXT_PRIMARY,
                            ),
                            ft.TextButton(
                                content=ft.Text("Clear", color=Colors.TEXT_MUTED, font_family=Fonts.SANS_MEDIUM),
                                on_click=lambda _: pick(None),
                                visible=current_mood is not None,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Column(controls=tiles, spacing=8, tight=True),
                ],
                spacing=12,
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.only(left=20, right=20, top=12, bottom=24),
            bgcolor=Colors.SURFACE_CARD,
        ),
        bgcolor=Colors.SURFACE_CARD,
    )
    page.show_dialog(sheet)


def show_tag_picker_sheet(
    page: ft.Page,
    selected_tags: list[str],
    existing_tags: list[Tag],
    on_done: Callable[[list[str]], None],
) -> None:
    chosen: list[str] = list(selected_tags)
    chosen_wrap = ft.Row(spacing=6, run_spacing=6, wrap=True)
    suggestions_wrap = ft.Row(spacing=6, run_spacing=6, wrap=True)
    new_tag_field = ft.TextField(
        hint_text="Add a tag (e.g. rain, books, tea)",
        hint_style=ft.TextStyle(color=Colors.TEXT_MUTED, font_family=Fonts.SANS_REGULAR),
        text_style=ft.TextStyle(color=Colors.TEXT_PRIMARY, font_family=Fonts.SANS_REGULAR, size=14),
        filled=True,
        bgcolor=Colors.SURFACE_INPUT,
        border_color=Colors.BORDER,
        focused_border_color=Colors.PRIMARY,
        border_radius=Radii.INPUT,
        content_padding=ft.Padding.symmetric(horizontal=14, vertical=10),
        expand=True,
    )

    def refresh_chips():
        chosen_lower = {t.lower() for t in chosen}
        chosen_wrap.controls = [
            tag_badge(t, on_remove=lambda _, name=t: remove_tag(name))
            for t in chosen
        ] or [
            ft.Text(
                "No tags attached yet.",
                font_family=Fonts.SANS_REGULAR,
                size=12.5,
                color=Colors.TEXT_MUTED,
            )
        ]

        suggestions_wrap.controls = []
        for tag in existing_tags:
            if tag.name in chosen_lower:
                continue
            suggestions_wrap.controls.append(
                ft.Container(
                    content=ft.Text(
                        f"+ #{tag.display_name}",
                        font_family=Fonts.SANS_MEDIUM,
                        size=12,
                        color=Colors.PRIMARY,
                    ),
                    bgcolor=Colors.SURFACE_CARD,
                    border=ft.Border.all(1, Colors.BORDER),
                    border_radius=Radii.PILL,
                    padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                    ink=True,
                    on_click=lambda _, d=tag.display_name: add_tag_value(d),
                )
            )
        page.update()

    def add_tag_value(raw: str):
        key, display = normalize_tag(raw)
        if not key:
            return
        if key not in {t.lower() for t in chosen}:
            chosen.append(display)
        new_tag_field.value = ""
        refresh_chips()

    def remove_tag(name: str):
        chosen[:] = [t for t in chosen if t.lower() != name.lower()]
        refresh_chips()

    new_tag_field.on_submit = lambda e: add_tag_value(e.control.value or "")

    def finish(_=None):
        pending = (new_tag_field.value or "").strip()
        if pending:
            chosen.extend(deduplicate_tags([pending]))
        final = deduplicate_tags(chosen)
        page.pop_dialog()
        on_done(final)

    refresh_chips()

    sheet_controls: list[ft.Control] = [
        ft.Container(width=40, height=4, border_radius=4, bgcolor=Colors.BORDER),
        ft.Row(
            controls=[
                ft.Text("Tags", font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.TEXT_PRIMARY),
                ft.TextButton(
                    content=ft.Text("Done", color=Colors.PRIMARY, font_family=Fonts.SANS_SEMIBOLD),
                    on_click=finish,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        ft.Row(
            controls=[
                new_tag_field,
                ft.IconButton(
                    icon=ft.Icons.ADD_ROUNDED,
                    icon_color=Colors.TEXT_ON_PRIMARY,
                    bgcolor=Colors.PRIMARY,
                    on_click=lambda _: add_tag_value(new_tag_field.value or ""),
                ),
            ],
            spacing=8,
        ),
        ft.Container(content=chosen_wrap, alignment=ft.Alignment.CENTER_LEFT, width=float("inf")),
    ]
    if existing_tags:
        sheet_controls.extend([
            ft.Divider(height=1, color=Colors.BORDER_SUBTLE),
            ft.Container(
                content=ft.Text("RECENT TAGS", font_family=Fonts.SANS_SEMIBOLD, size=10.5, color=Colors.TEXT_MUTED),
                alignment=ft.Alignment.CENTER_LEFT,
            ),
            ft.Container(content=suggestions_wrap, alignment=ft.Alignment.CENTER_LEFT, width=float("inf")),
        ])

    sheet = ft.BottomSheet(
        content=ft.Container(
            content=ft.Column(
                controls=sheet_controls,
                spacing=12,
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.only(left=20, right=20, top=12, bottom=24),
            bgcolor=Colors.SURFACE_CARD,
        ),
        bgcolor=Colors.SURFACE_CARD,
    )
    page.show_dialog(sheet)
