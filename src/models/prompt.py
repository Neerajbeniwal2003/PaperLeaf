"""
MODULE OVERVIEW:
This file defines the data model for a curated offline writing prompt.

WHAT THIS FILE DOES:
1. Provides the `WritingPrompt` immutable dataclass representing one row from `writing_prompts`.

IMPORTANT COMPONENTS:
- WritingPrompt: Holds prompt database `id`, prompt `text`, and `category` label.

CONNECTIONS:
- Depends on: Python standard library (`dataclasses`).
- Used by: `PromptRepository`, `EntryService`, `prompt_card`, `HomeView`, and `EditorView`.
"""

from dataclasses import dataclass


# `frozen=True` makes prompts read-only because users choose/shuffle them rather than editing them.
@dataclass(frozen=True)
class WritingPrompt:
    # Primary key from the SQLite `writing_prompts` table.
    id: int
    # The prompt sentence displayed on Home and as a quote inside Editor.
    text: str
    # Grouping label such as "calm", "gratitude", or "reflection".
    category: str = "reflection"
