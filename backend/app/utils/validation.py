"""Input validation helpers (uploads, symbols, dates)."""

from __future__ import annotations

import re
from datetime import date

from app.config import get_settings
from app.utils.errors import Unprocessable

SYMBOL_RE = re.compile(r"^[A-Za-z0-9^._&-]{1,40}$")


def validate_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if not SYMBOL_RE.match(s):
        raise Unprocessable("Symbol must be 1-40 characters: letters, digits and . _ & ^ -")
    return s


def validate_csv_upload(filename: str | None, payload: bytes) -> None:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if not filename or not filename.lower().endswith(".csv"):
        raise Unprocessable("Only .csv files are accepted.")
    if len(payload) == 0:
        raise Unprocessable("The file is empty.")
    if len(payload) > max_bytes:
        raise Unprocessable(f"File too large (max {get_settings().max_upload_mb} MB).")
    if b"\x00" in payload[:4096]:
        raise Unprocessable("File does not look like a text CSV.")
    try:
        payload[:4096].decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise Unprocessable("File must be UTF-8 encoded text.") from exc


def validate_date_range(start: date | None, end: date | None) -> None:
    if start and end and start > end:
        raise Unprocessable("start date must not be after end date")
