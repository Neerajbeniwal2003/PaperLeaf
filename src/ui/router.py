"""
MODULE OVERVIEW:
This file coordinates navigation across Paperleaf's 4 main tabs (Home, History,
Calendar, Settings), the full-focus Editor overlay view, the optional PIN lock screen,
Android Back handling, and automatic draft flushing on app pause/close.

WHAT THIS FILE DOES:
1. Instantiates the 4 tab views plus the PIN lock screen once at startup.
2. Configures the bottom `ft.NavigationBar` and Home's floating `+ Write` button.
3. Manages `page.views` as a simple navigation stack: `/` (tabs) → `/editor` (full screen,
   no bottom nav bar so the Android soft keyboard never overlaps navigation).
4. Checks for a matching uncommitted draft before opening a saved entry directly.
5. Connects Android hardware/gesture Back (`on_view_pop`), lifecycle pause/detach events,
   and window close (`on_close`) so unsaved drafts are flushed safely.

IMPORTANT COMPONENTS:
- AppRouter.start: Shows LockView if PIN is enabled, otherwise opens Home.
- AppRouter.switch_tab / _show_tab: Switches bottom nav tab and refreshes its data from SQLite.
- AppRouter.open_editor / _push_editor / close_editor: Manages the `/editor` view stack.
- AppRouter._handle_view_pop / _handle_lifecycle_change / _handle_app_close: Safety hooks.

CONNECTIONS:
- Depends on: `flet`, `AppState`, `EditorLaunchArgs`, `ui.theme`, all 6 views, `utils`.
- Used by: `src/main.py` and `tests/test_qa_pass01.py`.
"""

from __future__ import annotations

from typing import Optional

import flet as ft

from state.app_state import AppState, EditorLaunchArgs
from ui.theme import Colors, Fonts, Radii, show_toast
from utils.text import count_words, format_word_count
from ui.views.calendar_view import CalendarView
from ui.views.editor_view import EditorView
from ui.views.history_view import HistoryView
from ui.views.home_view import HomeView
from ui.views.lock_view import LockView
from ui.views.settings_view import SettingsView
from utils.dates import today_iso


def is_quick_write_route(route: Optional[str]) -> bool:
    """Return True when a Flet route/URI originates from the Paperleaf Quick Write widget.

    Handles both path-only routes delivered by Flutter (`"/quickwrite"`) and full
    URIs (`"paperleaf://quickwrite/quickwrite"`).
    """
    if not route:
        return False
    cleaned = route.strip().lower().rstrip("/")
    return cleaned == "/quickwrite" or cleaned.startswith("paperleaf://quickwrite")


