# Paperleaf

**Paperleaf** (`v1.0.0`) is a calm, private, offline-first personal diary application for Android with a **Warm & Cozy** paper-inspired design and emerald-and-gold journal branding.

Everything you write stays locally on your device in SQLite — no cloud accounts, no analytics, and no remote font fetches.

## Features in v1.0.0

- **Home** — Time-aware serif greeting, draft recovery banner (*Resume draft* / *Resume unsaved edits* with word count), shuffleable offline daily writing prompts (30 curated prompts), calm monthly summary (entries, words, days written), and recent entries.
- **Diary Writing Editor** — Distraction-free full-screen view (no bottom navigation bar), Reading/Editing mode toggle, editable date picker, 7 warm mood presets, custom tags, favorite toggle, live word count, debounced auto-draft persistence (plus flush on app pause/close), confirmation guards to prevent overwriting unrelated drafts, delete confirmation, and single-entry Markdown export.
- **Diary History** — Chronological timeline grouped by month, offline search across titles/bodies/tags (with safe escaping for literal `%` and `_`), sort toggle (Newest / Oldest), filters for Favorites, Moods, and Tags, and paginated loading.
- **Calendar** — Interactive month grid with mood-tinted entry dots, Monday/Sunday week-start preference, Jump to Today, day entry list, and quick write-for-date action.
- **Settings** — Optional display name, start-of-week preference, default history sort, editor text size scale (*Small / Medium / Large*), editor font style (*Sans / Serif*), optional offline 4–6 digit PIN lock (salted PBKDF2-HMAC-SHA256), real local storage stats, backup export/import (`.json`, safe SQLite online `.db` snapshot, and readable `.md`), and double-confirmed delete-all wipe.
- **Android Branding** — Dark emerald-and-gold journal icon (adaptive foreground/background + legacy mipmaps) and matching `#081D18` splash screen.

## Technology Stack

- **Language:** Python 3.12+ (desktop) / Python 3.14 (packaged Android runtime via Flet)
- **UI Framework:** Flet `1.2.2` (only runtime dependency)
- **Database:** SQLite 3 (Python stdlib, WAL mode, foreign keys, versioned migrations, online `sqlite3.backup()`)
- **Typography:** Bundled static `.ttf` fonts — `Lora` (serif) and `DM Sans` (sans-serif)
- **Android Target:** `com.paperleaf.paperleaf` · `minSdk 24` · `targetSdk 36`

## Project Structure

```text
Mydiaryapp/
├── assets/
│   └── brand/
│       └── paperleaf-icon.png   # Original untouched emerald & gold logo source
├── pyproject.toml               # Flet 1.2.2 metadata, icon/splash & Android config
├── requirements.txt             # Pinned runtime dependency (flet==1.2.2)
├── src/
│   ├── assets/
│   │   ├── icon.png             # Prepared 1024x1024 RGBA icon input for Flet
│   │   └── fonts/               # Bundled static Lora & DM Sans .ttf weights
│   ├── main.py                  # App entrypoint (ft.run)
│   ├── models/                  # Pure Python dataclasses (no Flet imports)
│   ├── database/                # Thread-safe SQLite manager, migrations, repositories
│   ├── services/                # Entry, Settings, Backup, and Lock services
│   ├── state/                   # Lightweight AppState coordinator
│   ├── ui/                      # Warm & Cozy theme, components, router, and views
│   └── utils/                   # Local date and text/word-count helpers
└── tests/
    ├── test_core.py             # Repository, service, backup, PIN, and util tests
    ├── test_qa_pass01.py        # Draft safety, word count, filter & navigation tests
    └── test_reading_view.py     # Reading View body visibility & ft.Text height tests
```

## Setup & Local Development

Create a virtual environment, install dependencies, and run the mobile-sized desktop preview (`412×860`):

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe src\main.py
```

On desktop development, SQLite stores data in `.data/paperleaf.db` (ignored by Git). On Android, Paperleaf resolves `FLET_APP_STORAGE_DATA` so entries persist across restarts and updates.

## Running Tests & Checks

```powershell
.\.venv\Scripts\pip.exe install pytest
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\python.exe -m compileall -q src
```

## Building for Android

With Flutter, JDK 21, and the Android SDK installed:

```powershell
# Universal debug APK (output: build/apk/app-debug.apk)
.\.venv\Scripts\flet.exe build apk --yes --flutter-build-args=--debug

# Install in-place on a connected device (preserves existing data)
adb install -r build\apk\app-debug.apk
```

## Known Limitations (v1.0.0)

- **Minor initial startup delay:** Opening the app cold on Android has a brief startup delay while the embedded Python runtime initializes.
- **Plain-text journaling:** The editor focuses on calm plain text without rich-text formatting toolbars or photo/audio attachments.
- **Local-only storage:** No cloud sync or multi-device accounts; use Settings → Data & Backups (`.json` or `.db`) to keep copies of your journal.
- **Passcode lock only:** Supports an optional offline 4–6 digit PIN (no biometric unlock or scheduled reminders).
- **Light theme only:** Ships with the *Warm Cream* theme.
- **Large universal debug APK:** The debug APK includes debug symbols and 3 ABIs (`arm64-v8a`, `armeabi-v7a`, `x86_64`).
