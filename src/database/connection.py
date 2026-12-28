"""Thread-safe SQLite connection manager with Android-safe path resolution."""

from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional


DB_FILENAME = "paperleaf.db"


def resolve_database_path(custom_path: Optional[str | Path] = None) -> Path:
    """Resolve durable SQLite path across Android and desktop.

    On Android (and packaged Flet apps), ``FLET_APP_STORAGE_DATA`` points to
    the OS-approved persistent directory that survives restarts and upgrades.
    During local desktop development, fall back to ``.data/paperleaf.db`` inside
    the project root so the workspace stays tidy.
    """
    if custom_path is not None:
        if str(custom_path) == ":memory:":
            return Path(":memory:")
        path = Path(custom_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    storage_dir = os.environ.get("FLET_APP_STORAGE_DATA")
    if storage_dir:
        target = Path(storage_dir)
        target.mkdir(parents=True, exist_ok=True)
        return target / DB_FILENAME

    # Desktop development fallback
    local_dir = Path.cwd() / ".data"
    local_dir.mkdir(parents=True, exist_ok=True)
    return local_dir / DB_FILENAME


class DatabaseManager:
    """Owns a single serialized SQLite connection guarded by an RLock.

    This avoids ``ProgrammingError`` across Flet UI callbacks while supporting
    WAL mode, foreign keys, and safe online backups via ``sqlite3.backup()``.
    """

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self._is_memory = str(db_path) == ":memory:"
        self.db_path: Path = resolve_database_path(db_path)
        self._lock = threading.RLock()
        self._conn = self._open_connection()

    def _open_connection(self) -> sqlite3.Connection:
        target = ":memory:" if self._is_memory else str(self.db_path)
        conn = sqlite3.connect(
            target,
            check_same_thread=False,
            timeout=10.0,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        if not self._is_memory:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Execute a block inside an atomic SQLite transaction."""
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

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
            dest_conn = sqlite3.connect(str(dest))
            try:
                self._conn.backup(dest_conn)
            finally:
                dest_conn.close()
        return dest

    def restore_from(self, source_path: str | Path) -> None:
        """Restore database contents from a validated SQLite snapshot file."""
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"Backup file not found: {src}")
        with self._lock:
            src_conn = sqlite3.connect(str(src))
            try:
                src_conn.backup(self._conn)
            finally:
                src_conn.close()
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.commit()

    def db_size_bytes(self) -> int:
        """Return approximate on-disk size including WAL/SHM if present."""
        if self._is_memory:
            return 0
        total = 0
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{self.db_path}{suffix}")
            if p.exists():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
        return total

    def close(self) -> None:
        with self._lock:
            self._conn.close()
