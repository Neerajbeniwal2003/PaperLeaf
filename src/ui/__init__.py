"""
MODULE OVERVIEW:
This file marks `src/ui/` as a Python package containing Paperleaf's visual design
system, router, reusable components, and screen views.

WHAT THIS FILE DOES:
1. Groups all Flet-dependent code inside `src/ui/` so models, database, and services
   remain 100% independent of the UI framework.

IMPORTANT COMPONENTS:
- `theme.py`: Colors, fonts, spacing, shadows, Material 3 theme, and toast helper.
- `router.py`: Tab navigation, full-focus editor stack, lock screen, and Android Back handling.
- `components/`: Reusable cards, buttons, chips, empty states, dialogs, and bottom sheets.
- `views/`: The 5 main screens plus the optional PIN lock screen.

CONNECTIONS:
- Used by: `src/main.py` and UI test suites.
"""
