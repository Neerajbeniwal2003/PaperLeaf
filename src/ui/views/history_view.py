"""Screen 3: Diary History — Chronological list, offline search, and filters."""

from __future__ import annotations

import asyncio
from typing import Optional

import flet as ft

from models import Entry, EntryFilter
from models.mood import MOODS
from state.app_state import AppState, EditorLaunchArgs
from ui.components.buttons import secondary_button
from ui.components.cards import entry_card
from ui.components.chips import filter_chip
from ui.components.empty_state import empty_state
from ui.theme import Colors, Fonts, Radii, Spacing
from utils.dates import format_month_header, today_iso


PAGE_SIZE = 25


class HistoryView:
    def __init__(self, page: ft.Page, state: AppState) -> None:
        self.page = page
        self.state = state

        self._search_query: str = ""
        self._mood_filter: Optional[str] = None
        self._favorite_only: bool = False
        self._tag_filter: Optional[str] = None
        self._tag_filter_display: Optional[str] = None
        self._sort_order: str = state.settings.default_sort
        self._loaded_entries: list[Entry] = []
        self._total_count: int = 0
        self._search_task: Optional[asyncio.Task] = None

        self._clear_search_btn = ft.IconButton(
            icon=ft.Icons.CLOSE_ROUNDED,
            icon_size=18,
            icon_color=Colors.TEXT_MUTED,
            visible=False,
            on_click=self._clear_search,
        )
        self._search_field = ft.TextField(
            hint_text="Search thoughts, titles, tags…",
            hint_style=ft.TextStyle(
                font_family=Fonts.SANS_REGULAR,
                size=14,
                color=Colors.TEXT_MUTED,
            ),
            text_style=ft.TextStyle(
                font_family=Fonts.SANS_REGULAR,
                size=14.5,
                color=Colors.TEXT_PRIMARY,
            ),
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            suffix=self._clear_search_btn,
            filled=True,
            bgcolor=Colors.SURFACE_CARD,
            border_color=Colors.BORDER,
            focused_border_color=Colors.PRIMARY,
            border_radius=Radii.PILL,
            content_padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            on_change=self._on_search_change,
        )

        self._sort_btn = ft.IconButton(
            icon=ft.Icons.SWAP_VERT_ROUNDED,
            icon_color=Colors.PRIMARY,
            tooltip="Toggle sort order",
            on_click=self._toggle_sort,
        )
        self._sort_label = ft.Text(
            self._sort_text(),
            font_family=Fonts.SANS_MEDIUM,
            size=12,
            color=Colors.TEXT_MUTED,
        )
        self._chips_row = ft.Row(
            spacing=8,
            scroll=ft.ScrollMode.HIDDEN,
        )
        self._list_view = ft.ListView(
            expand=True,
            spacing=Spacing.MD,
            padding=ft.Padding.only(
                left=Spacing.SCREEN_X,
                right=Spacing.SCREEN_X,
                top=4,
                bottom=28,
            ),
        )

        header = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text(
                                "Journal History",
                                font_family=Fonts.SERIF_SEMIBOLD,
                                size=24,
                                color=Colors.TEXT_PRIMARY,
                                expand=True,
                            ),
                            self._sort_label,
                            self._sort_btn,
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self._search_field,
                    self._chips_row,
                ],
                spacing=12,
            ),
            padding=ft.Padding.only(
                left=Spacing.SCREEN_X,
                right=Spacing.SCREEN_X,
                top=Spacing.LG,
                bottom=10,
            ),
        )

        self.root = ft.SafeArea(
            expand=True,
            content=ft.Column(
                controls=[header, self._list_view],
                spacing=0,
                expand=True,
            ),
        )

    def _sort_text(self) -> str:
        return "Oldest" if self._sort_order == "oldest" else "Newest"

    def sync_default_sort(self) -> None:
        self._sort_order = self.state.settings.default_sort
        self._sort_label.value = self._sort_text()

    def refresh(self, reset_pagination: bool = True) -> None:
        svc = self.state.entry_service
        self._sort_label.value = self._sort_text()
        self._build_chips()

        limit = PAGE_SIZE if reset_pagination else max(PAGE_SIZE, len(self._loaded_entries))
        entry_filter = self._make_filter(limit=limit, offset=0)
        self._total_count = svc.count_filtered(entry_filter)
        self._loaded_entries = svc.list_filtered(entry_filter)
        self._render_entries(entry_filter.is_active)

    def _load_more(self, _=None) -> None:
        entry_filter = self._make_filter(limit=PAGE_SIZE, offset=len(self._loaded_entries))
        more = self.state.entry_service.list_filtered(entry_filter)
        self._loaded_entries.extend(more)
        self._render_entries(entry_filter.is_active)
        self.page.update()

    def _make_filter(self, limit: int, offset: int) -> EntryFilter:
        return EntryFilter(
            search_query=self._search_query,
            mood=self._mood_filter,
            favorite_only=self._favorite_only,
            tag_name=self._tag_filter,
            sort_order=self._sort_order,
            limit=limit,
            offset=offset,
        )

    def _build_chips(self) -> None:
        chips: list[ft.Control] = []
        any_filter = bool(self._mood_filter or self._favorite_only or self._tag_filter)

        chips.append(
            filter_chip(
                "All",
                selected=not any_filter,
                on_click=lambda _: self._reset_facet_filters(),
            )
        )
        chips.append(
            filter_chip(
                "Favorites",
                selected=self._favorite_only,
                icon=ft.Icons.STAR_ROUNDED,
                on_click=lambda _: self._toggle_favorite_filter(),
            )
        )

        # Tags dropdown chip
        tag_label = f"#{self._tag_filter_display or self._tag_filter}" if self._tag_filter else "Tags"
        chips.append(
            filter_chip(
                tag_label,
                selected=bool(self._tag_filter),
                icon=ft.Icons.TAG_ROUNDED,
                on_click=self._open_tag_filter_sheet,
            )
        )

        for m in MOODS:
            chips.append(
                filter_chip(
                    m.label,
                    selected=self._mood_filter == m.key,
                    dot_color=None if self._mood_filter == m.key else m.color,
                    on_click=lambda _, key=m.key: self._toggle_mood_filter(key),
                )
            )

        self._chips_row.controls = chips

    def _render_entries(self, filter_active: bool) -> None:
        if not self._loaded_entries:
            if filter_active:
                self._list_view.controls = [
                    empty_state(
                        icon=ft.Icons.SEARCH_OFF_ROUNDED,
                        title="No matching pages",
                        subtitle="Try a different keyword or clear your active filters.",
                        cta_label="Clear filters",
                        on_cta=self._clear_all_filters,
                        cta_secondary=True,
                    )
                ]
            else:
                self._list_view.controls = [
                    empty_state(
                        icon=ft.Icons.AUTO_STORIES_OUTLINED,
                        title="Your story starts here",
                        subtitle="Whenever you are ready, write your first entry and it will appear in your timeline.",
                        cta_label="Write first entry",
                        on_cta=lambda _: self.state.open_editor(
                            EditorLaunchArgs(initial_date=today_iso())
                        ),
                    )
                ]
            return

        controls: list[ft.Control] = []
        last_month = ""
        for entry in self._loaded_entries:
            month_header = format_month_header(entry.entry_date)
            if month_header != last_month:
                last_month = month_header
                controls.append(
                    ft.Container(
                        content=ft.Text(
                            month_header,
                            font_family=Fonts.SANS_SEMIBOLD,
                            size=11,
                            color=Colors.TEXT_MUTED,
                        ),
                        padding=ft.Padding.only(top=8 if controls else 2, bottom=2, left=2),
                    )
                )
            controls.append(entry_card(entry, on_tap=self._open_entry))

        if len(self._loaded_entries) < self._total_count:
            remaining = self._total_count - len(self._loaded_entries)
            controls.append(
                ft.Container(
                    content=secondary_button(
                        f"Load more ({remaining} left)",
                        on_click=self._load_more,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.symmetric(vertical=10),
                )
            )

        self._list_view.controls = controls

    def _on_search_change(self, e: ft.Event[ft.TextField]) -> None:
        self._search_query = e.control.value or ""
        self._clear_search_btn.visible = bool(self._search_query)
        if self._search_task and not self._search_task.done():
            self._search_task.cancel()
        self._search_task = self.page.run_task(self._debounced_search)

    async def _debounced_search(self) -> None:
        try:
            await asyncio.sleep(0.22)
            self.refresh(reset_pagination=True)
            self.page.update()
        except asyncio.CancelledError:
            pass

    def _clear_search(self, _=None) -> None:
        self._search_query = ""
        self._search_field.value = ""
        self._clear_search_btn.visible = False
        self.refresh(reset_pagination=True)
        self.page.update()

    def _toggle_sort(self, _=None) -> None:
        self._sort_order = "oldest" if self._sort_order == "newest" else "newest"
        self.refresh(reset_pagination=True)
        self.page.update()

    def _toggle_favorite_filter(self) -> None:
        self._favorite_only = not self._favorite_only
        self.refresh(reset_pagination=True)
        self.page.update()

    def _toggle_mood_filter(self, key: str) -> None:
        self._mood_filter = None if self._mood_filter == key else key
        self.refresh(reset_pagination=True)
        self.page.update()

    def _reset_facet_filters(self) -> None:
        self._mood_filter = None
        self._favorite_only = False
        self._tag_filter = None
        self._tag_filter_display = None
        self.refresh(reset_pagination=True)
        self.page.update()

    def _clear_all_filters(self, _=None) -> None:
        self._search_query = ""
        self._search_field.value = ""
        self._clear_search_btn.visible = False
        self._reset_facet_filters()

    def _open_tag_filter_sheet(self, _=None) -> None:
        tags = self.state.entry_service.list_tags()

        def pick_tag(tag_name: Optional[str], display_name: Optional[str] = None):
            self.page.pop_dialog()
            self._tag_filter = tag_name
            self._tag_filter_display = display_name
            self.refresh(reset_pagination=True)
            self.page.update()

        items: list[ft.Control] = []
        if not tags:
            items.append(
                ft.Container(
                    content=ft.Text(
                        "No tags created yet. Add tags inside any diary entry.",
                        font_family=Fonts.SANS_REGULAR,
                        size=14,
                        color=Colors.TEXT_SECONDARY,
                    ),
                    padding=ft.Padding.symmetric(vertical=8),
                )
            )
        else:
            for t in tags:
                selected = self._tag_filter == t.name
                items.append(
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Text(
                                    f"#{t.display_name}",
                                    font_family=Fonts.SANS_SEMIBOLD if selected else Fonts.SANS_MEDIUM,
                                    size=14,
                                    color=Colors.PRIMARY if selected else Colors.TEXT_PRIMARY,
                                    expand=True,
                                ),
                                ft.Text(
                                    f"{t.entry_count}",
                                    font_family=Fonts.SANS_REGULAR,
                                    size=12.5,
                                    color=Colors.TEXT_MUTED,
                                ),
                            ]
                        ),
                        bgcolor=Colors.PRIMARY_SOFT if selected else Colors.SURFACE_INPUT,
                        border_radius=Radii.BUTTON,
                        padding=ft.Padding.symmetric(horizontal=14, vertical=11),
                        ink=True,
                        on_click=lambda _, name=t.name, disp=t.display_name, is_sel=selected: pick_tag(
                            None if is_sel else name,
                            None if is_sel else disp,
                        ),
                    )
                )

        sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Container(width=40, height=4, border_radius=4, bgcolor=Colors.BORDER),
                        ft.Row(
                            controls=[
                                ft.Text(
                                    "Filter by tag",
                                    font_family=Fonts.SERIF_MEDIUM,
                                    size=19,
                                    color=Colors.TEXT_PRIMARY,
                                ),
                                ft.TextButton(
                                    content=ft.Text("Clear", color=Colors.TEXT_MUTED),
                                    visible=bool(self._tag_filter),
                                    on_click=lambda _: pick_tag(None),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Column(controls=items, spacing=8, tight=True),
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
        self.page.show_dialog(sheet)

    def _open_entry(self, entry: Entry) -> None:
        self.state.open_editor(
            EditorLaunchArgs(entry_id=entry.id, start_in_read_mode=True)
        )
