"""
MODULE OVERVIEW:
This file re-exports Paperleaf's business-logic service classes.

WHAT THIS FILE DOES:
1. Centralizes imports for `EntryService`, `SettingsService`, `BackupService`,
   `BackupImportPreview`, and `LockService`.
2. Keeps business rules cleanly separated from Flet UI imports and raw SQL.

IMPORTANT COMPONENTS:
- EntryService: Validates and orchestrates entries, drafts, tags, prompts, and stats.
- SettingsService: Loads/validates typed user preferences and DB storage metrics.
- BackupService / BackupImportPreview: Handles JSON, SQLite snapshot, and Markdown backups.
- LockService: Hashes and verifies optional offline 4–6 digit passcodes.

CONNECTIONS:
- Depends on: All sibling service files inside `src/services/`.
- Used by: `src/main.py`, `AppState`, `SettingsView`, `LockView`, and tests.
"""

from .backup_service import BackupImportPreview, BackupService
from .entry_service import EntryService
from .lock_service import LockService
from .settings_service import SettingsService

__all__ = [
    "BackupImportPreview",
    "BackupService",
    "EntryService",
    "LockService",
    "SettingsService",
]