# FEATURE MODIFICATION GUIDE (Navigation):
# To add a new top-level tab, add a destination to `self._nav_bar.destinations`,
# instantiate the new view in `__init__`, and add a matching `elif index == ...:` in `_show_tab`.
class AppRouter:
    def __init__(self, page: ft.Page, state: AppState, file_picker: ft.FilePicker) -> None:
        self.page = page
        self.state = state
        self._file_picker = file_picker

        # Instantiate persistent top-level screen objects once.
        self._home_view = HomeView(page, state)
        self._history_view = HistoryView(page, state)
        self._calendar_view = CalendarView(page, state)
        self._settings_view = SettingsView(
            page,
            state,
            file_picker,
            on_settings_changed=self._on_settings_changed,
        )
        self._lock_view = LockView(page, state, on_unlocked=self._unlock_and_show_app)
        # Tracks the currently open EditorView (or `None` when viewing a tab).
        self._active_editor: Optional[EditorView] = None
        # Remembers a Quick Write launch that arrived while the app was PIN-locked.
        self._pending_quick_write: bool = False

        # ft.NavigationBar: Persistent Material 3 bottom tab bar shown on the 4 main screens.
        self._nav_bar = ft.NavigationBar(
            selected_index=0,
            bgcolor=Colors.SURFACE_CARD,
            indicator_color=Colors.PRIMARY_SOFT,
            elevation=0,
            border=ft.Border.only(top=ft.BorderSide(1, Colors.BORDER_SUBTLE)),
            on_change=self._on_nav_change,
            destinations=[
                ft.NavigationBarDestination(
                    icon=ft.Icons.HOME_OUTLINED,
                    selected_icon=ft.Icons.HOME_ROUNDED,
                    label="Home",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.AUTO_STORIES_OUTLINED,
                    selected_icon=ft.Icons.AUTO_STORIES_ROUNDED,
                    label="History",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
                    selected_icon=ft.Icons.CALENDAR_MONTH_ROUNDED,
                    label="Calendar",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.SETTINGS_OUTLINED,
                    selected_icon=ft.Icons.SETTINGS_ROUNDED,
                    label="Settings",
                ),
            ],
        )

        # ft.FloatingActionButton: Primary circular/pill "+ Write" button shown only on Home.
        self._fab = ft.FloatingActionButton(
            content="Write",
            icon=ft.Icons.EDIT_OUTLINED,
            bgcolor=Colors.PRIMARY,
            foreground_color=Colors.TEXT_ON_PRIMARY,
            elevation=2,
            on_click=lambda _: self.open_editor(EditorLaunchArgs(initial_date=today_iso())),
        )

        # ft.View: Represents one full screen in Flet's `page.views` navigation stack.
        self._root_view = ft.View(
            route="/",
            bgcolor=Colors.BG_CANVAS,
            padding=0,
            spacing=0,
            navigation_bar=self._nav_bar,
            floating_action_button=self._fab,
            controls=[self._home_view.root],
        )

        # Wire navigation callbacks into `AppState` so views can trigger navigation without circular imports.
        state.open_editor = self.open_editor
        state.switch_tab = self.switch_tab
        state.navigate_back = self.close_editor
        state.refresh_current_view = self.refresh_active_tab
        state.show_lock_screen = self.show_lock

        # Register global page event handlers for Back button, deep links, lifecycle, and close.
        page.on_view_pop = self._handle_view_pop
        page.on_route_change = self._handle_route_change
        page.on_app_lifecycle_state_change = self._handle_lifecycle_change
        page.on_close = self._handle_app_close

    def start(self) -> None:
        """Show the PIN gate if enabled, otherwise open Home (or Quick Write if deep-linked)."""
        initial_quick_write = is_quick_write_route(getattr(self.page, "route", None))
        if self.state.settings.pin_enabled and not self.state.unlocked:
            self._pending_quick_write = initial_quick_write
            self.show_lock()
        elif initial_quick_write:
            # Show Home underneath so pressing Back returns calmly to Home.
            self._show_tab(0)
            self._launch_quick_write_editor()
        else:
            self._show_tab(0)

    def show_lock(self) -> None:
        """Replace the view stack with the offline PIN lock screen."""
        self.state.unlocked = False
        self._active_editor = None
        self._lock_view.reset()
        self.page.views.clear()
        self.page.views.append(
            ft.View(
                route="/lock",
                bgcolor=Colors.BG_CANVAS,
                padding=0,
                spacing=0,
                controls=[self._lock_view.root],
            )
        )
        self.page.update()

    def _unlock_and_show_app(self) -> None:
        """Return to the active tab — or straight into Quick Write if launched from the widget."""
        if self._pending_quick_write:
            self._pending_quick_write = False
            self._show_tab(0)
            self._launch_quick_write_editor()
        else:
            self._show_tab(self.state.active_tab)

    def _handle_route_change(self, e) -> None:
        """Handle Android deep-link launches while Paperleaf is already running."""
        route = getattr(e, "route", None) or getattr(self.page, "route", None)
        if not is_quick_write_route(route):
            return
        if self.state.settings.pin_enabled and not self.state.unlocked:
            self._pending_quick_write = True
            return
        self._launch_quick_write_editor()

    def _launch_quick_write_editor(self) -> None:
        """Open a fresh blank entry for today without touching existing entries or drafts."""
        # If the user is already writing unsaved words, preserve them instead of replacing.
        if self._active_editor is not None:
            if self._active_editor._dirty:
                show_toast(self.page, "Finish or save your current entry first")
                return
            # Close a clean/read-only editor before opening a fresh blank page.
            if len(self.page.views) > 1:
                self.page.views.pop()
            self._active_editor = None
        # Ensure base tab exists underneath so Back returns to the app cleanly.
        if not self.page.views:
            self._show_tab(0)
        self._push_editor(EditorLaunchArgs(initial_date=today_iso()))

    def switch_tab(self, index: int) -> None:
        """Programmatically select a bottom navigation tab."""
        self._nav_bar.selected_index = index
        self._show_tab(index)

    def _on_nav_change(self, e: ft.Event[ft.NavigationBar]) -> None:
        """Triggered whenever the user taps a destination in the bottom NavigationBar."""
        self._show_tab(e.control.selected_index or 0)

    def _show_tab(self, index: int) -> None:
        """Refresh the target tab from SQLite and display it inside `_root_view`."""
        self.state.active_tab = index
        self._nav_bar.selected_index = index

        if index == 0:
            self._home_view.refresh()
            content = self._home_view.root
            self._fab.visible = True
        elif index == 1:
            self._history_view.refresh()
            content = self._history_view.root
            self._fab.visible = False
        elif index == 2:
            self._calendar_view.refresh()
            content = self._calendar_view.root
            self._fab.visible = False
        else:
            self._settings_view.refresh()
            content = self._settings_view.root
            self._fab.visible = False

        # Swap `_root_view.controls` to the active tab and re-render the page.
        self._root_view.controls = [content]
        self.page.views.clear()
        self.page.views.append(self._root_view)
        self.page.update()

    def refresh_active_tab(self) -> None:
        """Reload the currently visible tab (called after saving/deleting an entry)."""
        self._show_tab(self.state.active_tab)

    def _on_settings_changed(self) -> None:
        """Propagate Settings changes (name, week start, default sort) to other views."""
        self._history_view.sync_default_sort()
        self._home_view.refresh()
        self._calendar_view.refresh()

    def open_editor(self, args: EditorLaunchArgs) -> None:
        """Open the editor, first asking if an unsaved draft already exists for that same entry."""
        if args.entry_id is not None and not args.resume_draft:
            draft = self.state.entry_service.get_active_draft()
            if draft is not None and draft.entry_id == args.entry_id:
                saved = self.state.entry_service.get_entry(args.entry_id)
                draft_wc = format_word_count(count_words(draft.content))
                saved_wc = format_word_count(saved.word_count) if saved else "0 words"
                self._prompt_resume_matching_draft(args, draft_wc, saved_wc)
                return
        self._push_editor(args)

    def _prompt_resume_matching_draft(
        self,
        args: EditorLaunchArgs,
        draft_wc: str,
        saved_wc: str,
    ) -> None:
        """Prevent confusion when opening a saved entry that also has unsaved edits."""
        def open_saved(_=None):
            self.page.pop_dialog()
            self._push_editor(args)

        def resume(_=None):
            self.page.pop_dialog()
            self._push_editor(EditorLaunchArgs(resume_draft=True))

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Unsaved draft found", font_family=Fonts.SERIF_MEDIUM, size=19, color=Colors.TEXT_PRIMARY),
            content=ft.Text(
                f"This entry has unsaved edits ({draft_wc}). The saved version has {saved_wc}.",
                font_family=Fonts.SANS_REGULAR,
                size=14,
                color=Colors.TEXT_SECONDARY,
            ),
            actions=[
                ft.TextButton(
                    content=ft.Text("Open saved", color=Colors.TEXT_SECONDARY, font_family=Fonts.SANS_MEDIUM),
                    on_click=open_saved,
                ),
                ft.FilledButton(
                    content=ft.Text("Resume draft", color=Colors.TEXT_ON_PRIMARY, font_family=Fonts.SANS_SEMIBOLD),
                    bgcolor=Colors.PRIMARY,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=Radii.BUTTON), elevation=0),
                    on_click=resume,
                ),
            ],
            bgcolor=Colors.SURFACE_CARD,
            shape=ft.RoundedRectangleBorder(radius=Radii.CARD),
        )
        self.page.show_dialog(dialog)

    def _push_editor(self, args: EditorLaunchArgs) -> None:
        """Push a fresh full-screen `/editor` view with NO bottom navigation bar."""
        editor = EditorView(
            page=self.page,
            state=self.state,
            file_picker=self._file_picker,
            launch_args=args,
        )
        self._active_editor = editor
        editor_view = ft.View(
            route="/editor",
            bgcolor=Colors.SURFACE_CARD,
            padding=0,
            spacing=0,
            controls=[editor.root],
        )
        self.page.views.append(editor_view)
        self.page.update()

    def close_editor(self) -> None:
        """Pop `/editor` off `page.views` and refresh the underlying origin tab."""
        self._active_editor = None
        if len(self.page.views) > 1:
            self.page.views.pop()
        self.refresh_active_tab()

    def _handle_view_pop(self, _e) -> None:
        """Intercepts Android hardware/gesture Back so unsaved writing is handled safely."""
        if self._active_editor is not None:
            self._active_editor.handle_back()
        elif len(self.page.views) > 1:
            self.page.views.pop()
            self.refresh_active_tab()

    def _handle_lifecycle_change(self, e: ft.AppLifecycleStateChangeEvent) -> None:
        """Flush any pending editor draft immediately when Android pauses/hides the app."""
        if self._active_editor is not None and e.state in (
            ft.AppLifecycleState.INACTIVE,
            ft.AppLifecycleState.PAUSE,
            ft.AppLifecycleState.HIDE,
            ft.AppLifecycleState.DETACH,
        ):
            self._active_editor.flush_draft()

    def _handle_app_close(self, _e=None) -> None:
        """Flush any pending editor draft if the desktop window is closed abruptly."""
        if self._active_editor is not None:
            self._active_editor.flush_draft()
