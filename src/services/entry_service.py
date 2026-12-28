"""Business logic for diary entries, drafts, prompts, and calendar views."""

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
        clean_content = (content or "").strip()
        if not clean_content:
            raise ValueError("Write a few words before saving your entry.")

        clean_title = title.strip() if title and title.strip() else None
        clean_mood = mood if mood in VALID_MOOD_KEYS else None
        clean_tags = deduplicate_tags(tags or [])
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

        if entry_id is None:
            saved = self._entries.create(entry)
        else:
            existing = self._entries.get_by_id(entry_id)
            if existing is None:
                saved = self._entries.create(entry)
            else:
                entry.created_at = existing.created_at
                saved = self._entries.update(entry)

        active_draft = self._drafts.get()
        if active_draft is not None and (
            (entry_id is None and active_draft.entry_id is None)
            or (entry_id is not None and active_draft.entry_id == entry_id)
        ):
            self._drafts.clear()
        return saved

    def get_entry(self, entry_id: int) -> Optional[Entry]:
        return self._entries.get_by_id(entry_id)

    def toggle_favorite(self, entry_id: int, new_state: bool) -> None:
        self._entries.set_favorite(entry_id, new_state)

    def delete_entry(self, entry_id: int) -> None:
        self._entries.delete(entry_id)
        draft = self._drafts.get()
        if draft and draft.entry_id == entry_id:
            self._drafts.clear()

    def delete_all_entries(self) -> None:
        self._entries.delete_all()

    def list_recent(self, limit: int = 3) -> list[Entry]:
        return self._entries.list_recent(limit=limit)

    def list_filtered(self, entry_filter: EntryFilter) -> list[Entry]:
        return self._entries.list_filtered(entry_filter)

    def count_filtered(self, entry_filter: EntryFilter) -> int:
        return self._entries.count_filtered(entry_filter)

    def list_by_date(self, entry_date: str) -> list[Entry]:
        return self._entries.list_by_date(entry_date)

    def list_tags(self) -> list[Tag]:
        return self._tags.list_all_with_counts()

    def get_month_stats(self, year: Optional[int] = None, month: Optional[int] = None) -> MonthStats:
        today = date.today()
        return self._entries.get_month_stats(year or today.year, month or today.month)

    def get_calendar_summaries(self, year: int, month: int) -> dict[str, CalendarDaySummary]:
        return self._entries.get_calendar_summaries(year, month)

    # --- Draft lifecycle ---
    def get_active_draft(self) -> Optional[Draft]:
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
        self._drafts.clear()

    # --- Prompts ---
    def get_daily_prompt(self) -> Optional[WritingPrompt]:
        return self._prompts.get_daily_prompt(date.today().toordinal())

    def shuffle_prompt(self, exclude_id: Optional[int] = None) -> Optional[WritingPrompt]:
        return self._prompts.get_random_prompt(exclude_id=exclude_id)

    def get_prompt(self, prompt_id: Optional[int]) -> Optional[WritingPrompt]:
        if prompt_id is None:
            return None
        return self._prompts.get_by_id(prompt_id)
