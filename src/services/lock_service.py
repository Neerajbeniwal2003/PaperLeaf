"""
MODULE OVERVIEW:
This file handles Paperleaf's optional offline 4–6 digit passcode lock using Python's
standard-library cryptography primitives (`hashlib.pbkdf2_hmac`, `secrets`, `hmac`).

WHAT THIS FILE DOES:
1. Validates that a passcode contains 4 to 6 numeric digits.
2. Hashes new passcodes with a random 16-byte salt and 150,000 PBKDF2-HMAC-SHA256 rounds
   so plaintext PINs are never saved in SQLite.
3. Verifies entered passcodes using constant-time comparison (`hmac.compare_digest`).

IMPORTANT COMPONENTS:
- PBKDF2_ITERATIONS: Slows down brute-force guessing against a stolen database file.
- LockService.validate_pin / hash_pin / verify_pin.

CONNECTIONS:
- Depends on: Python standard library (`hashlib`, `hmac`, `secrets`).
- Used by: `SettingsView` (enable/change/disable PIN), `LockView` (unlock gate), and tests.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets


# High iteration count makes hashing intentionally slow for attackers while remaining fast for users.
PBKDF2_ITERATIONS = 150_000


class LockService:
    @staticmethod
    def validate_pin(pin: str) -> bool:
        """Return True only for 4 to 6 ASCII digits."""
        return pin.isdigit() and 4 <= len(pin) <= 6

    @staticmethod
    def hash_pin(pin: str) -> tuple[str, str]:
        """Return (hex_hash, hex_salt)."""
        if not LockService.validate_pin(pin):
            raise ValueError("Passcode must be 4 to 6 digits.")
        # Generate a cryptographically secure random salt unique to this passcode.
        salt = secrets.token_bytes(16)
        # Derive a salted SHA-256 hash using PBKDF2.
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )
        # Convert raw bytes to hex strings so they store cleanly in SQLite TEXT columns.
        return digest.hex(), salt.hex()

    @staticmethod
    def verify_pin(pin: str, stored_hash: str, stored_salt: str) -> bool:
        """Verify an entered PIN against the stored hex hash and salt safely."""
        if not pin or not stored_hash or not stored_salt:
            return False
        try:
            salt = bytes.fromhex(stored_salt)
            expected = bytes.fromhex(stored_hash)
        except ValueError:
            # Fail safely if stored hex strings are malformed.
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )
        # `hmac.compare_digest` avoids timing leaks compared to regular `actual == expected`.
        return hmac.compare_digest(actual, expected)
