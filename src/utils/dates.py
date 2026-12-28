"""Local date/time helpers for consistent calendar grouping."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from typing import Optional


def utc_now_iso() -> str:
    """Return current UTC timestamp as ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_iso() -> str:
    """Return today's local date as YYYY-MM-DD."""
    return date.today().isoformat()


def parse_iso_date(value: str) -> date:
    """Parse YYYY-MM-DD safely, falling back to today if invalid."""
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return date.today()


def greeting_for_hour(hour: Optional[int] = None, display_name: str = "") -> str:
    """Return a gentle time-aware greeting."""
    current_hour = datetime.now().hour if hour is None else hour
    if current_hour < 12:
        base = "Good morning"
    elif current_hour < 17:
        base = "Good afternoon"
    elif current_hour < 21:
        base = "Good evening"
    else:
        base = "Quiet night"
    cleaned = display_name.strip()
    return f"{base}, {cleaned}" if cleaned else base


def format_full_date(iso_date: str) -> str:
    """Format '2026-12-28' -> 'Monday, 28 December'."""
    d = parse_iso_date(iso_date)
    return f"{d.strftime('%A')}, {d.day} {d.strftime('%B')}"


def format_date_chip(iso_date: str) -> str:
    """Format '2026-12-28' -> 'Mon, 28 Dec 2026'."""
    d = parse_iso_date(iso_date)
    return f"{d.strftime('%a')}, {d.day} {d.strftime('%b %Y')}"


def format_month_year(year: int, month: int) -> str:
    """Format (2026, 12) -> 'December 2026'."""
    return f"{calendar.month_name[month]} {year}"


def format_month_header(iso_date: str) -> str:
    """Format '2026-12-28' -> 'DECEMBER 2026'."""
    d = parse_iso_date(iso_date)
    return f"{d.strftime('%B').upper()} {d.year}"


def weekday_short(iso_date: str) -> str:
    """Format '2026-12-28' -> 'MON'."""
    return parse_iso_date(iso_date).strftime("%a").upper()


def day_number(iso_date: str) -> str:
    """Format '2026-12-28' -> '28'."""
    return str(parse_iso_date(iso_date).day)


def month_bounds(year: int, month: int) -> tuple[str, str]:
    """Return inclusive (start_iso, end_iso) for a calendar month."""
    last_day = calendar.monthrange(year, month)[1]
    return (
        date(year, month, 1).isoformat(),
        date(year, month, last_day).isoformat(),
    )


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """Shift (year, month) by delta months."""
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def build_month_grid(year: int, month: int, week_start: str = "monday") -> list[list[Optional[date]]]:
    """Return a 2D list of weeks (dates or None for padding cells)."""
    first_weekday = calendar.SUNDAY if week_start == "sunday" else calendar.MONDAY
    cal = calendar.Calendar(firstweekday=first_weekday)
    weeks: list[list[Optional[date]]] = []
    for week in cal.monthdatescalendar(year, month):
        weeks.append([d if d.month == month else None for d in week])
    return weeks


def weekday_labels(week_start: str = "monday") -> list[str]:
    """Return single-letter weekday headers honoring start-of-week."""
    if week_start == "sunday":
        return ["S", "M", "T", "W", "T", "F", "S"]
    return ["M", "T", "W", "T", "F", "S", "S"]
