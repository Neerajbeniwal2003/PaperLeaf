"""Repository for curated offline writing prompts."""

from __future__ import annotations

import random
from typing import Optional

from database.connection import DatabaseManager
from models.prompt import WritingPrompt


class PromptRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def list_all(self) -> list[WritingPrompt]:
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT id, text, category FROM writing_prompts ORDER BY id ASC"
            ).fetchall()
        return [
            WritingPrompt(id=int(r["id"]), text=r["text"], category=r["category"])
            for r in rows
        ]

    def get_by_id(self, prompt_id: int) -> Optional[WritingPrompt]:
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT id, text, category FROM writing_prompts WHERE id = ?",
                (prompt_id,),
            ).fetchone()
        if not row:
            return None
        return WritingPrompt(id=int(row["id"]), text=row["text"], category=row["category"])

    def get_daily_prompt(self, seed_ordinal: int) -> Optional[WritingPrompt]:
        prompts = self.list_all()
        if not prompts:
            return None
        return prompts[seed_ordinal % len(prompts)]

    def get_random_prompt(self, exclude_id: Optional[int] = None) -> Optional[WritingPrompt]:
        prompts = self.list_all()
        if not prompts:
            return None
        candidates = [p for p in prompts if p.id != exclude_id] or prompts
        return random.choice(candidates)
