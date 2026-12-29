"""
MODULE OVERVIEW:
This file defines Paperleaf's lightweight state container (`AppState`) and the
launch arguments (`EditorLaunchArgs`) used whenever the Editor screen opens.

WHAT THIS FILE DOES:
1. Holds references to all three services so every screen can access them without global variables.
2. Caches the currently loaded `AppSettings`, PIN unlock flag, and active bottom tab index.
3. Exposes navigation callback slots (`open_editor`, `switch_tab`, `navigate_back`, etc.)
   that `AppRouter` fills in so views never need to import the router directly.
4. Provides `body_font_size()` to apply the user's text-scale preference consistently.

IMPORTANT COMPONENTS:
- EditorLaunchArgs: Dataclass describing how to open the Editor (new entry, existing entry,
  from prompt, or resuming a draft).
- AppState: Shared runtime coordinator passed into every view constructor.

CONNECTIONS:
- Depends on: `models.AppSettings`, `services` (`BackupService`, `EntryService`, `SettingsService`).
- Used by: `src/main.py`, `AppRouter`, and all 6 UI views.
"""

from __future__ import annotations

from dataclasses import dataclass
# `Callable[[ArgTypes], ReturnType]` is a type hint for a function stored in a variable.
from typing import Callable, Optional

from models import AppSettings
from services import BackupService, EntryService, SettingsService


@dataclass
class EditorLaunchArgs:
    """Parameters used when opening the distraction-free editor."""
    # Existing entry primary key (`None` when starting a brand-new page).
    entry_id: Optional[int] = None
    # Pre-selected calendar date (e.g. when tapping "+" on a specific day in Calendar).
    initial_date: Optional[str] = None
    # Pre-linked daily prompt ID (when tapping "Write about this" on Home).
    prompt_id: Optional[int] = None
    # When True, load the uncommitted draft from `active_draft`.
    resume_draft: bool = False
    # When True, open existing saved entries in calm Reading View instead of Edit Mode.
    start_in_read_mode: bool = False


class AppState:
    """Shared app container passed to views (no global singletons needed)."""

    def __init__(
        self,
        entry_service: EntryService,
        settings_service: SettingsService,
        backup_service: BackupService,
    ) -> None:
        # Store service references so views call business logic cleanly through `self.state`.
        self.entry_service = entry_service
        self.settings_service = settings_service
        self.backup_service = backup_service
        # Load preferences from SQLite once at startup.
        self.settings: AppSettings = settings_service.load()
        # Start unlocked unless the user has enabled the offline PIN lock.
        self.unlocked: bool = not self.settings.pin_enabled
        # Remember which bottom navigation tab is active (0=Home, 1=History, 2=Calendar, 3=Settings).
        self.active_tab: int = 0

        # Navigation callbacks wired by `AppRouter.__init__()`.
        # Defaulting to harmless no-op lambdas prevents crashes during isolated unit tests.
        self.open_editor: Callable[[EditorLaunchArgs], None] = lambda _: None
        self.switch_tab: Callable[[int], None] = lambda _: None
        self.navigate_back: Callable[[], None] = lambda: None
        self.refresh_current_view: Callable[[], None] = lambda: None
        self.show_lock_screen: Callable[[], None] = lambda: None

    def reload_settings(self) -> AppSettings:
        """Re-read preferences from SQLite after a change in Settings."""
        self.settings = self.settings_service.load()
        return self.settings

    def body_font_size(self, base: float = 16.0) -> float:
        """Scale a base font size by the user's Compact / Normal / Large preference."""
        return round(base * self.settings.font_scale_factor, 1)
