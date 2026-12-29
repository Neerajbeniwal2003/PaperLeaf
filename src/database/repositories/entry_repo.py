"""
MODULE OVERVIEW:
This file is the primary SQL repository for diary entries. Every SQL query that
creates, reads, updates, deletes, searches, filters, counts, or summarizes entries
lives here.

WHAT THIS FILE DOES:
1. Inserts, updates, favorites, and deletes diary entries (and cleans up unused orphan tags).
2. Loads entries hydrated with their linked prompt quote (`LEFT JOIN`) and attached tags.
3. Powers History search and multi-facet filtering (mood, favorite, tag, literal `%`/`_` escaping).
4. Computes Home monthly statistics and lightweight Calendar day summaries in SQL.
5. Detects duplicate entries during backup merges (`exists_duplicate`).

IMPORTANT COMPONENTS:
- create / update / set_favorite / delete / delete_all: Write operations inside transactions.
- get_by_id / list_recent / list_filtered / count_filtered / list_by_date / list_all: Queries.
- get_month_stats / get_calendar_summaries / get_totals: Aggregate SQL queries.
- _sync_tags / _hydrate_rows / _fetch_tags_map / _row_to_entry: Internal mapping helpers.

CONNECTIONS:
- Depends on: `DatabaseManager`, `models.entry`, `utils.dates`, and `utils.text`.
- Used by: `EntryService`, `SettingsService`, and `BackupService`.
"""

from __future__ import annotations

import sqlite3
from typing import Optional

from database.connection import DatabaseManager
from models.entry import CalendarDaySummary, Entry, EntryFilter, MonthStats
from utils.dates import month_bounds, utc_now_iso
from utils.text import deduplicate_tags, normalize_tag


