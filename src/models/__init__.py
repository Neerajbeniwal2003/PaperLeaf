"""
MODULE OVERVIEW:
This file is the package entry point for Paperleaf's data models.

WHAT THIS FILE DOES:
1. Imports the main dataclass models and mood helpers from sibling files inside `src/models/`.
2. Re-exports them from `models` so other files can write short imports like
   `from models import Entry, Tag, AppSettings`.
3. Keeps all domain data structures free of Flet UI imports and SQL queries.

IMPORTANT COMPONENTS:
- __all__: Lists the public names exported when someone imports from `models`.

CONNECTIONS:
- Depends on: `entry.py`, `mood.py`, `prompt.py`, `settings.py`, and `tag.py`.
- Used by: Repositories, services, state (`AppState`), UI views/components, and tests.
"""

# Import entry-related data containers from `src/models/entry.py`.
# The leading dot (`.entry`) means "from the same folder as this file" (a relative import).
from .entry import CalendarDaySummary, Draft, Entry, EntryFilter, MonthStats

# Import mood preset definitions and the safe lookup helper from `src/models/mood.py`.
from .mood import MOOD_BY_KEY, MOODS, MoodOption, get_mood

# Import the immutable writing-prompt data container from `src/models/prompt.py`.
from .prompt import WritingPrompt

# Import user preference and database storage summary containers from `src/models/settings.py`.
from .settings import AppSettings, StorageStats

# Import the tag data container from `src/models/tag.py`.
from .tag import Tag

# `__all__` explicitly declares the public API of the `models` package.
# It helps readers and linters see everything intentionally exported from this folder.
__all__ = [
    "AppSettings",
    "CalendarDaySummary",
    "Draft",
    "Entry",
    "EntryFilter",
    "MOODS",
    "MOOD_BY_KEY",
    "MoodOption",
    "MonthStats",
    "StorageStats",
    "Tag",
    "WritingPrompt",
    "get_mood",
]
