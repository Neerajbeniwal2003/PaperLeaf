"""
MODULE OVERVIEW:
This file defines the `Tag` domain model used to categorize diary entries and display
tag usage counts in History and Editor sheets.

WHAT THIS FILE DOES:
1. Declares `Tag` with normalized lowercase key (`name`), user-facing casing (`display_name`),
   creation timestamp, and optional entry count.

IMPORTANT COMPONENTS:
- Tag: Dataclass matching rows returned by `TagRepository.list_all_with_counts()`.

CONNECTIONS:
- Depends on: Python standard library (`dataclasses`, `typing`).
- Used by: `TagRepository`, `EntryService`, `dialogs.py` (`show_tag_picker_sheet`),
  `EditorView`, and `HistoryView`.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Tag:
    # Database primary key from the `tags` table.
    id: Optional[int]
    # Lowercase normalized key used for uniqueness checks ("rain" prevents duplicate "#Rain").
    name: str
    # Original user-friendly label displayed in the UI (e.g. "Rain").
    display_name: str
    # UTC ISO-8601 timestamp recorded when the tag was first created.
    created_at: str = ""
    # Number of diary entries currently linked to this tag (computed via SQL COUNT).
    entry_count: int = 0
