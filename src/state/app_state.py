"""Lightweight state coordinator connecting services and UI views."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from models import AppSettings
from services import BackupService, EntryService, SettingsService


@dataclass
class EditorLaunchArgs:
    """Parameters used when opening the distraction-free editor."""
    entry_id: Optional[int] = None
    initial_date: Optional[str] = None
    prompt_id: Optional[int] = None
    resume_draft: bool = False
    start_in_read_mode: bool = False


class AppState:
    """Shared app container passed to views (no global singletons needed)."""

    def __init__(
        self,
        entry_service: EntryService,
        settings_service: SettingsService,
        backup_service: BackupService,
    ) -> None:
        self.entry_service = entry_service
        self.settings_service = settings_service
        self.backup_service = backup_service
        self.settings: AppSettings = settings_service.load()
        self.unlocked: bool = not self.settings.pin_enabled
        self.active_tab: int = 0

        # Navigation callbacks wired by Router
        self.open_editor: Callable[[EditorLaunchArgs], None] = lambda _: None
        self.switch_tab: Callable[[int], None] = lambda _: None
        self.navigate_back: Callable[[], None] = lambda: None
        self.refresh_current_view: Callable[[], None] = lambda: None
        self.show_lock_screen: Callable[[], None] = lambda: None

    def reload_settings(self) -> AppSettings:
        self.settings = self.settings_service.load()
        return self.settings

    def body_font_size(self, base: float = 16.0) -> float:
        return round(base * self.settings.font_scale_factor, 1)
