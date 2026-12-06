"""Data engine: OHLCV normalisation, validation, cleaning, fingerprinting, and simulated demo data.

Cleaning policy (conservative): drop unparseable dates → sort → keep the LAST duplicate date → drop rows with
missing/invalid prices → missing volume = 0 → drop negative volume. Prices are never forward-filled (that would
invent observations). Large moves are reported, never silently removed.
"""

from __future__ import annotations

import hashlib
import io
import zlib
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

OHLCV = ["open", "high", "low", "close", "volume"]
_ALIASES = {
    "date": "date", "datetime": "date", "timestamp": "date", "time": "date",
    "open": "open", "high": "high", "low": "low", "close": "close", "adj close": "adj_close",
    "adj_close": "adj_close", "adjclose": "adj_close", "volume": "volume", "vol": "volume",
}


class DataError(ValueError):
    """Raised for unusable input data (maps to HTTP 422)."""


def normalise_columns(df: pd.DataFrame, tz: str | None = None) -> pd.DataFrame:
    """Canonical lower-case columns, DatetimeIndex of *dates* (timezone dropped after converting to `tz`)."""
    rename = {c: _ALIASES[str(c).strip().lower()] for c in df.columns if str(c).strip().lower() in _ALIASES}
    out = df.rename(columns=rename)
    if "date" not in out.columns:
        raise DataError("No date column found (expected Date, Datetime, Timestamp or Time).")
    missing = [c for c in OHLCV if c not in out.columns]
    if missing:
        raise DataError(f"Missing required column(s): {missing}")
    out = out[["date"] + OHLCV + (["adj_close"] if "adj_close" in out.columns else [])].copy()
    dt = pd.to_datetime(out["date"], errors="coerce", utc=False)
    if getattr(dt.dt, "tz", None) is not None:  # tz-aware input: express in the exchange timezone, keep the local date
        dt = dt.dt.tz_convert(tz or "UTC").dt.tz_localize(None)
    out["date"] = dt.dt.normalize()
    for c in out.columns[1:]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.set_index("date")
    out.index.name = "date"
    return out


def read_csv_bytes(payload: bytes, tz: str | None = None) -> pd.DataFrame:
    try:
        df = pd.read_csv(io.BytesIO(payload))
    except Exception as exc:  # noqa: BLE001 - pandas raises many types
        raise DataError(f"Could not parse CSV: {exc}") from exc
    if df.empty:
        raise DataError("CSV contains no rows.")
    return normalise_columns(df, tz)


def _invalid_mask(df: pd.DataFrame) -> pd.Series:
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    return (o <= 0) | (h <= 0) | (l <= 0) | (c <= 0) | (h < l) | (h < o) | (h < c) | (l > o) | (l > c)


@dataclass
class QualityReport:
    n_rows: int
    start: str | None
    end: str | None
    missing_values: dict[str, int]
    invalid_dates: int
    duplicate_dates: int
    is_sorted: bool
    invalid_prices: int
    negative_volume: int
    extreme_moves: int
    issues: list[str] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_clean"] = self.is_clean
        return d


def validate_ohlcv(df: pd.DataFrame, max_abs_return: float = 0.5) -> QualityReport:
    idx = df.index
    valid = idx[~idx.isna()]
    missing = {c: int(df[c].isna().sum()) for c in df.columns}
    dup = int(valid.duplicated().sum())
    srt = bool(valid.is_monotonic_increasing)
    inv = int(_invalid_mask(df).sum())
    negv = int((df["volume"] < 0).sum())
    ext = 0
    if len(valid) > 1:
        close = df["close"].where(df["close"] > 0)[~idx.isna()].sort_index()
        ext = int((close.pct_change().abs() > max_abs_return).sum())
    issues = []
    if int(idx.isna().sum()):
        issues.append(f"{int(idx.isna().sum())} row(s) with unparseable dates")
    pm = sum(missing[c] for c in ("open", "high", "low", "close"))
    if pm:
        issues.append(f"{pm} missing price value(s)")
    if missing["volume"]:
        issues.append(f"{missing['volume']} missing volume value(s)")
    if dup:
        issues.append(f"{dup} duplicate date(s)")
    if not srt:
        issues.append("dates are not in ascending order")
    if inv:
        issues.append(f"{inv} row(s) with invalid prices (<=0 or inconsistent high/low)")
    if negv:
        issues.append(f"{negv} row(s) with negative volume")
    if ext:
        issues.append(f"{ext} one-day move(s) larger than {max_abs_return:.0%} (check for splits/errors)")
    return QualityReport(
        n_rows=len(df), start=str(valid.min().date()) if len(valid) else None, end=str(valid.max().date()) if len(valid) else None,
        missing_values=missing, invalid_dates=int(idx.isna().sum()), duplicate_dates=dup, is_sorted=srt,
        invalid_prices=inv, negative_volume=negv, extreme_moves=ext, issues=issues,
    )


def clean_ohlcv(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    log = {"rows_in": len(df)}
    out = df.copy()
    bad = out.index.isna()
    log["dropped_invalid_dates"] = int(bad.sum())
    out = out[~bad].sort_index(kind="stable")
    dup = out.index.duplicated(keep="last")
    log["dropped_duplicate_dates"] = int(dup.sum())
    out = out[~dup]
    mp = out[["open", "high", "low", "close"]].isna().any(axis=1)
    log["dropped_missing_prices"] = int(mp.sum())
    out = out[~mp]
    log["filled_missing_volume"] = int(out["volume"].isna().sum())
    out["volume"] = out["volume"].fillna(0.0)
    nv = out["volume"] < 0
    log["dropped_negative_volume"] = int(nv.sum())
    out = out[~nv]
    ip = _invalid_mask(out)
    log["dropped_invalid_prices"] = int(ip.sum())
    out = out[~ip]
    out = out[OHLCV].astype(float)
    out.index.name = "date"
    log["rows_out"] = len(out)
    return out, log


def fingerprint(df: pd.DataFrame) -> str:
    return hashlib.sha256(df.to_csv(float_format="%.8g").encode()).hexdigest()


# --------------------------------------------------------------------------- simulated demo data
def simulate_ohlcv(symbol: str, start_price: float, n_days: int = 1260, annual_drift: float = 0.10, annual_vol: float = 0.18,
                   end: str = "2025-12-31", market_factor: np.ndarray | None = None, beta: float = 0.0) -> pd.DataFrame:
    """Deterministic (seeded by symbol) simulated OHLCV. A random walk: contains NO real market information."""
    rng = np.random.default_rng(zlib.crc32(symbol.encode()))
    idio = rng.standard_normal(n_days)
    shock = idio if market_factor is None else np.sqrt(max(1 - beta**2, 0)) * idio + beta * market_factor[:n_days]
    daily_vol = annual_vol / np.sqrt(252)
    logret = (annual_drift - 0.5 * annual_vol**2) / 252 + daily_vol * shock
    close = start_price * np.exp(np.cumsum(logret))
    prev = np.concatenate([[start_price], close[:-1]])
    open_ = prev * np.exp(rng.normal(0, 0.3 * daily_vol, n_days))
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.4 * daily_vol, n_days)))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.4 * daily_vol, n_days)))
    volume = np.round(2_000_000 * np.exp(rng.normal(0, 0.3, n_days)) * (1 + np.abs(logret) / daily_vol))
    idx = pd.bdate_range(end=end, periods=n_days, name="date")
    return pd.DataFrame(
        {"open": open_.round(2), "high": high.round(2), "low": low.round(2), "close": close.round(2), "volume": volume}, index=idx
    )
