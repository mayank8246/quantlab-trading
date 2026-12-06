"""Password hashing (bcrypt) and signed session tokens (JWT)."""

from __future__ import annotations

import hashlib
import re
import time
import uuid

import bcrypt
import jwt

from app.config import get_settings

ALGORITHM = "HS256"
_DUMMY_HASH: bytes | None = None


def validate_password_strength(pw: str) -> str | None:
    """Return an error message, or None if acceptable."""
    if len(pw) < 10:
        return "Password must be at least 10 characters."
    if len(pw.encode()) > 72:
        return "Password must be at most 72 bytes."  # bcrypt limit; we refuse rather than silently truncate
    if not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        return "Password must contain letters and digits."
    return None


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode()


def verify_password(pw: str, hashed: str | None) -> bool:
    """Constant-ish time: always performs a bcrypt check, even for unknown users."""
    global _DUMMY_HASH
    if hashed is None:
        if _DUMMY_HASH is None:
            _DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt(rounds=get_settings().bcrypt_rounds))
        bcrypt.checkpw(pw.encode()[:72], _DUMMY_HASH)
        return False
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def create_token(user_id: int, token_version: int) -> str:
    s = get_settings()
    now = int(time.time())
    payload = {"sub": str(user_id), "ver": token_version, "iat": now, "exp": now + s.access_token_minutes * 60, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, s.resolved_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, get_settings().resolved_secret(), algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None


def _pwd_fingerprint(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def create_reset_token(user_id: int, password_hash: str) -> str:
    """Stateless, single-use reset token: bound to the CURRENT password hash, so it dies as soon as the password changes."""
    s = get_settings()
    now = int(time.time())
    payload = {"sub": str(user_id), "purpose": "reset", "pwd": _pwd_fingerprint(password_hash), "iat": now, "exp": now + s.reset_token_minutes * 60}
    return jwt.encode(payload, s.resolved_secret(), algorithm=ALGORITHM)


def read_reset_token(token: str) -> tuple[int, str] | None:
    """Return (user_id, password fingerprint) for a valid reset token, else None."""
    data = decode_token(token)
    if not data or data.get("purpose") != "reset" or "pwd" not in data:
        return None
    try:
        return int(data["sub"]), data["pwd"]
    except (KeyError, ValueError):
        return None


def reset_fingerprint(password_hash: str) -> str:
    return _pwd_fingerprint(password_hash)
