"""Typed application settings and storage statistics."""

from dataclasses import dataclass


TEXT_SCALE_MULTIPLIERS: dict[str, float] = {
    "compact": 0.90,
    "normal": 1.00,
    "large": 1.15,
}


@dataclass
class AppSettings:
    display_name: str = ""
    week_start: str = "monday"       # "monday" | "sunday"
    default_sort: str = "newest"     # "newest" | "oldest"
    text_scale: str = "normal"       # "compact" | "normal" | "large"
    editor_font: str = "sans"        # "sans" | "serif"
    pin_enabled: bool = False
    pin_hash: str = ""
    pin_salt: str = ""

    @property
    def font_scale_factor(self) -> float:
        return TEXT_SCALE_MULTIPLIERS.get(self.text_scale, 1.0)


@dataclass(frozen=True)
class StorageStats:
    entry_count: int
    tag_count: int
    total_words: int
    db_size_bytes: int
    db_path: str

    @property
    def formatted_size(self) -> str:
        if self.db_size_bytes < 1024:
            return f"{self.db_size_bytes} B"
        if self.db_size_bytes < 1024 * 1024:
            return f"{self.db_size_bytes / 1024:.1f} KB"
        return f"{self.db_size_bytes / (1024 * 1024):.2f} MB"
