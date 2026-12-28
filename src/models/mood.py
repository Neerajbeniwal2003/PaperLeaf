"""Mood presets matching the Warm & Cozy organic ink palette."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class MoodOption:
    key: str
    label: str
    color: str
    soft_bg: str


MOODS: tuple[MoodOption, ...] = (
    MoodOption("peaceful", "Calm", "#6F8E81", "#E6EFEA"),
    MoodOption("happy", "Happy", "#C48F4B", "#F7ECE0"),
    MoodOption("grateful", "Grateful", "#B87965", "#F5E8E3"),
    MoodOption("reflective", "Thoughtful", "#787A94", "#EAEBF1"),
    MoodOption("inspired", "Inspired", "#B88B3F", "#F6EFE0"),
    MoodOption("tired", "Tired", "#8A7E73", "#ECE8E4"),
    MoodOption("anxious", "Heavy", "#A86457", "#F3E6E3"),
)

MOOD_BY_KEY: dict[str, MoodOption] = {m.key: m for m in MOODS}
VALID_MOOD_KEYS: frozenset[str] = frozenset(MOOD_BY_KEY.keys())


def get_mood(key: Optional[str]) -> Optional[MoodOption]:
    """Return the MoodOption for a key, or None if unset/unknown."""
    if not key:
        return None
    return MOOD_BY_KEY.get(key)
