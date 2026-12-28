"""Repository for diary entry CRUD, search, filtering, stats, and calendar."""

from __future__ import annotations

import sqlite3
from typing import Optional

from database.connection import DatabaseManager
from models.entry import CalendarDaySummary, Entry, EntryFilter, MonthStats
from utils.dates import month_bounds, utc_now_iso
from utils.text import deduplicate_tags, normalize_tag


class EntryRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def create(self, entry: Entry) -> Entry:
        now = utc_now_iso()
        entry.created_at = entry.created_at or now
        entry.updated_at = entry.updated_at or now
        clean_title = entry.title.strip() if entry.title and entry.title.strip() else None

        with self._db.transaction() as conn:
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
                    1 if entry.is_favorite else 0,
                    entry.prompt_id,
                    entry.created_at,
                    entry.updated_at,
                ),
            )
            entry_id = int(cur.lastrowid)
            self._sync_tags(conn, entry_id, entry.tags, now)
        return self.get_by_id(entry_id)  # type: ignore[return-value]

    def update(self, entry: Entry) -> Entry:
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
            self._sync_tags(conn, entry.id, entry.tags, now)
        return self.get_by_id(entry.id)  # type: ignore[return-value]

    def set_favorite(self, entry_id: int, is_favorite: bool) -> None:
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE entries SET is_favorite = ?, updated_at = ? WHERE id = ?",
                (1 if is_favorite else 0, utc_now_iso(), entry_id),
            )

    def delete(self, entry_id: int) -> None:
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
            conn.execute(
                "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM entry_tags)"
            )

    def delete_all(self) -> None:
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM entry_tags")
            conn.execute("DELETE FROM entries")
            conn.execute("DELETE FROM tags")
            conn.execute("DELETE FROM active_draft")

    def get_by_id(self, entry_id: int) -> Optional[Entry]:
        with self._db.read() as conn:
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
            tags = self._fetch_tags_map(conn, [entry_id]).get(entry_id, [])
            return self._row_to_entry(row, tags)

    def list_recent(self, limit: int = 3) -> list[Entry]:
        with self._db.read() as conn:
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
        start_iso, end_iso = month_bounds(year, month)
        with self._db.read() as conn:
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
        start_iso, end_iso = month_bounds(year, month)
        with self._db.read() as conn:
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
        conn.execute("DELETE FROM entry_tags WHERE entry_id = ?", (entry_id,))
        clean_tags = deduplicate_tags(raw_tags)
        for display in clean_tags:
            key, display_name = normalize_tag(display)
            if not key:
                continue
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
        # Clean up orphaned tags so filter lists stay tidy
        conn.execute(
            "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM entry_tags)"
        )

    def _hydrate_rows(self, conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[Entry]:
        if not rows:
            return []
        ids = [int(r["id"]) for r in rows]
        tags_map = self._fetch_tags_map(conn, ids)
        return [self._row_to_entry(r, tags_map.get(int(r["id"]), [])) for r in rows]

    @staticmethod
    def _fetch_tags_map(conn: sqlite3.Connection, entry_ids: list[int]) -> dict[int, list[str]]:
        if not entry_ids:
            return {}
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
        result: dict[int, list[str]] = {}
        for row in rows:
            result.setdefault(int(row["entry_id"]), []).append(row["display_name"])
        return result

    @staticmethod
    def _row_to_entry(row: sqlite3.Row, tags: list[str]) -> Entry:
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