class EntryRepository:
    def __init__(self, db: DatabaseManager) -> None:
        # Store the shared `DatabaseManager` so every method uses the same locked connection.
        self._db = db

    def create(self, entry: Entry) -> Entry:
        """Insert a new diary entry plus its tags and return the saved `Entry`."""
        now = utc_now_iso()
        # Preserve incoming timestamps when restoring backups; otherwise stamp current UTC time.
        entry.created_at = entry.created_at or now
        entry.updated_at = entry.updated_at or now
        # Store blank/whitespace-only titles as SQL `NULL` rather than empty strings.
        clean_title = entry.title.strip() if entry.title and entry.title.strip() else None

        # Atomic transaction ensures both the entry row and its tag links succeed together.
        with self._db.transaction() as conn:
            # `?` placeholders pass values separately from SQL text to prevent SQL injection.
            cur = conn.execute(
                """
                INSERT INTO entries (
                    entry_date, title, content, mood,
                    word_count, is_favorite, prompt_id,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.entry_date,
                    clean_title,
                    entry.content,
                    entry.mood,
                    entry.word_count,
                    # SQLite has no native BOOLEAN column type; store 1 (True) or 0 (False).
                    1 if entry.is_favorite else 0,
                    entry.prompt_id,
                    entry.created_at,
                    entry.updated_at,
                ),
            )
            # `cur.lastrowid` gives the auto-incremented primary key assigned by SQLite.
            entry_id = int(cur.lastrowid)
            # Insert/link tags inside the same transaction.
            self._sync_tags(conn, entry_id, entry.tags, now)
        # Re-read the hydrated entry (including `id`, `tags`, and optional `prompt_text`).
        return self.get_by_id(entry_id)  # type: ignore[return-value]

    def update(self, entry: Entry) -> Entry:
        """Update an existing entry row and synchronize its attached tags."""
        if entry.id is None:
            raise ValueError("Cannot update entry without an id")
        now = utc_now_iso()
        clean_title = entry.title.strip() if entry.title and entry.title.strip() else None

        with self._db.transaction() as conn:
            conn.execute(
                """
                UPDATE entries
                SET entry_date = ?,
                    title = ?,
                    content = ?,
                    mood = ?,
                    word_count = ?,
                    is_favorite = ?,
                    prompt_id = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    entry.entry_date,
                    clean_title,
                    entry.content,
                    entry.mood,
                    entry.word_count,
                    1 if entry.is_favorite else 0,
                    entry.prompt_id,
                    now,
                    entry.id,
                ),
            )
            # Replace old entry-tag associations and prune any tags left unused.
            self._sync_tags(conn, entry.id, entry.tags, now)
        return self.get_by_id(entry.id)  # type: ignore[return-value]

    def set_favorite(self, entry_id: int, is_favorite: bool) -> None:
        """Toggle only the favorite flag without touching body text or tags."""
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE entries SET is_favorite = ?, updated_at = ? WHERE id = ?",
                (1 if is_favorite else 0, utc_now_iso(), entry_id),
            )

    def delete(self, entry_id: int) -> None:
        """Delete one entry (`entry_tags` cascade automatically) and remove orphaned tags."""
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
            # Clean up tags that are no longer referenced by any remaining entry.
            conn.execute(
                "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM entry_tags)"
            )

    def delete_all(self) -> None:
        """Wipe all entries, tags, associations, and any uncommitted draft."""
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM entry_tags")
            conn.execute("DELETE FROM entries")
            conn.execute("DELETE FROM tags")
            conn.execute("DELETE FROM active_draft")

    def get_by_id(self, entry_id: int) -> Optional[Entry]:
        """Fetch one entry by primary key, including its prompt quote and tags."""
        with self._db.read() as conn:
            # LEFT JOIN keeps the entry even when `prompt_id` is NULL.
            row = conn.execute(
                """
                SELECT e.*, wp.text AS prompt_text
                FROM entries e
                LEFT JOIN writing_prompts wp ON wp.id = e.prompt_id
                WHERE e.id = ?
                """,
                (entry_id,),
            ).fetchone()
            if not row:
                return None
            # Look up attached tag display names using the helper.
            tags = self._fetch_tags_map(conn, [entry_id]).get(entry_id, [])
            return self._row_to_entry(row, tags)

    def list_recent(self, limit: int = 3) -> list[Entry]:
        """Return the most recent diary entries for the Home screen."""
        with self._db.read() as conn:
            # Order by diary day first, then creation time, then ID as a deterministic tie-breaker.
            rows = conn.execute(
                """
                SELECT e.*, wp.text AS prompt_text
                FROM entries e
                LEFT JOIN writing_prompts wp ON wp.id = e.prompt_id
                ORDER BY e.entry_date DESC, e.created_at DESC, e.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return self._hydrate_rows(conn, rows)

    def list_filtered(self, entry_filter: EntryFilter) -> list[Entry]:
        """Return paginated entries matching search text, mood, favorite, and tag filters."""
        # Collect SQL WHERE conditions dynamically alongside their bound parameter values.
        clauses: list[str] = []
        params: list[object] = []

        if entry_filter.mood:
            clauses.append("e.mood = ?")
            params.append(entry_filter.mood)

        if entry_filter.favorite_only:
            clauses.append("e.is_favorite = 1")

        if entry_filter.tag_name:
            # `EXISTS (...)` avoids duplicating entry rows when an entry has multiple tags.
            clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM entry_tags et
                    JOIN tags t ON t.id = et.tag_id
                    WHERE et.entry_id = e.id AND t.name = ?
                )
                """
            )
            params.append(entry_filter.tag_name.strip().lower())

        query = (entry_filter.search_query or "").strip()
        if query:
            # Escape SQL LIKE wildcards (`\`, `%`, `_`) so searching "100%" matches literally.
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            # `COLLATE NOCASE` makes matching case-insensitive; `COALESCE` turns NULL title into ''.
            clauses.append(
                """
                (
                    COALESCE(e.title, '') LIKE ? ESCAPE '\\' COLLATE NOCASE
                    OR e.content LIKE ? ESCAPE '\\' COLLATE NOCASE
                    OR EXISTS (
                        SELECT 1 FROM entry_tags et
                        JOIN tags t ON t.id = et.tag_id
                        WHERE et.entry_id = e.id
                          AND (
                              t.name LIKE ? ESCAPE '\\' COLLATE NOCASE
                              OR t.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE
                          )
                    )
                )
                """
            )
            # Four `?` placeholders require four bound copies of `like`.
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        # Whitelist sort direction strictly ("ASC" or "DESC") — never interpolate raw user input.
        order = "ASC" if entry_filter.sort_order == "oldest" else "DESC"

        sql = f"""
            SELECT e.*, wp.text AS prompt_text
            FROM entries e
            LEFT JOIN writing_prompts wp ON wp.id = e.prompt_id
            {where_sql}
            ORDER BY e.entry_date {order}, e.created_at {order}, e.id {order}
            LIMIT ? OFFSET ?
        """
        params.extend([entry_filter.limit, entry_filter.offset])

        with self._db.read() as conn:
            rows = conn.execute(sql, params).fetchall()
            return self._hydrate_rows(conn, rows)

    def count_filtered(self, entry_filter: EntryFilter) -> int:
        """Return total number of entries matching filters (used for 'Load more' count)."""
        clauses: list[str] = []
        params: list[object] = []

        if entry_filter.mood:
            clauses.append("e.mood = ?")
            params.append(entry_filter.mood)

        if entry_filter.favorite_only:
            clauses.append("e.is_favorite = 1")

        if entry_filter.tag_name:
            clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM entry_tags et
                    JOIN tags t ON t.id = et.tag_id
                    WHERE et.entry_id = e.id AND t.name = ?
                )
                """
            )
            params.append(entry_filter.tag_name.strip().lower())

        query = (entry_filter.search_query or "").strip()
        if query:
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            clauses.append(
                """
                (
                    COALESCE(e.title, '') LIKE ? ESCAPE '\\' COLLATE NOCASE
                    OR e.content LIKE ? ESCAPE '\\' COLLATE NOCASE
                    OR EXISTS (
                        SELECT 1 FROM entry_tags et
                        JOIN tags t ON t.id = et.tag_id
                        WHERE et.entry_id = e.id
                          AND (
                              t.name LIKE ? ESCAPE '\\' COLLATE NOCASE
                              OR t.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE
                          )
                    )
                )
                """
            )
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT COUNT(*) AS cnt FROM entries e {where_sql}"

        with self._db.read() as conn:
            row = conn.execute(sql, params).fetchone()
            return int(row["cnt"]) if row else 0

    def list_by_date(self, entry_date: str) -> list[Entry]:
        """Return all entries written on a specific local YYYY-MM-DD date."""
        with self._db.read() as conn:
            rows = conn.execute(
                """
                SELECT e.*, wp.text AS prompt_text
                FROM entries e
                LEFT JOIN writing_prompts wp ON wp.id = e.prompt_id
                WHERE e.entry_date = ?
                ORDER BY e.created_at DESC, e.id DESC
                """,
                (entry_date,),
            ).fetchall()
            return self._hydrate_rows(conn, rows)

    def list_all(self, ascending: bool = True) -> list[Entry]:
        """Return every entry in the database (used by JSON/Markdown backup exports)."""
        order = "ASC" if ascending else "DESC"
        with self._db.read() as conn:
            rows = conn.execute(
                f"""
                SELECT e.*, wp.text AS prompt_text
                FROM entries e
                LEFT JOIN writing_prompts wp ON wp.id = e.prompt_id
                ORDER BY e.entry_date {order}, e.created_at {order}, e.id {order}
                """
            ).fetchall()
            return self._hydrate_rows(conn, rows)

    def get_month_stats(self, year: int, month: int) -> MonthStats:
        """Compute entry count, total words, and unique days written for one month."""
        # Inclusive YYYY-MM-DD range, e.g. ("2026-12-01", "2026-12-31").
        start_iso, end_iso = month_bounds(year, month)
        with self._db.read() as conn:
            # SQLite aggregates compute totals directly without loading full diary bodies.
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS entry_count,
                    COALESCE(SUM(word_count), 0) AS total_words,
                    COUNT(DISTINCT entry_date) AS days_written
                FROM entries
                WHERE entry_date BETWEEN ? AND ?
                """,
                (start_iso, end_iso),
            ).fetchone()
        return MonthStats(
            year=year,
            month=month,
            entry_count=int(row["entry_count"]) if row else 0,
            total_words=int(row["total_words"]) if row else 0,
            days_written=int(row["days_written"]) if row else 0,
        )

    def get_calendar_summaries(self, year: int, month: int) -> dict[str, CalendarDaySummary]:
        """Return `{iso_date: CalendarDaySummary}` for drawing dots on the Calendar grid."""
        start_iso, end_iso = month_bounds(year, month)
        with self._db.read() as conn:
            # Subquery picks the most recently added mood on days with multiple entries.
            rows = conn.execute(
                """
                SELECT
                    e.entry_date,
                    COUNT(*) AS entry_count,
                    (
                        SELECT e2.mood
                        FROM entries e2
                        WHERE e2.entry_date = e.entry_date AND e2.mood IS NOT NULL
                        ORDER BY e2.created_at DESC, e2.id DESC
                        LIMIT 1
                    ) AS primary_mood
                FROM entries e
                WHERE e.entry_date BETWEEN ? AND ?
                GROUP BY e.entry_date
                """,
                (start_iso, end_iso),
            ).fetchall()
        # Dictionary comprehension keys summaries by date string for O(1) lookup per cell.
        return {
            row["entry_date"]: CalendarDaySummary(
                entry_date=row["entry_date"],
                entry_count=int(row["entry_count"]),
                primary_mood=row["primary_mood"],
            )
            for row in rows
        }

    def get_totals(self) -> tuple[int, int]:
        """Return (entry_count, total_words)."""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(SUM(word_count), 0) AS words FROM entries"
            ).fetchone()
        return (int(row["cnt"]), int(row["words"])) if row else (0, 0)

    def exists_duplicate(self, entry_date: str, title: Optional[str], content: str, created_at: str) -> bool:
        """Check whether an identical entry already exists (prevents duplicates on backup merge)."""
        clean_title = title.strip() if title and title.strip() else None
        with self._db.read() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM entries
                WHERE entry_date = ?
                  AND COALESCE(title, '') = COALESCE(?, '')
                  AND content = ?
                  AND created_at = ?
                LIMIT 1
                """,
                (entry_date, clean_title, content, created_at),
            ).fetchone()
        return row is not None

    def _sync_tags(
        self,
        conn: sqlite3.Connection,
        entry_id: int,
        raw_tags: list[str],
        now_iso: str,
    ) -> None:
        """Replace an entry's tag associations and delete any tags no longer used."""
        # Start fresh by clearing previous links for this entry.
        conn.execute("DELETE FROM entry_tags WHERE entry_id = ?", (entry_id,))
        clean_tags = deduplicate_tags(raw_tags)
        for display in clean_tags:
            key, display_name = normalize_tag(display)
            if not key:
                continue
            # Create the tag only if its lowercase key doesn't already exist.
            conn.execute(
                """
                INSERT INTO tags (name, display_name, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(name) DO NOTHING
                """,
                (key, display_name, now_iso),
            )
            tag_row = conn.execute("SELECT id FROM tags WHERE name = ?", (key,)).fetchone()
            if tag_row:
                conn.execute(
                    "INSERT OR IGNORE INTO entry_tags (entry_id, tag_id) VALUES (?, ?)",
                    (entry_id, int(tag_row["id"])),
                )
        # Clean up orphaned tags so filter lists stay tidy.
        conn.execute(
            "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM entry_tags)"
        )

    def _hydrate_rows(self, conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[Entry]:
        """Batch-load tags for a list of entry rows (avoids N+1 SQL queries)."""
        if not rows:
            return []
        ids = [int(r["id"]) for r in rows]
        tags_map = self._fetch_tags_map(conn, ids)
        return [self._row_to_entry(r, tags_map.get(int(r["id"]), [])) for r in rows]

    @staticmethod
    def _fetch_tags_map(conn: sqlite3.Connection, entry_ids: list[int]) -> dict[int, list[str]]:
        """Fetch all tag display names for multiple entries in a single SQL query."""
        if not entry_ids:
            return {}
        # Build "?,?,?" matching the number of entry IDs safely (values still bound via params).
        placeholders = ",".join("?" for _ in entry_ids)
        rows = conn.execute(
            f"""
            SELECT et.entry_id, t.display_name
            FROM entry_tags et
            JOIN tags t ON t.id = et.tag_id
            WHERE et.entry_id IN ({placeholders})
            ORDER BY t.display_name COLLATE NOCASE ASC
            """,
            entry_ids,
        ).fetchall()
        # Group tag names into a dictionary keyed by `entry_id`.
        result: dict[int, list[str]] = {}
        for row in rows:
            # `setdefault` creates an empty list the first time an entry_id is seen.
            result.setdefault(int(row["entry_id"]), []).append(row["display_name"])
        return result

    @staticmethod
    def _row_to_entry(row: sqlite3.Row, tags: list[str]) -> Entry:
        """Convert a SQLite row + tag list into an `Entry` dataclass."""
        return Entry(
            id=int(row["id"]),
            entry_date=row["entry_date"],
            title=row["title"],
            content=row["content"],
            mood=row["mood"],
            word_count=int(row["word_count"]),
            is_favorite=bool(row["is_favorite"]),
            prompt_id=row["prompt_id"],
            prompt_text=row["prompt_text"] if "prompt_text" in row.keys() else None,
            tags=tags,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
