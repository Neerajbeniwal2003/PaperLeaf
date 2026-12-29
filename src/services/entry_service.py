"""
MODULE OVERVIEW:
This file sits between the UI and the database repositories for all diary writing
and reading workflows.

WHAT THIS FILE DOES:
1. Validates new/edited entries (rejecting empty body text, normalizing moods and tags,
   and computing `word_count` using the single shared `count_words()` helper).
2. Creates or updates entries while preserving `created_at` on edits.
3. Carefully manages the single uncommitted draft (only clearing a draft when it
   belongs to the entry being saved or deleted, never wiping an unrelated draft).
4. Exposes simple, UI-friendly methods for History, Calendar, Home stats, and Prompts.

IMPORTANT COMPONENTS:
- EntryService.save_entry: Core save pipeline (validate → compute word count → persist → clear matching draft).
- EntryService.toggle_favorite / delete_entry / delete_all_entries: Entry lifecycle actions.
- EntryService.get_active_draft / save_draft / discard_draft: Draft persistence helpers.
- EntryService.get_daily_prompt / shuffle_prompt / get_prompt: Offline prompt helpers.

CONNECTIONS:
- Depends on: `EntryRepository`, `TagRepository`, `DraftRepository`, `PromptRepository`,
  `models`, `utils.dates.today_iso`, `utils.text.count_words`, `utils.text.deduplicate_tags`.
- Used by: `AppState`, `HomeView`, `EditorView`, `HistoryView`, `CalendarView`, `SettingsView`, and tests.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from database.repositories import DraftRepository, EntryRepository, PromptRepository, TagRepository
from models.entry import CalendarDaySummary, Draft, Entry, EntryFilter, MonthStats
from models.mood import VALID_MOOD_KEYS
from models.prompt import WritingPrompt
from models.tag import Tag
from utils.dates import today_iso
from utils.text import count_words, deduplicate_tags


class EntryService:
    # Receive all four needed repositories through `__init__` (dependency injection).
    def __init__(
        self,
        entry_repo: EntryRepository,
        tag_repo: TagRepository,
        draft_repo: DraftRepository,
        prompt_repo: PromptRepository,
    ) -> None:
        self._entries = entry_repo
        self._tags = tag_repo
        self._drafts = draft_repo
        self._prompts = prompt_repo

    # The `*` forces callers to pass all arguments by keyword name (e.g. `content=...`),
    # preventing accidental mistakes like swapping `title` and `content`.
    def save_entry(
        self,
        *,
        content: str,
        entry_date: str,
        title: Optional[str] = None,
        mood: Optional[str] = None,
        tags: Optional[list[str]] = None,
        is_favorite: bool = False,
        prompt_id: Optional[int] = None,
        entry_id: Optional[int] = None,
    ) -> Entry:
        """Validate, compute word count, persist an entry, and clear its matching draft."""
        # Remove leading/trailing whitespace so whitespace-only entries are rejected.
        clean_content = (content or "").strip()
        if not clean_content:
            # Raise a clear user-facing ValueError that `EditorView` catches and shows as a toast.
            raise ValueError("Write a few words before saving your entry.")

        # Normalize optional fields before building the `Entry` object.
        clean_title = title.strip() if title and title.strip() else None
        # Silently drop unknown mood strings so invalid values never hit the SQL CHECK constraint.
        clean_mood = mood if mood in VALID_MOOD_KEYS else None
        clean_tags = deduplicate_tags(tags or [])
        # Single source of truth for stored `word_count` across Home, History, Calendar, and Stats.
        words = count_words(clean_content)

        entry = Entry(
            id=entry_id,
            entry_date=entry_date or today_iso(),
            title=clean_title,
            content=clean_content,
            mood=clean_mood,
            word_count=words,
            is_favorite=is_favorite,
            prompt_id=prompt_id,
            tags=clean_tags,
        )

        # Decide whether to INSERT a new row or UPDATE an existing row.
        if entry_id is None:
            saved = self._entries.create(entry)
        else:
            existing = self._entries.get_by_id(entry_id)
            if existing is None:
                # Handle edge case where the original row was deleted while a draft existed.
                saved = self._entries.create(entry)
            else:
                # Preserve the original creation timestamp when editing an existing entry.
                entry.created_at = existing.created_at
                saved = self._entries.update(entry)

        # Clear `active_draft` ONLY if that draft belongs to this same entry (or new entry).
        # Saving Entry #2 must never silently delete an unrelated draft for Entry #1!
        active_draft = self._drafts.get()
        if active_draft is not None and (
            (entry_id is None and active_draft.entry_id is None)
            or (entry_id is not None and active_draft.entry_id == entry_id)
        ):
            self._drafts.clear()
        return saved

    def get_entry(self, entry_id: int) -> Optional[Entry]:
        """Fetch one saved entry by ID."""
        return self._entries.get_by_id(entry_id)

    def toggle_favorite(self, entry_id: int, new_state: bool) -> None:
        """Persist a change to an entry's favorite star."""
        self._entries.set_favorite(entry_id, new_state)

    def delete_entry(self, entry_id: int) -> None:
        """Delete an entry and clear `active_draft` only if it belonged to that deleted entry."""
        self._entries.delete(entry_id)
        draft = self._drafts.get()
        if draft and draft.entry_id == entry_id:
            self._drafts.clear()

    def delete_all_entries(self) -> None:
        """Permanently delete every entry, tag, link, and draft."""
        self._entries.delete_all()

    def list_recent(self, limit: int = 3) -> list[Entry]:
        """Fetch the latest `limit` entries for the Home screen."""
        return self._entries.list_recent(limit=limit)

    def list_filtered(self, entry_filter: EntryFilter) -> list[Entry]:
        """Fetch one paginated slice of History entries matching `entry_filter`."""
        return self._entries.list_filtered(entry_filter)

    def count_filtered(self, entry_filter: EntryFilter) -> int:
        """Count all entries matching `entry_filter`."""
        return self._entries.count_filtered(entry_filter)

    def list_by_date(self, entry_date: str) -> list[Entry]:
        """Fetch all entries written on one calendar day."""
        return self._entries.list_by_date(entry_date)

    def list_tags(self) -> list[Tag]:
        """Fetch all tags ordered by usage count."""
        return self._tags.list_all_with_counts()

    def get_month_stats(self, year: Optional[int] = None, month: Optional[int] = None) -> MonthStats:
        """Return entry count, total words, and days written for the given (or current) month."""
        today = date.today()
        return self._entries.get_month_stats(year or today.year, month or today.month)

    def get_calendar_summaries(self, year: int, month: int) -> dict[str, CalendarDaySummary]:
        """Return lightweight mood/count dots for one calendar month."""
        return self._entries.get_calendar_summaries(year, month)

    # --- Draft lifecycle ---
    def get_active_draft(self) -> Optional[Draft]:
        """Return the uncommitted draft only if it actually contains title or body text."""
        draft = self._drafts.get()
        if draft and draft.has_content:
            return draft
        return None

    def save_draft(
        self,
        *,
        entry_id: Optional[int],
        entry_date: str,
        title: Optional[str],
        content: str,
        mood: Optional[str],
        tags: list[str],
        prompt_id: Optional[int],
    ) -> None:
        """Persist non-empty draft edits, or clear the draft if both title and body are empty."""
        draft = Draft(
            entry_id=entry_id,
            entry_date=entry_date or today_iso(),
            title=title.strip() if title and title.strip() else None,
            content=content or "",
            mood=mood if mood in VALID_MOOD_KEYS else None,
            tags=deduplicate_tags(tags),
            prompt_id=prompt_id,
        )
        if draft.has_content:
            self._drafts.save(draft)
        else:
            self._drafts.clear()

    def discard_draft(self) -> None:
        """Remove the currently saved uncommitted draft."""
        self._drafts.clear()

    # --- Prompts ---
    def get_daily_prompt(self) -> Optional[WritingPrompt]:
        """Return today's stable offline prompt using the calendar date ordinal."""
        return self._prompts.get_daily_prompt(date.today().toordinal())

    def shuffle_prompt(self, exclude_id: Optional[int] = None) -> Optional[WritingPrompt]:
        """Pick a different random offline prompt."""
        return self._prompts.get_random_prompt(exclude_id=exclude_id)

    def get_prompt(self, prompt_id: Optional[int]) -> Optional[WritingPrompt]:
        """Return one prompt by ID, or None if `prompt_id` is None."""
        if prompt_id is None:
            return None
        return self._prompts.get_by_id(prompt_id)
