"""
MODULE OVERVIEW:
This file defines the 7 mood presets available in Paperleaf along with their
human-readable labels and Warm & Cozy colors.

WHAT THIS FILE DOES:
1. Declares `MoodOption` to store each mood's database key, UI label, dot color, and soft pill tint.
2. Provides `MOODS` (ordered tuple for pickers and filter chips).
3. Builds fast lookup structures (`MOOD_BY_KEY` and `VALID_MOOD_KEYS`) for validation and rendering.
4. Provides `get_mood()` to safely resolve a nullable/unknown key.

IMPORTANT COMPONENTS:
- MoodOption: Immutable mood definition.
- MOODS: The 7 official moods (must stay in sync with the SQL CHECK constraint in `migrations.py`).
- VALID_MOOD_KEYS: Frozen set used by services to reject unknown mood values.
- get_mood: Safe dictionary lookup returning `MoodOption` or `None`.

CONNECTIONS:
- Depends on: Python standard library (`dataclasses`, `typing`).
- Used by: `EntryService`, `BackupService`, `chips.py`, `dialogs.py`,
  `EditorView`, `HistoryView`, and `CalendarView`.
"""

from dataclasses import dataclass
from typing import Optional


# `frozen=True` ensures mood presets cannot be accidentally changed at runtime.
@dataclass(frozen=True)
class MoodOption:
    # Value saved in SQLite `entries.mood` (e.g. "peaceful").
    key: str
    # Friendly label shown in the UI (e.g. "Calm").
    label: str
    # Dot/border accent hex color matching the paper-ink palette.
    color: str
    # Gentle pastel background tint used on mood pills and active rows.
    soft_bg: str


# Tuple preserves display order and cannot be modified by mistake.
# SAFE MODIFICATION GUIDE: If you add/rename a mood key here, also update the
# CHECK constraint inside `src/database/migrations.py` via a new migration.
MOODS: tuple[MoodOption, ...] = (
    MoodOption("peaceful", "Calm", "#6F8E81", "#E6EFEA"),
    MoodOption("happy", "Happy", "#C48F4B", "#F7ECE0"),
    MoodOption("grateful", "Grateful", "#B87965", "#F5E8E3"),
    MoodOption("reflective", "Thoughtful", "#787A94", "#EAEBF1"),
    MoodOption("inspired", "Inspired", "#B88B3F", "#F6EFE0"),
    MoodOption("tired", "Tired", "#8A7E73", "#ECE8E4"),
    MoodOption("anxious", "Heavy", "#A86457", "#F3E6E3"),
)

# Dictionary comprehension maps each mood's string key directly to its `MoodOption`
# so lookups like `MOOD_BY_KEY.get("happy")` run in constant O(1) time.
MOOD_BY_KEY: dict[str, MoodOption] = {m.key: m for m in MOODS}

# Immutable set of allowed keys for quick validation checks (`mood in VALID_MOOD_KEYS`).
VALID_MOOD_KEYS: frozenset[str] = frozenset(MOOD_BY_KEY.keys())


def get_mood(key: Optional[str]) -> Optional[MoodOption]:
    """Return the MoodOption for a key, or None if unset/unknown."""
    # Return early when no mood is set (`None` or empty string).
    if not key:
        return None
    # `.get()` returns `None` instead of raising KeyError if the key is unrecognized.
    return MOOD_BY_KEY.get(key)
