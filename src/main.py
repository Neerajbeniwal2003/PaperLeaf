"""Paperleaf — Offline-first, Warm & Cozy personal diary application."""

from __future__ import annotations

from pathlib import Path

import flet as ft

from database import DatabaseManager, run_migrations
from database.repositories import (
    DraftRepository,
    EntryRepository,
    PromptRepository,
    SettingsRepository,
    TagRepository,
)
from services import BackupService, EntryService, SettingsService
from state.app_state import AppState
from ui.router import AppRouter
from ui.theme import FONT_ASSETS, Colors, build_flet_theme


ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def main(page: ft.Page) -> None:
    page.title = "Paperleaf"
    page.bgcolor = Colors.BG_CANVAS
    page.fonts = FONT_ASSETS

    warm_theme = build_flet_theme()
    page.theme = warm_theme
    page.dark_theme = warm_theme
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.spacing = 0

    # Sensible mobile-first preview size when launched on desktop
    if page.platform in (
        ft.PagePlatform.WINDOWS,
        ft.PagePlatform.MACOS,
        ft.PagePlatform.LINUX,
    ):
        page.window.width = 412
        page.window.height = 860
        page.window.min_width = 360
        page.window.min_height = 640

    # Initialize offline SQLite engine & migrations
    db = DatabaseManager()
    run_migrations(db)

    entry_repo = EntryRepository(db)
    tag_repo = TagRepository(db)
    draft_repo = DraftRepository(db)
    prompt_repo = PromptRepository(db)
    settings_repo = SettingsRepository(db)

    entry_service = EntryService(entry_repo, tag_repo, draft_repo, prompt_repo)
    settings_service = SettingsService(db, settings_repo, entry_repo, tag_repo)
    backup_service = BackupService(db, entry_repo)

    state = AppState(
        entry_service=entry_service,
        settings_service=settings_service,
        backup_service=backup_service,
    )

    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    router = AppRouter(page=page, state=state, file_picker=file_picker)
    router.start()


if __name__ == "__main__":
    ft.run(main, assets_dir=str(ASSETS_DIR))
