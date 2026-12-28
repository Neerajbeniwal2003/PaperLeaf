"""Offline passcode hashing & verification using stdlib PBKDF2-HMAC-SHA256."""

from __future__ import annotations

import hashlib
import hmac
import secrets


PBKDF2_ITERATIONS = 150_000


class LockService:
    @staticmethod
    def validate_pin(pin: str) -> bool:
        return pin.isdigit() and 4 <= len(pin) <= 6

    @staticmethod
    def hash_pin(pin: str) -> tuple[str, str]:
        """Return (hex_hash, hex_salt)."""
        if not LockService.validate_pin(pin):
            raise ValueError("Passcode must be 4 to 6 digits.")
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )
        return digest.hex(), salt.hex()

    @staticmethod
    def verify_pin(pin: str, stored_hash: str, stored_salt: str) -> bool:
        if not pin or not stored_hash or not stored_salt:
            return False
        try:
            salt = bytes.fromhex(stored_salt)
            expected = bytes.fromhex(stored_hash)
        except ValueError:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )
        return hmac.compare_digest(actual, expected)
