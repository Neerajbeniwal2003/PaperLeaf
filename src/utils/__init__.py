"""
MODULE OVERVIEW:
This file marks `src/utils/` as a Python package containing pure helper functions.

WHAT THIS FILE DOES:
1. Allows other modules to import date and text utilities via `from utils.dates import ...`
   and `from utils.text import ...`.

IMPORTANT COMPONENTS:
- Sibling modules: `dates.py` (calendar & greeting helpers) and `text.py` (word count,
  snippet preview, and tag normalization helpers).

CONNECTIONS:
- Used by: Migrations, repositories, services, router, UI components, UI views, and tests.
"""
