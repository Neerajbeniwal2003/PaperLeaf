"""
MODULE OVERVIEW:
This file defines Paperleaf's versioned SQLite database schema and seeds the 30
curated offline writing prompts on first launch.

WHAT THIS FILE DOES:
1. Stores `CURATED_PROMPTS`, the peaceful offline prompts displayed on the Home screen.
2. Stores `MIGRATION_V1_SQL`, the complete initial DDL creating all 7 tables and 4 indexes.
3. Provides `run_migrations()` to safely and idempotently apply unapplied schema versions.

IMPORTANT COMPONENTS:
- CURATED_PROMPTS: Tuple of `(prompt_text, category)` pairs inserted once during migration v1.
- MIGRATION_V1_SQL: SQL script defining `schema_migrations`, `writing_prompts`, `entries`,
  `tags`, `entry_tags`, `active_draft`, and `app_settings`.
- run_migrations: Checks applied versions so re-running it on every startup is safe.

CONNECTIONS:
- Depends on: `DatabaseManager` (`connection.py`) and `utc_now_iso` (`utils/dates.py`).
- Used by: `src/main.py` at startup, `BackupService` after restoring a `.db` snapshot, and tests.
"""

from __future__ import annotations

from utils.dates import utc_now_iso

from .connection import DatabaseManager


# Tuple of 30 offline writing prompts: `(prompt sentence, category)`.
# A tuple is used because this seed list is fixed reference data.
CURATED_PROMPTS: tuple[tuple[str, str], ...] = (
    ("What small moment brought you peace today?", "calm"),
    ("Name three quiet things you are grateful for right now.", "gratitude"),
    ("What does your mind need to gently set down tonight?", "calm"),
    ("Describe a sound, scent, or texture you noticed today.", "mindfulness"),
    ("What made you smile, even briefly, this week?", "joy"),
    ("If you could give your future self one kind sentence, what would it be?", "kindness"),
    ("What felt heavy today, and what helped lighten it?", "reflection"),
    ("Write about a corner of your day that felt completely unhurried.", "calm"),
    ("Who showed up for you recently, in a big or quiet way?", "gratitude"),
    ("What is a lesson this past week tried to teach you?", "growth"),
    ("What are you looking forward to tomorrow?", "hope"),
    ("Describe the weather today as if it mirrored your mood.", "reflection"),
    ("What habit or ritual made you feel grounded today?", "calm"),
    ("When did you feel most like yourself today?", "identity"),
    ("What is one simple pleasure you want more of this month?", "joy"),
    ("What conversation stayed with you after it ended?", "reflection"),
    ("Write a short thank-you note to something ordinary you rely on.", "gratitude"),
    ("What surprised you about today?", "curiosity"),
    ("How is your body feeling right now, from shoulders to breath?", "mindfulness"),
    ("What unfinished thought has been looping in your mind?", "reflection"),
    ("Recall a favorite memory of a warm drink or quiet morning.", "memory"),
    ("What boundary helped protect your energy today?", "growth"),
    ("Describe today in just three honest words, then unpack them.", "reflection"),
    ("What would make tomorrow feel gentler than today?", "hope"),
    ("What song, book, or quote resonates with your season of life?", "curiosity"),
    ("What did you do today simply because it brought you comfort?", "kindness"),
    ("If today were a chapter title, what would you call it?", "reflection"),
    ("Notice one thing you are proud of handling this week.", "growth"),
    ("Write about a place where you always exhale a little deeper.", "calm"),
    ("What truth feels easier to write down than to say out loud?", "reflection"),
)


