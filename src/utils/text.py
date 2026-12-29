"""
MODULE OVERVIEW:
This file provides shared text-processing helpers used across Paperleaf for word
counting, card preview snippets, and tag cleanup/deduplication.

WHAT THIS FILE DOES:
1. Counts words in a single consistent way across Editor, Home, History, and SQLite.
2. Formats word counts cleanly ("1 word" vs "13 words" vs "1,000 words").
3. Generates concise preview snippets for entry cards without breaking words mid-letter.
4. Normalizes and deduplicates user tags (stripping leading `#` and extra spaces).

IMPORTANT COMPONENTS:
- count_words: Single source of truth for word counting across the app.
- format_word_count: Single source of truth for displaying word counts in the UI.
- make_snippet: Produces a clean short preview string for `EntryCard`.
- normalize_tag / deduplicate_tags: Keep tags consistent across SQLite and UI sheets.

CONNECTIONS:
- Depends on: Python standard library (`re`).
- Used by: `EntryRepository`, `EntryService`, `BackupService`, `cards.py`, `dialogs.py`,
  `HomeView`, `EditorView`, `AppRouter`, and tests.
"""

from __future__ import annotations

import re

# Pre-compiled regular expression matching one or more consecutive whitespace characters.
_TAG_CLEAN_RE = re.compile(r"\s+")


def count_words(text: str) -> int:
    """Count words accurately across Unicode text."""
    # Guard against `None` or empty strings.
    if not text:
        return 0
    # `.split()` with no arguments splits on any whitespace (spaces, tabs, newlines)
    # and ignores leading/trailing whitespace so empty tokens are never counted.
    return len(text.split())


def format_word_count(count: int) -> str:
    """Format a word count consistently across all screens."""
    # Singular "1 word" for 1; comma-formatted plural (e.g. "1,250 words") otherwise.
    return "1 word" if count == 1 else f"{count:,} words"


def make_snippet(content: str, title: str | None = None, max_chars: int = 120) -> str:
    """Build a calm, single-paragraph preview snippet from entry body."""
    # Collapse newlines and repeated spaces into single spaces for card previews.
    cleaned = " ".join((content or "").split())
    if not cleaned:
        return ""
    # If the entry has no explicit title and multiple lines, `Entry.display_title` already
    # borrowed line 1 as the card heading — skip line 1 here so the preview doesn't repeat it.
    if (not title or not title.strip()) and "\n" in (content or "").strip():
        lines = [ln.strip() for ln in content.strip().splitlines() if ln.strip()]
        if len(lines) > 1:
            cleaned = " ".join(lines[1:])
    # Return full preview when it already fits within `max_chars`.
    if len(cleaned) <= max_chars:
        return cleaned
    # Clip at the last whole word boundary (`rsplit(" ", 1)[0]`) so words aren't chopped awkwardly.
    clipped = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{clipped or cleaned[:max_chars]}…"


def normalize_tag(raw: str) -> tuple[str, str]:
    """Return (normalized_lower_key, cleaned_display_name)."""
    # Strip leading `#` characters and collapse internal whitespace to single spaces.
    display = _TAG_CLEAN_RE.sub(" ", (raw or "").strip().lstrip("#")).strip()
    # Cap tag length at 32 characters so tags fit nicely inside UI pills.
    display = display[:32]
    # Return lowercase uniqueness key paired with display casing.
    return display.lower(), display


def deduplicate_tags(raw_tags: list[str]) -> list[str]:
    """Preserve order while removing empty or case-insensitive duplicate tags."""
    seen: set[str] = set()
    result: list[str] = []
    for raw in raw_tags:
        key, display = normalize_tag(raw)
        # Skip empty tags and duplicates regardless of capitalization ("Rain" vs "rain").
        if key and key not in seen:
            seen.add(key)
            result.append(display)
    return result
