"""Curated offline writing prompt model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WritingPrompt:
    id: int
    text: str
    category: str = "reflection"