# SAFE MODIFICATION GUIDE (Database Structure):
# Never edit Migration v1 after users already have a database — instead, append a new
# `if 2 not in applied:` block inside `run_migrations()` so existing data upgrades safely.
MIGRATION_V1_SQL = """
-- Tracks which schema version numbers have already been applied to this database file.
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL
);

-- Stores offline writing prompts shown on the Home card and linked to entries.
CREATE TABLE IF NOT EXISTS writing_prompts (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    text      TEXT NOT NULL UNIQUE,
    category  TEXT NOT NULL DEFAULT 'reflection'
);

-- Main diary entries table.
-- CHECK constraints protect data integrity at the SQLite level itself.
CREATE TABLE IF NOT EXISTS entries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date   TEXT NOT NULL,
    title        TEXT,
    content      TEXT NOT NULL,
    mood         TEXT CHECK (
        mood IS NULL OR mood IN (
            'peaceful', 'happy', 'grateful',
            'reflective', 'tired', 'anxious', 'inspired'
        )
    ),
    word_count   INTEGER NOT NULL DEFAULT 0,
    is_favorite  INTEGER NOT NULL DEFAULT 0 CHECK (is_favorite IN (0, 1)),
    prompt_id    INTEGER,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    -- If a prompt is removed, keep the diary entry and simply set `prompt_id` to NULL.
    FOREIGN KEY (prompt_id) REFERENCES writing_prompts(id) ON DELETE SET NULL
);

-- Speeds up chronological listing on Home, History, and Calendar.
CREATE INDEX IF NOT EXISTS idx_entries_date
    ON entries (entry_date DESC, created_at DESC);

-- Partial index covering only entries that have a mood set.
CREATE INDEX IF NOT EXISTS idx_entries_mood
    ON entries (mood) WHERE mood IS NOT NULL;

-- Partial index covering only starred favorite entries.
CREATE INDEX IF NOT EXISTS idx_entries_favorite
    ON entries (is_favorite) WHERE is_favorite = 1;

-- Normalized tags table; `name` stores lowercase uniqueness key, `display_name` keeps casing.
CREATE TABLE IF NOT EXISTS tags (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    display_name  TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

-- Join (many-to-many) table linking entries to tags.
-- `ON DELETE CASCADE` removes link rows automatically when an entry or tag is deleted.
CREATE TABLE IF NOT EXISTS entry_tags (
    entry_id  INTEGER NOT NULL,
    tag_id    INTEGER NOT NULL,
    PRIMARY KEY (entry_id, tag_id),
    FOREIGN KEY (entry_id) REFERENCES entries(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

-- Speeds up filtering entries by a specific tag.
CREATE INDEX IF NOT EXISTS idx_entry_tags_tag
    ON entry_tags (tag_id);

-- Singleton table (`CHECK (id = 1)`) storing at most one active uncommitted draft.
-- Keeping drafts separate prevents half-written text from polluting saved History/Calendar.
CREATE TABLE IF NOT EXISTS active_draft (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    entry_id    INTEGER,
    entry_date  TEXT NOT NULL,
    title       TEXT,
    content     TEXT NOT NULL DEFAULT '',
    mood        TEXT,
    tags_json   TEXT NOT NULL DEFAULT '[]',
    prompt_id   INTEGER,
    updated_at  TEXT NOT NULL
);

-- Simple key-value table for user preferences and optional hashed PIN lock data.
CREATE TABLE IF NOT EXISTS app_settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""


def run_migrations(db: DatabaseManager) -> None:
    """Apply pending schema migrations idempotently."""
    # Run the migration check inside an atomic transaction.
    with db.transaction() as conn:
        # Ensure the tracking table exists even on a brand-new empty database.
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version     INTEGER PRIMARY KEY,
                applied_at  TEXT NOT NULL
            )
            """
        )
        # Set comprehension collects every version integer that has already run.
        applied = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }

        # Apply Migration v1 only if it has not been recorded yet.
        if 1 not in applied:
            # `executescript()` executes multiple SQL statements in one call.
            conn.executescript(MIGRATION_V1_SQL)
            # Re-enable foreign keys explicitly after `executescript`.
            conn.execute("PRAGMA foreign_keys = ON;")
            # `executemany()` runs the same parameterized INSERT once per tuple in `CURATED_PROMPTS`.
            # `INSERT OR IGNORE` safely skips duplicates if a prompt already exists.
            conn.executemany(
                "INSERT OR IGNORE INTO writing_prompts (text, category) VALUES (?, ?)",
                CURATED_PROMPTS,
            )
            # Record version 1 as completed so future launches skip this block.
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (1, ?)",
                (utc_now_iso(),),
            )
