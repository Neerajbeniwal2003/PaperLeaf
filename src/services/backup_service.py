"""
MODULE OVERVIEW:
This file handles all offline backup export and import features for Paperleaf.

WHAT THIS FILE DOES:
1. Exports entries as portable `.json`, safe online SQLite `.db` snapshots, or readable `.md`.
2. Exports a single diary entry as a clean Markdown file from the Editor menu.
3. Inspects and validates `.json` or `.db` backup files before restoring.
4. Imports backups using either `merge` (skip duplicates) or `replace` (wipe first) mode.

IMPORTANT COMPONENTS:
- BackupImportPreview: Read-only summary shown to the user before confirming an import.
- BackupService: Orchestrates export, validation, merge, and replace logic.

CONNECTIONS:
- Depends on: `DatabaseManager`, `run_migrations`, `EntryRepository`, `models`, `utils`.
- Used by: `EditorView` (single-entry Markdown export), `SettingsView` (all backups), and tests.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from database.connection import DatabaseManager
from database.migrations import run_migrations
from database.repositories import EntryRepository
from models.entry import Entry
from models.mood import VALID_MOOD_KEYS, get_mood
from utils.dates import format_full_date, today_iso, utc_now_iso
from utils.text import count_words, deduplicate_tags


# Recorded inside exported JSON files so future versions can handle format upgrades.
BACKUP_SCHEMA_VERSION = 1


# Returned by `inspect_backup()` so Settings can show "Found N entries" before importing.
@dataclass(frozen=True)
class BackupImportPreview:
    source_path: Path
    file_kind: str        # "json" | "sqlite"
    entry_count: int
    exported_at: str = ""


class BackupService:
    def __init__(self, db: DatabaseManager, entry_repo: EntryRepository) -> None:
        self._db = db
        self._entries = entry_repo

    # --- Exports ---
    def export_json(self, destination: str | Path) -> tuple[Path, int]:
        """Write every entry, mood, tag, and timestamp to a UTF-8 JSON backup file."""
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Export oldest-to-newest so reading the JSON file feels chronological.
        entries = self._entries.list_all(ascending=True)
        payload = {
            "app": "Paperleaf",
            "schema_version": BACKUP_SCHEMA_VERSION,
            "exported_at": utc_now_iso(),
            "entry_count": len(entries),
            # List comprehension converts each `Entry` object into a plain JSON-serializable dict.
            "entries": [
                {
                    "entry_date": e.entry_date,
                    "title": e.title,
                    "content": e.content,
                    "mood": e.mood,
                    "word_count": e.word_count,
                    "is_favorite": e.is_favorite,
                    "tags": e.tags,
                    "created_at": e.created_at,
                    "updated_at": e.updated_at,
                }
                for e in entries
            ],
        }
        # `ensure_ascii=False` preserves Unicode characters and emojis nicely as readable UTF-8.
        dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return dest, len(entries)

    def export_sqlite_snapshot(self, destination: str | Path) -> Path:
        """Create a consistent SQLite snapshot using SQLite's online backup API."""
        return self._db.backup_to(destination)

    def export_markdown(self, destination: str | Path) -> tuple[Path, int]:
        """Render the entire journal as a human-readable Markdown document."""
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        entries = self._entries.list_all(ascending=True)
        lines: list[str] = [
            "# Paperleaf Journal",
            "",
            f"*Exported {format_full_date(today_iso())} · {len(entries)} entries*",
            "",
            "---",
            "",
        ]
        for entry in entries:
            heading = entry.title.strip() if entry.title and entry.title.strip() else "Untitled entry"
            lines.append(f"## {format_full_date(entry.entry_date)} — {heading}")
            meta_parts: list[str] = []
            if entry.mood:
                mood_opt = get_mood(entry.mood)
                if mood_opt:
                    meta_parts.append(f"Mood: {mood_opt.label}")
            if entry.is_favorite:
                meta_parts.append("Favorite")
            if entry.tags:
                meta_parts.append("Tags: " + ", ".join(f"#{t}" for t in entry.tags))
            meta_parts.append(f"{entry.word_count} words")
            lines.append(f"*{' · '.join(meta_parts)}*")
            lines.append("")
            lines.append(entry.content.strip())
            lines.append("")
            lines.append("---")
            lines.append("")

        dest.write_text("\n".join(lines), encoding="utf-8")
        return dest, len(entries)

    def export_single_entry_markdown(self, entry: Entry, destination: str | Path) -> Path:
        """Export just one diary page to Markdown."""
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        heading = entry.title.strip() if entry.title and entry.title.strip() else "Untitled entry"
        meta: list[str] = [format_full_date(entry.entry_date)]
        if entry.mood:
            mood_opt = get_mood(entry.mood)
            if mood_opt:
                meta.append(f"Mood: {mood_opt.label}")
        if entry.tags:
            meta.append(" ".join(f"#{t}" for t in entry.tags))
        body = f"# {heading}\n\n*{' · '.join(meta)}*\n\n{entry.content.strip()}\n"
        dest.write_text(body, encoding="utf-8")
        return dest

    # --- Imports ---
    def inspect_backup(self, source: str | Path) -> BackupImportPreview:
        """Validate a user-chosen `.json` or `.db` file and return a preview summary."""
        path = Path(source)
        if not path.exists():
            raise ValueError("Selected backup file could not be found.")

        suffix = path.suffix.lower()
        if suffix == ".json":
            data = self._read_json_payload(path)
            return BackupImportPreview(
                source_path=path,
                file_kind="json",
                entry_count=len(data["entries"]),
                exported_at=str(data.get("exported_at", "")),
            )
        if suffix in (".db", ".sqlite", ".sqlite3"):
            count = self._validate_sqlite_backup(path)
            return BackupImportPreview(
                source_path=path,
                file_kind="sqlite",
                entry_count=count,
            )
        raise ValueError("Choose a Paperleaf .json or .db backup file.")

    def import_backup(self, preview: BackupImportPreview, mode: str = "merge") -> int:
        """Restore entries from a validated backup in `merge` or `replace` mode."""
        if mode not in ("merge", "replace"):
            raise ValueError("Import mode must be 'merge' or 'replace'.")

        # Handle SQLite snapshot restores.
        if preview.file_kind == "sqlite":
            if mode == "replace":
                # Replace the entire live DB from the snapshot, then ensure latest migrations ran.
                self._db.restore_from(preview.source_path)
                run_migrations(self._db)
                total, _ = self._entries.get_totals()
                return total
            return self._merge_from_sqlite(preview.source_path)

        # Handle JSON backup restores.
        data = self._read_json_payload(preview.source_path)
        entries_raw: list[dict[str, Any]] = data["entries"]
        if mode == "replace":
            self._entries.delete_all()

        imported = 0
        for raw in entries_raw:
            content = str(raw.get("content", "")).strip()
            if not content:
                continue
            # Slice to first 10 chars to enforce YYYY-MM-DD format defensively.
            entry_date = str(raw.get("entry_date") or today_iso())[:10]
            title_val = raw.get("title")
            title = str(title_val).strip() if title_val else None
            created_at = str(raw.get("created_at") or utc_now_iso())
            updated_at = str(raw.get("updated_at") or created_at)
            mood_val = raw.get("mood")
            mood = str(mood_val) if mood_val in VALID_MOOD_KEYS else None
            tags_raw = raw.get("tags") or []
            tags = deduplicate_tags([str(t) for t in tags_raw if str(t).strip()])

            # Skip exact duplicates when merging so repeated imports are safe.
            if mode == "merge" and self._entries.exists_duplicate(entry_date, title, content, created_at):
                continue

            entry = Entry(
                entry_date=entry_date,
                title=title,
                content=content,
                mood=mood,
                # Always recompute word count using Paperleaf's shared helper rather than trusting JSON.
                word_count=count_words(content),
                is_favorite=bool(raw.get("is_favorite", False)),
                tags=tags,
                created_at=created_at,
                updated_at=updated_at,
            )
            self._entries.create(entry)
            imported += 1
        return imported

    def _merge_from_sqlite(self, source_path: Path) -> int:
        """Open a backup `.db` temporarily, copy non-duplicate entries into the live DB."""
        temp_db = DatabaseManager(source_path)
        try:
            temp_repo = EntryRepository(temp_db)
            other_entries = temp_repo.list_all(ascending=True)
        finally:
            # Always close the temporary handle so the OS releases the file lock.
            temp_db.close()

        imported = 0
        for entry in other_entries:
            if self._entries.exists_duplicate(entry.entry_date, entry.title, entry.content, entry.created_at):
                continue
            # Clear IDs so SQLite assigns fresh primary keys in the destination DB.
            entry.id = None
            entry.prompt_id = None
            self._entries.create(entry)
            imported += 1
        return imported

    # `@staticmethod` means these helpers don't need `self` (no access to instance state).
    @staticmethod
    def _read_json_payload(path: Path) -> dict[str, Any]:
        """Load and validate a Paperleaf JSON backup file."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            # `from exc` chains the original technical cause for debugging while showing a friendly message.
            raise ValueError("This JSON file could not be read as a valid backup.") from exc
        if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
            raise ValueError("This JSON file does not match the Paperleaf backup format.")
        return data

    @staticmethod
    def _validate_sqlite_backup(path: Path) -> int:
        """Verify a `.db` file is valid SQLite containing an `entries` table and count its rows."""
        try:
            conn = sqlite3.connect(str(path))
            try:
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "entries" not in tables:
                    raise ValueError("This database does not contain a Paperleaf entries table.")
                row = conn.execute("SELECT COUNT(*) FROM entries").fetchone()
                return int(row[0]) if row else 0
            finally:
                conn.close()
        except sqlite3.Error as exc:
            raise ValueError("The selected file is not a valid SQLite database.") from exc
