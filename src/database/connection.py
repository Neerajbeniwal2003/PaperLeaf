"""
MODULE OVERVIEW:
This file manages where Paperleaf's SQLite database file lives and how every part of the
app safely opens, reads, writes, backs up, and restores that database.

WHAT THIS FILE DOES:
1. Resolves a safe, persistent SQLite path on both Android (`FLET_APP_STORAGE_DATA`)
   and local desktop development (`.data/paperleaf.db`).
2. Wraps a single SQLite connection behind a re-entrant thread lock (`threading.RLock`)
   so Flet's callbacks never collide with SQLite thread-safety errors.
3. Configures WAL mode and foreign-key enforcement when the database opens.
4. Provides context managers (`transaction()` and `read()`) for atomic writes and safe reads.
5. Uses SQLite's official online backup API (`conn.backup`) for corruption-free snapshots.

IMPORTANT COMPONENTS:
- resolve_database_path: Picks the durable DB path on Android, desktop, or `:memory:` for tests.
- DatabaseManager: Owns the SQLite connection, lock, transaction helpers, and backup/restore.

CONNECTIONS:
- Depends on: Python standard library (`os`, `sqlite3`, `threading`, `contextlib`, `pathlib`).
- Used by: `src/main.py`, `migrations.py`, all 5 repositories, `SettingsService`,
  `BackupService`, and unit tests.
"""

from __future__ import annotations

import os
import sqlite3
import threading
# `@contextmanager` lets a generator function be used with Python's `with ...:` statement.
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional


# Name of the SQLite database file stored inside the app's persistent data directory.
DB_FILENAME = "paperleaf.db"


def resolve_database_path(custom_path: Optional[str | Path] = None) -> Path:
    """Resolve durable SQLite path across Android and desktop.

    On Android (and packaged Flet apps), ``FLET_APP_STORAGE_DATA`` points to
    the OS-approved persistent directory that survives restarts and upgrades.
    During local desktop development, fall back to ``.data/paperleaf.db`` inside
    the project root so the workspace stays tidy.
    """
    # Allow tests or backup merging to pass an explicit file path or ":memory:".
    if custom_path is not None:
        if str(custom_path) == ":memory:":
            return Path(":memory:")
        path = Path(custom_path)
        # Create parent directories if they don't exist yet (safe with `exist_ok=True`).
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    # On Android, Flet sets this environment variable to the app's private persistent folder.
    # Never store SQLite inside `assets/` or temp folders, which are read-only or wiped.
    storage_dir = os.environ.get("FLET_APP_STORAGE_DATA")
    if storage_dir:
        target = Path(storage_dir)
        target.mkdir(parents=True, exist_ok=True)
        return target / DB_FILENAME

    # Desktop development fallback: keep the DB in `.data/paperleaf.db` (ignored by Git).
    local_dir = Path.cwd() / ".data"
    local_dir.mkdir(parents=True, exist_ok=True)
    return local_dir / DB_FILENAME


class DatabaseManager:
    """Owns a single serialized SQLite connection guarded by an RLock.

    This avoids ``ProgrammingError`` across Flet UI callbacks while supporting
    WAL mode, foreign keys, and safe online backups via ``sqlite3.backup()``.
    """

    # `__init__` is the constructor that runs when you create `DatabaseManager(...)`.
    # `self` refers to the specific `DatabaseManager` object being created.
    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        # Track whether this is a temporary in-memory DB (used by pytest unit tests).
        self._is_memory = str(db_path) == ":memory:"
        # Resolve and remember the exact file path (`Path`) on disk.
        self.db_path: Path = resolve_database_path(db_path)
        # `RLock` (re-entrant lock) guarantees only one thread uses `self._conn` at a time,
        # while still letting the same thread re-enter nested helper calls safely.
        self._lock = threading.RLock()
        # Open and configure the underlying SQLite connection immediately.
        self._conn = self._open_connection()

    def _open_connection(self) -> sqlite3.Connection:
        # Choose ":memory:" for tests or the full string path for a disk-backed file.
        target = ":memory:" if self._is_memory else str(self.db_path)
        conn = sqlite3.connect(
            target,
            # Disable SQLite's default same-thread restriction because our `self._lock`
            # explicitly coordinates safe access across Flet worker threads.
            check_same_thread=False,
            # Wait up to 10 seconds before raising "database is locked".
            timeout=10.0,
        )
        # `sqlite3.Row` lets us read columns by name (e.g. `row["title"]`) instead of index.
        conn.row_factory = sqlite3.Row
        # Turn on foreign-key constraints so `ON DELETE CASCADE` and `SET NULL` actually work.
        conn.execute("PRAGMA foreign_keys = ON;")
        # Additional SQLite-level busy wait of 5000 ms (5 seconds).
        conn.execute("PRAGMA busy_timeout = 5000;")
        # Disk-only durability & performance pragmas (WAL is not supported for `:memory:`).
        if not self._is_memory:
            # Write-Ahead Logging improves concurrency and crash safety.
            conn.execute("PRAGMA journal_mode = WAL;")
            # `NORMAL` sync is safe with WAL while avoiding unnecessary flash wear on Android.
            conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    # Context manager used as: `with self._db.transaction() as conn:`
    # Automatically commits on success or rolls back all partial changes if an error occurs.
    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Execute a block inside an atomic SQLite transaction."""
        with self._lock:
            try:
                # Hand the connection object to the code inside the `with` block.
                yield self._conn
                # Save all changes permanently if no exception was raised.
                self._conn.commit()
            except Exception:
                # Undo partial writes so the database is never left half-updated.
                self._conn.rollback()
                # Re-raise the original error so callers know the write failed.
                raise

    # Context manager used for SELECT queries to serialize reads safely with the same lock.
    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """Acquire lock for safe read access."""
        with self._lock:
            yield self._conn

    def backup_to(self, destination_path: str | Path) -> Path:
        """Create a consistent snapshot using SQLite's online backup API."""
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            # Open a separate destination SQLite file and copy pages safely via SQLite itself
            # (safer than `shutil.copy` when WAL mode is active).
            dest_conn = sqlite3.connect(str(dest))
            try:
                self._conn.backup(dest_conn)
            finally:
                # `finally` guarantees the destination handle is closed even on error.
                dest_conn.close()
        return dest

    def restore_from(self, source_path: str | Path) -> None:
        """Restore database contents from a validated SQLite snapshot file."""
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"Backup file not found: {src}")
        with self._lock:
            # Copy pages from the backup database into our live connection atomically.
            src_conn = sqlite3.connect(str(src))
            try:
                src_conn.backup(self._conn)
            finally:
                src_conn.close()
            # Re-ensure foreign keys stay active after restoring schema/data.
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.commit()

    def db_size_bytes(self) -> int:
        """Return approximate on-disk size including WAL/SHM if present."""
        if self._is_memory:
            return 0
        total = 0
        # Sum main `.db` plus SQLite's WAL journal and shared-memory sidecar files if present.
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{self.db_path}{suffix}")
            if p.exists():
                try:
                    total += p.stat().st_size
                except OSError:
                    # Ignore transient filesystem errors while estimating display size.
                    pass
        return total

    def close(self) -> None:
        """Close the SQLite connection cleanly when shutting down."""
        with self._lock:
            self._conn.close()
