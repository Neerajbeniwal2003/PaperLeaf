"""
MODULE OVERVIEW:
This file is the application entry point where Paperleaf starts up, configures Flet,
connects the SQLite database to repositories and services, and launches the router.

WHAT THIS FILE DOES:
1. Sets the path to bundled fonts and icon assets (`src/assets/`).
2. Configures the `ft.Page` title, cream canvas background, custom fonts, and theme.
3. Applies a mobile-sized window preview (`412×860`) when running on desktop OSes.
4. Opens SQLite via `DatabaseManager`, runs pending schema migrations, and wires the
   layered architecture: Database → Repositories → Services → AppState → AppRouter.
5. Registers `ft.FilePicker` in `page.services` for Android SAF export/import dialogs.

IMPORTANT COMPONENTS:
- ASSETS_DIR: Resolves `src/assets/` reliably on both desktop and packaged Android builds.
- main(page): Flet startup function invoked by `ft.run()`.

CONNECTIONS:
- Depends on: `flet`, `database`, `database.repositories`, `services`, `state.app_state`,
  `ui.router`, and `ui.theme`.
- Used by: Launched directly via `python src/main.py` or packaged by `flet build apk`.
"""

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


# Resolve `src/assets/` relative to this file so fonts work identically on desktop and Android.
# IMPORTANT: `flet build apk` with `path = "src"` bundles `src/assets/`, NOT root `assets/`.
ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def main(page: ft.Page) -> None:
    """Bootstrap Paperleaf when Flet creates the root `ft.Page`."""
    # ft.Page: The top-level canvas representing the entire app window (desktop) or screen (Android).
    page.title = "Paperleaf"
    page.bgcolor = Colors.BG_CANVAS
    # Register all 7 static `.ttf` font weights from `src/assets/fonts/`.
    page.fonts = FONT_ASSETS

    # Apply the Warm Cream Material 3 theme to both `theme` and `dark_theme`
    # so system dark mode never unexpectedly overrides our custom font family.
    warm_theme = build_flet_theme()
    page.theme = warm_theme
    page.dark_theme = warm_theme
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.spacing = 0

    # When previewing on Windows/macOS/Linux, size the window like a typical Android phone.
    if page.platform in (
        ft.PagePlatform.WINDOWS,
        ft.PagePlatform.MACOS,
        ft.PagePlatform.LINUX,
    ):
        page.window.width = 412
        page.window.height = 860
        page.window.min_width = 360
        page.window.min_height = 640

    # 1) Database layer: open SQLite in `FLET_APP_STORAGE_DATA` (Android) or `.data/` (desktop).
    db = DatabaseManager()
    # Create tables and seed the 30 offline writing prompts on first run.
    run_migrations(db)

    # 2) Repository layer: objects responsible strictly for SQL queries.
    entry_repo = EntryRepository(db)
    tag_repo = TagRepository(db)
    draft_repo = DraftRepository(db)
    prompt_repo = PromptRepository(db)
    settings_repo = SettingsRepository(db)

    # 3) Service layer: objects responsible for business logic, validation, and backups.
    entry_service = EntryService(entry_repo, tag_repo, draft_repo, prompt_repo)
    settings_service = SettingsService(db, settings_repo, entry_repo, tag_repo)
    backup_service = BackupService(db, entry_repo)

    # 4) State layer: lightweight shared container passed into every screen view.
    state = AppState(
        entry_service=entry_service,
        settings_service=settings_service,
        backup_service=backup_service,
    )

    # ft.FilePicker: Flet 1.x service wrapping native file save/open dialogs (SAF on Android).
    # Services must be appended to `page.services` before calling `save_file()` / `pick_files()`.
    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    # 5) UI Router: builds all screens, wires navigation & lifecycle hooks, and shows Home (or Lock).
    router = AppRouter(page=page, state=state, file_picker=file_picker)
    router.start()


# Run `main` via Flet 1.x's `ft.run()` only when executed as the primary entrypoint.
if __name__ == "__main__":
    ft.run(main, assets_dir=str(ASSETS_DIR))
