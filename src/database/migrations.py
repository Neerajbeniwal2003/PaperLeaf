"""Versioned SQLite schema migrations and offline writing prompt seeds."""

from __future__ import annotations

from utils.dates import utc_now_iso

from .connection import DatabaseManager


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


MIGRATION_V1_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS writing_prompts (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    text      TEXT NOT NULL UNIQUE,
    category  TEXT NOT NULL DEFAULT 'reflection'
);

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
    FOREIGN KEY (prompt_id) REFERENCES writing_prompts(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_entries_date
    ON entries (entry_date DESC, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_entries_mood
    ON entries (mood) WHERE mood IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_entries_favorite
    ON entries (is_favorite) WHERE is_favorite = 1;

CREATE TABLE IF NOT EXISTS tags (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    display_name  TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entry_tags (
    entry_id  INTEGER NOT NULL,
    tag_id    INTEGER NOT NULL,
    PRIMARY KEY (entry_id, tag_id),
    FOREIGN KEY (entry_id) REFERENCES entries(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_entry_tags_tag
    ON entry_tags (tag_id);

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

CREATE TABLE IF NOT EXISTS app_settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""


def run_migrations(db: DatabaseManager) -> None:
    """Apply pending schema migrations idempotently."""
    with db.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version     INTEGER PRIMARY KEY,
                applied_at  TEXT NOT NULL
            )
            """
        )
        applied = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }

        if 1 not in applied:
            conn.executescript(MIGRATION_V1_SQL)
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.executemany(
                "INSERT OR IGNORE INTO writing_prompts (text, category) VALUES (?, ?)",
                CURATED_PROMPTS,
            )
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (1, ?)",
                (utc_now_iso(),),
            )
