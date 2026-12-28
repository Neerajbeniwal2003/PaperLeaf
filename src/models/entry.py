"""Core diary entry, draft, filter, and summary models."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Entry:
    entry_date: str                              # Local YYYY-MM-DD
    content: str
    id: Optional[int] = None
    title: Optional[str] = None
    mood: Optional[str] = None
    word_count: int = 0
    is_favorite: bool = False
    prompt_id: Optional[int] = None
    prompt_text: Optional[str] = None
    tags: list[str] = field(default_factory=list)  # display_name strings
    created_at: str = ""                         # UTC ISO-8601
    updated_at: str = ""                         # UTC ISO-8601

    @property
    def display_title(self) -> str:
        if self.title and self.title.strip():
            return self.title.strip()
        first_line = (self.content or "").strip().splitlines()
        if first_line:
            text = first_line[0].strip()
            return text if len(text) <= 48 else text[:47].rstrip() + "…"
        return "Untitled entry"


@dataclass
class Draft:
    entry_date: str
    content: str = ""
    entry_id: Optional[int] = None
    title: Optional[str] = None
    mood: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    prompt_id: Optional[int] = None
    updated_at: str = ""

    @property
    def has_content(self) -> bool:
        return bool((self.title and self.title.strip()) or (self.content and self.content.strip()))


@dataclass
class EntryFilter:
    search_query: str = ""
    mood: Optional[str] = None
    favorite_only: bool = False
    tag_name: Optional[str] = None  # normalized lowercase
    sort_order: str = "newest"      # "newest" | "oldest"
    limit: int = 25
    offset: int = 0

    @property
    def is_active(self) -> bool:
        return bool(
            (self.search_query and self.search_query.strip())
            or self.mood
            or self.favorite_only
            or self.tag_name
        )


@dataclass(frozen=True)
class MonthStats:
    year: int
    month: int
    entry_count: int
    total_words: int
    days_written: int


@dataclass(frozen=True)
class CalendarDaySummary:
    entry_date: str
    entry_count: int
    primary_mood: Optional[str] = None
