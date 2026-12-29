"""
MODULE OVERVIEW:
This file defines the core Python data structures (dataclasses) used to represent
diary entries, unsaved drafts, history search filters, monthly statistics, and
calendar day summaries.

WHAT THIS FILE DOES:
1. Defines `Entry` to represent a saved diary page passed between SQLite, services, and UI.
2. Defines `Draft` to represent an unsaved writing session stored in `active_draft`.
3. Defines `EntryFilter` to bundle search text, filters, sorting, and pagination options.
4. Defines `MonthStats` and `CalendarDaySummary` for lightweight Home and Calendar summaries.

IMPORTANT COMPONENTS:
- Entry: Complete saved diary record with computed `display_title`.
- Draft: Unsaved draft record with `has_content` helper property.
- EntryFilter: Search/filter/sort/pagination bundle with `is_active` property.
- MonthStats: Read-only monthly totals (entry count, word count, unique days).
- CalendarDaySummary: Read-only entry count and primary mood for one calendar date.

CONNECTIONS:
- Depends on: Python standard library (`dataclasses`, `typing`).
- Used by: `EntryRepository`, `DraftRepository`, `EntryService`, `BackupService`,
  `EntryCard`, `HomeView`, `EditorView`, `HistoryView`, `CalendarView`, and tests.
"""

# `dataclass` is a decorator that automatically generates `__init__`, `__repr__`,
# and equality comparison methods for classes that mainly hold data.
# `field` lets us safely give a mutable default value (like an empty list).
from dataclasses import dataclass, field

# `Optional[X]` is a type hint meaning the value can be of type `X` OR `None`.
from typing import Optional


# `@dataclass` turns `Entry` into a structured data container representing one diary entry.
@dataclass
class Entry:
    # Local calendar date string in ISO format, e.g. "2026-12-28".
    # Stored separately from UTC timestamps so travel/timezones don't shift diary days.
    entry_date: str                              # Local YYYY-MM-DD
    # Main body text written by the user.
    content: str
    # Database primary key (`None` before the entry is saved for the first time).
    id: Optional[int] = None
    # Optional heading; can be `None` if the user only wrote body text.
    title: Optional[str] = None
    # Optional mood key (e.g. "peaceful", "happy"); matches keys in `mood.py`.
    mood: Optional[str] = None
    # Pre-calculated number of words in `content` (computed once on save for fast stats).
    word_count: int = 0
    # True when the user starred this entry as a favorite.
    is_favorite: bool = False
    # Foreign key to `writing_prompts.id` if started from a daily prompt.
    prompt_id: Optional[int] = None
    # Human-readable prompt quote loaded via a SQL LEFT JOIN when available.
    prompt_text: Optional[str] = None
    # List of tag display labels attached to this entry.
    # `default_factory=list` creates a fresh empty list per `Entry` instance
    # (using `= []` directly in Python dataclasses is forbidden because lists are shared).
    tags: list[str] = field(default_factory=list)  # display_name strings
    # UTC ISO-8601 timestamp recorded when the entry was first created.
    created_at: str = ""                         # UTC ISO-8601
    # UTC ISO-8601 timestamp updated whenever the entry is edited.
    updated_at: str = ""                         # UTC ISO-8601

    # `@property` lets callers read `entry.display_title` like a normal attribute
    # while computing the fallback dynamically.
    @property
    def display_title(self) -> str:
        # Use the explicit title if it exists and is not just spaces.
        if self.title and self.title.strip():
            return self.title.strip()
        # Otherwise, split the trimmed body text into lines and borrow the first line.
        first_line = (self.content or "").strip().splitlines()
        if first_line:
            text = first_line[0].strip()
            # Keep card titles tidy by clipping very long first lines at 47 characters + ellipsis.
            return text if len(text) <= 48 else text[:47].rstrip() + "…"
        # Fallback label if both title and body happen to be empty.
        return "Untitled entry"


# Represents the single active uncommitted draft stored in the `active_draft` table.
@dataclass
class Draft:
    # Local YYYY-MM-DD date associated with the draft.
    entry_date: str
    # Unsaved body text.
    content: str = ""
    # If `None`, this draft is for a brand-new entry.
    # If set to an integer ID, it holds unsaved edits to that existing saved entry.
    entry_id: Optional[int] = None
    # Optional unsaved title.
    title: Optional[str] = None
    # Optional unsaved mood key.
    mood: Optional[str] = None
    # Unsaved tag names (serialized as JSON when stored in SQLite).
    tags: list[str] = field(default_factory=list)
    # Optional linked prompt ID.
    prompt_id: Optional[int] = None
    # UTC timestamp when the draft was last auto-saved.
    updated_at: str = ""

    # Returns True if the user typed at least one non-whitespace character in title OR body.
    # Used to decide whether to keep a draft or clear an empty one.
    @property
    def has_content(self) -> bool:
        return bool((self.title and self.title.strip()) or (self.content and self.content.strip()))


# Bundles all query options for History search, filtering, sorting, and pagination.
@dataclass
class EntryFilter:
    # Free-text keyword matched against title, content, and tag names.
    search_query: str = ""
    # Optional mood key to filter by (e.g. "grateful").
    mood: Optional[str] = None
    # When True, return only starred favorite entries.
    favorite_only: bool = False
    # Optional normalized lowercase tag name (e.g. "tea").
    tag_name: Optional[str] = None  # normalized lowercase
    # Chronological order: "newest" (DESC) or "oldest" (ASC).
    sort_order: str = "newest"      # "newest" | "oldest"
    # Maximum number of rows to fetch in one batch (pagination).
    limit: int = 25
    # Number of rows to skip before starting this batch.
    offset: int = 0

    # Helps HistoryView decide which empty-state message to show:
    # "No matching pages" (when filters are active) vs "Your story starts here" (empty diary).
    @property
    def is_active(self) -> bool:
        return bool(
            (self.search_query and self.search_query.strip())
            or self.mood
            or self.favorite_only
            or self.tag_name
        )


# `frozen=True` makes instances read-only (immutable) after creation — safer for summary results.
@dataclass(frozen=True)
class MonthStats:
    year: int
    month: int
    entry_count: int
    total_words: int
    days_written: int


# Lightweight summary for a single calendar cell so CalendarView does not need to load full bodies.
@dataclass(frozen=True)
class CalendarDaySummary:
    entry_date: str
    entry_count: int
    primary_mood: Optional[str] = None
