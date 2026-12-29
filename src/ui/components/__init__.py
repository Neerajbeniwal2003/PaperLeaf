"""
MODULE OVERVIEW:
This file marks `src/ui/components/` as a Python package of reusable UI building blocks.

WHAT THIS FILE DOES:
1. Groups shared Flet widgets (`buttons`, `cards`, `chips`, `dialogs`, `empty_state`)
   so all 5 screens share a single visual language without duplicating styling code.

IMPORTANT COMPONENTS:
- `buttons.py`: Primary, secondary, and destructive buttons.
- `cards.py`: Warm ivory card container, entry preview card, stat pill, prompt card, section header.
- `chips.py`: Mood pills, removable tag badges, and selectable filter chips.
- `dialogs.py`: Confirmation dialog, mood picker bottom sheet, and tag picker bottom sheet.
- `empty_state.py`: Centered empty-state layout with icon, heading, subtitle, and optional CTA.

CONNECTIONS:
- Used by: `AppRouter` and views inside `src/ui/views/`.
"""
