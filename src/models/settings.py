"""
MODULE OVERVIEW:
This file defines typed data models for user preferences (`AppSettings`) and local
database storage summaries (`StorageStats`).

WHAT THIS FILE DOES:
1. Maps text-size setting names ("compact", "normal", "large") to numeric font multipliers.
2. Defines `AppSettings` with safe default values for every user preference.
3. Defines `StorageStats` to show entry count, tag count, word count, and human-readable DB size.

IMPORTANT COMPONENTS:
- TEXT_SCALE_MULTIPLIERS: Lookup dictionary converting choice keys into scale floats.
- AppSettings: Typed representation of keys stored in SQLite `app_settings`.
- StorageStats: Read-only storage summary with `formatted_size` helper property.

CONNECTIONS:
- Depends on: Python standard library (`dataclasses`).
- Used by: `SettingsService`, `AppState`, `EditorView`, `HistoryView`, `CalendarView`,
  `SettingsView`, and `LockView`.
"""

from dataclasses import dataclass


# Multipliers applied to base body font sizes (e.g. 16.0 * 1.15 = 18.4 sp for "large").
TEXT_SCALE_MULTIPLIERS: dict[str, float] = {
    "compact": 0.90,
    "normal": 1.00,
    "large": 1.15,
}


# Stores all preferences loaded from the `app_settings` table as strongly typed attributes.
@dataclass
class AppSettings:
    # Optional name shown in the Home screen greeting ("Good afternoon, Neeraj").
    display_name: str = ""
    # First column displayed in the Calendar grid: "monday" or "sunday".
    week_start: str = "monday"       # "monday" | "sunday"
    # Default chronological order in History: "newest" or "oldest".
    default_sort: str = "newest"     # "newest" | "oldest"
    # Body font scale choice: "compact", "normal", or "large".
    text_scale: str = "normal"       # "compact" | "normal" | "large"
    # Editor body typeface choice: "sans" (DM Sans) or "serif" (Lora).
    editor_font: str = "sans"        # "sans" | "serif"
    # Whether the offline PIN passcode gate is enabled on launch.
    pin_enabled: bool = False
    # Hex-encoded PBKDF2-HMAC-SHA256 hash of the user's PIN (never plaintext!).
    pin_hash: str = ""
    # Random per-PIN salt encoded as hex so identical PINs produce different hashes.
    pin_salt: str = ""

    # Returns the numeric font multiplier, defaulting safely to 1.0 if an unknown value exists.
    @property
    def font_scale_factor(self) -> float:
        return TEXT_SCALE_MULTIPLIERS.get(self.text_scale, 1.0)


# Read-only snapshot of local database usage displayed under Settings → Data & Backups.
@dataclass(frozen=True)
class StorageStats:
    entry_count: int
    tag_count: int
    total_words: int
    db_size_bytes: int
    db_path: str

    # Converts raw byte counts into readable units (B, KB, or MB).
    @property
    def formatted_size(self) -> str:
        # Less than 1 KB: show exact bytes.
        if self.db_size_bytes < 1024:
            return f"{self.db_size_bytes} B"
        # Less than 1 MB: show kilobytes with 1 decimal place.
        if self.db_size_bytes < 1024 * 1024:
            return f"{self.db_size_bytes / 1024:.1f} KB"
        # 1 MB or larger: show megabytes with 2 decimal places.
        return f"{self.db_size_bytes / (1024 * 1024):.2f} MB"
