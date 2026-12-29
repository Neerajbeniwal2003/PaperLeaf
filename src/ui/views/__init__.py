"""
MODULE OVERVIEW:
This file marks `src/ui/views/` as a Python package containing Paperleaf's 6 screens.

WHAT THIS FILE DOES:
1. Groups all screen classes (`HomeView`, `EditorView`, `HistoryView`, `CalendarView`,
   `SettingsView`, and `LockView`).

IMPORTANT COMPONENTS:
- `home_view.py`: Daily landing screen with prompt, stats, draft recovery, and recent entries.
- `editor_view.py`: Distraction-free writing and reading sanctuary.
- `history_view.py`: Searchable, filterable, paginated chronological entry timeline.
- `calendar_view.py`: Interactive month grid showing entry mood dots and per-day entries.
- `settings_view.py`: Preferences, offline PIN lock management, backup/restore, and wipe.
- `lock_view.py`: Optional offline passcode gate shown before the main app loads.

CONNECTIONS:
- Used by: `AppRouter` (`src/ui/router.py`) and UI tests.
"""
