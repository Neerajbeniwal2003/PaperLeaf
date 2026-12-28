"""Text helpers for word counts, snippets, and tag normalization."""

from __future__ import annotations

import re

_TAG_CLEAN_RE = re.compile(r"\s+")


def count_words(text: str) -> int:
    """Count words accurately across Unicode text."""
    if not text:
        return 0
    return len(text.split())


def format_word_count(count: int) -> str:
    """Format a word count consistently across all screens."""
    return "1 word" if count == 1 else f"{count:,} words"


def make_snippet(content: str, title: str | None = None, max_chars: int = 120) -> str:
    """Build a calm, single-paragraph preview snippet from entry body."""
    cleaned = " ".join((content or "").split())
    if not cleaned:
        return ""
    if (not title or not title.strip()) and "\n" in (content or "").strip():
        lines = [ln.strip() for ln in content.strip().splitlines() if ln.strip()]
        if len(lines) > 1:
            cleaned = " ".join(lines[1:])
    if len(cleaned) <= max_chars:
        return cleaned
    clipped = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{clipped or cleaned[:max_chars]}…"


def normalize_tag(raw: str) -> tuple[str, str]:
    """Return (normalized_lower_key, cleaned_display_name)."""
    display = _TAG_CLEAN_RE.sub(" ", (raw or "").strip().lstrip("#")).strip()
    display = display[:32]
    return display.lower(), display


def deduplicate_tags(raw_tags: list[str]) -> list[str]:
    """Preserve order while removing empty or case-insensitive duplicate tags."""
    seen: set[str] = set()
    result: list[str] = []
    for raw in raw_tags:
        key, display = normalize_tag(raw)
        if key and key not in seen:
            seen.add(key)
            result.append(display)
    return result
