"""
MODULE OVERVIEW:
This file re-exports all repository classes responsible for speaking SQL to SQLite.

WHAT THIS FILE DOES:
1. Centralizes repository imports so `main.py` and services can write
   `from database.repositories import EntryRepository, TagRepository, ...`.

IMPORTANT COMPONENTS:
- DraftRepository: Reads/writes/clears the uncommitted writing draft.
- EntryRepository: Handles all diary entry CRUD, search, filtering, stats, and calendar SQL.
- PromptRepository: Fetches curated offline writing prompts.
- SettingsRepository: Stores key-value user preferences and PIN hash/salt.
- TagRepository: Reads tags and counts how many entries use each tag.

CONNECTIONS:
- Depends on: All 5 sibling repository files in `src/database/repositories/`.
- Used by: `src/main.py`, `src/services/`, and unit tests.
"""

from .draft_repo import DraftRepository
from .entry_repo import EntryRepository
from .prompt_repo import PromptRepository
from .settings_repo import SettingsRepository
from .tag_repo import TagRepository

__all__ = [
    "DraftRepository",
    "EntryRepository",
    "PromptRepository",
    "SettingsRepository",
    "TagRepository",
]
