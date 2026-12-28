"""Tag domain model."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Tag:
    id: Optional[int]
    name: str
    display_name: str
    created_at: str = ""
    entry_count: int = 0
