"""
MODULE OVERVIEW:
This file provides all date, timestamp, greeting, and calendar-grid helper functions
used across Paperleaf.

WHAT THIS FILE DOES:
1. Generates UTC ISO-8601 timestamps for database audit fields (`created_at`, `updated_at`).
2. Generates and formats local `YYYY-MM-DD` calendar dates for Home, Editor, History, and Calendar.
3. Builds time-of-day greetings for the Home screen.
4. Computes month boundaries, month shifting, weekday headers, and 2D calendar grids.

IMPORTANT COMPONENTS:
- utc_now_iso / today_iso / parse_iso_date: Core date creation and safe parsing.
- greeting_for_hour: Produces calm time-aware greetings.
- format_full_date / format_date_chip / format_month_year / format_month_header: UI formatting.
- build_month_grid / shift_month / month_bounds / weekday_labels: Calendar math.

CONNECTIONS:
- Depends on: Python standard library (`calendar`, `datetime`, `typing`).
- Used by: `migrations.py`, repositories, `EntryService`, `BackupService`, `AppRouter`,
  `HomeView`, `EditorView`, `HistoryView`, `CalendarView`, `SettingsView`, and tests.
"""

# Enables postponed evaluation of type hints (so annotations like `str | None` work cleanly).
from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from typing import Optional


def utc_now_iso() -> str:
    """Return current UTC timestamp as ISO-8601 string."""
    # `timespec="seconds"` omits fractional microseconds for clean, compact strings.
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_iso() -> str:
    """Return today's local date as YYYY-MM-DD."""
    # Local date ensures entries written late at night belong to the user's actual calendar day.
    return date.today().isoformat()


def parse_iso_date(value: str) -> date:
    """Parse YYYY-MM-DD safely, falling back to today if invalid."""
    try:
        # `date.fromisoformat("2026-12-28")` returns a `datetime.date` object.
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        # Prevent crashes if a corrupted/empty date string is ever passed in.
        return date.today()


def extract_calendar_date(value: date | datetime) -> date:
    """Extract the user's intended local calendar date from a Flet DatePicker value.

    Why this exists:
    Flet 1.2.2 serializes Flutter's picked local midnight `DateTime` to UTC over
    MsgPack (e.g. picking Dec 29 in IST UTC+05:30 arrives in Python as
    `2026-12-28T18:30:00+00:00`). Calling `.date()` directly on that UTC-aware
    datetime shifts the date back by one day!

    Converting timezone-aware datetimes back to the device's local timezone with
    `.astimezone()` before taking `.date()` recovers the exact calendar day in
    every timezone (positive, negative, or UTC) without any +/- 1 day hacks.
    Date-only values and naive datetimes are returned as-is.
    """
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone().date()
        return value.date()
    return value


def greeting_for_hour(hour: Optional[int] = None, display_name: str = "") -> str:
    """Return a gentle time-aware greeting."""
    # Allow passing an explicit `hour` so unit tests can verify every branch reliably.
    current_hour = datetime.now().hour if hour is None else hour
    if current_hour < 12:
        base = "Good morning"
    elif current_hour < 17:
        base = "Good afternoon"
    elif current_hour < 21:
        base = "Good evening"
    else:
        base = "Quiet night"
    # Trim spaces around the optional user name before appending it.
    cleaned = display_name.strip()
    return f"{base}, {cleaned}" if cleaned else base


def format_full_date(iso_date: str) -> str:
    """Format '2026-12-28' -> 'Monday, 28 December'."""
    d = parse_iso_date(iso_date)
    # Using `d.day` avoids a leading zero on single-digit days ("5 December", not "05 December").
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
    # `monthrange(year, month)` returns `(first_weekday, number_of_days_in_month)`.
    last_day = calendar.monthrange(year, month)[1]
    return (
        date(year, month, 1).isoformat(),
        date(year, month, last_day).isoformat(),
    )


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """Shift (year, month) by delta months."""
    # Convert (year, month) to a zero-based month index, add `delta`, then convert back.
    # This handles year rollovers cleanly (e.g. Dec 2026 + 1 -> Jan 2027).
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def build_month_grid(year: int, month: int, week_start: str = "monday") -> list[list[Optional[date]]]:
    """Return a 2D list of weeks (dates or None for padding cells)."""
    # Choose whether each week row begins on Sunday or Monday.
    first_weekday = calendar.SUNDAY if week_start == "sunday" else calendar.MONDAY
    cal = calendar.Calendar(firstweekday=first_weekday)
    weeks: list[list[Optional[date]]] = []
    # `monthdatescalendar` includes overflow days from adjacent months; replace those with `None`
    # so CalendarView leaves empty spacer cells outside the active month.
    for week in cal.monthdatescalendar(year, month):
        weeks.append([d if d.month == month else None for d in week])
    return weeks


def weekday_labels(week_start: str = "monday") -> list[str]:
    """Return single-letter weekday headers honoring start-of-week."""
    if week_start == "sunday":
        return ["S", "M", "T", "W", "T", "F", "S"]
    return ["M", "T", "W", "T", "F", "S", "S"]
