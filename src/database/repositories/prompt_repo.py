"""
MODULE OVERVIEW:
This file retrieves curated offline writing prompts from the SQLite `writing_prompts` table.

WHAT THIS FILE DOES:
1. Lists all seeded prompts sorted by ID.
2. Fetches a single prompt by ID (used when reopening an entry linked to a prompt).
3. Picks a deterministic daily prompt using modulo arithmetic on the current day number.
4. Shuffles to a random prompt while avoiding repeating the one currently displayed.

IMPORTANT COMPONENTS:
- PromptRepository.list_all / get_by_id / get_daily_prompt / get_random_prompt.

CONNECTIONS:
- Depends on: `DatabaseManager`, `WritingPrompt` (`models/prompt.py`), stdlib `random`.
- Used by: `EntryService` (`src/services/entry_service.py`).
"""

from __future__ import annotations

import random
from typing import Optional

from database.connection import DatabaseManager
from models.prompt import WritingPrompt


class PromptRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def list_all(self) -> list[WritingPrompt]:
        """Return every prompt stored in SQLite."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT id, text, category FROM writing_prompts ORDER BY id ASC"
            ).fetchall()
        # List comprehension converts each SQLite row into a `WritingPrompt` dataclass.
        return [
            WritingPrompt(id=int(r["id"]), text=r["text"], category=r["category"])
            for r in rows
        ]

    def get_by_id(self, prompt_id: int) -> Optional[WritingPrompt]:
        """Fetch one prompt by primary key, or None if not found."""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT id, text, category FROM writing_prompts WHERE id = ?",
                (prompt_id,),
            ).fetchone()
        if not row:
            return None
        return WritingPrompt(id=int(row["id"]), text=row["text"], category=row["category"])

    def get_daily_prompt(self, seed_ordinal: int) -> Optional[WritingPrompt]:
        """Pick one consistent prompt for the entire day using modulo (`%`)."""
        prompts = self.list_all()
        if not prompts:
            return None
        # Using `seed_ordinal % len(prompts)` ensures the prompt cycles evenly through all 30.
        return prompts[seed_ordinal % len(prompts)]

    def get_random_prompt(self, exclude_id: Optional[int] = None) -> Optional[WritingPrompt]:
        """Pick a random prompt, avoiding the currently shown prompt when possible."""
        prompts = self.list_all()
        if not prompts:
            return None
        # Keep all prompts except `exclude_id`; fall back to full list if only 1 prompt exists.
        candidates = [p for p in prompts if p.id != exclude_id] or prompts
        return random.choice(candidates)
