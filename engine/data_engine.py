"""Market Data Engine.

Responsibilities
----------------
* Load historical OHLCV data from CSV (column names are normalised, nothing else
  is changed) -> *raw* data.
* Validate it and produce a :class:`DataQualityReport`.
* Clean it with an explicit, documented policy -> *processed* data, written to a
  different folder. Raw files are only ever read, never overwritten.
* Generate reproducible synthetic data so the project works offline and so that
  the "ground truth" of the data-generating process is known.

Cleaning policy (deliberately conservative)
-------------------------------------------
1. Rows whose date cannot be parsed are dropped.
2. Rows are sorted by date.
3. Duplicate dates: the **last** row is kept (usually the corrected one).
4. Rows with a missing open/high/low/close are dropped. Prices are **never**
   forward-filled, because that would invent observations.
5. Missing volume is set to 0 (it is informational only, never used for prices).
6. Rows with negative volume are dropped.
7. Rows with impossible prices (<= 0, high < low, open/close outside [low, high])
   are dropped.

Suspicious-but-possible values (very large one-day moves) are *reported* and
never silently removed.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]

_ALIASES = {
    "date": "date",
    "datetime": "date",
    "timestamp": "date",
    "time": "date",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "adj close": "adj_close",
    "adj_close": "adj_close",
    "adjclose": "adj_close",
    "volume": "volume",
    "vol": "volume",
}


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename columns to the canonical lower-case names and index by date.

    Values are coerced to numbers/dates but **no rows are removed or reordered**,
    so that validation sees the data exactly as delivered.
    """
    rename = {}
    for col in df.columns:
        key = str(col).strip().lower()
        if key in _ALIASES:
            rename[col] = _ALIASES[key]
    out = df.rename(columns=rename)
    if "date" not in out.columns:
        raise ValueError("No date column found (expected one of: Date, Datetime, Timestamp, Time).")
    missing = [c for c in OHLCV_COLUMNS if c not in out.columns]
    if missing:
        raise ValueError(f"Missing required column(s): {missing}")

    keep = ["date"] + OHLCV_COLUMNS + (["adj_close"] if "adj_close" in out.columns else [])
    out = out[keep].copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    for col in keep[1:]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.set_index("date")
    out.index.name = "date"
    return out


def load_ohlcv(path: str | Path) -> pd.DataFrame:
    """Read a CSV file as *raw* data (no cleaning)."""
    return normalise_columns(pd.read_csv(path))


def list_datasets(raw_dir: str | Path) -> list[Path]:
    raw_dir = Path(raw_dir)
    return sorted(raw_dir.glob("*.csv")) if raw_dir.exists() else []


def data_fingerprint(df: pd.DataFrame) -> str:
    """Short SHA-256 fingerprint of a dataset, stored with every experiment."""
    payload = df.to_csv(float_format="%.10g").encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def _invalid_price_mask(df: pd.DataFrame) -> pd.Series:
    """True for rows with impossible prices. NaNs compare False (handled elsewhere)."""
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    non_positive = (o <= 0) | (h <= 0) | (l <= 0) | (c <= 0)
    inconsistent = (h < l) | (h < o) | (h < c) | (l > o) | (l > c)
    return non_positive | inconsistent


@dataclass
class DataQualityReport:
    n_rows: int
    start: str | None
    end: str | None
    missing_values: dict[str, int]
    invalid_dates: int
    duplicate_dates: int
    is_sorted: bool
    invalid_prices: int
    negative_volume: int
    zero_volume: int
    largest_gap_days: int
    extreme_moves: int
    extreme_move_threshold: float
    issues: list[str] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_clean"] = self.is_clean
        return d


def validate_ohlcv(df: pd.DataFrame, max_abs_return: float = 0.5) -> DataQualityReport:
    """Inspect (but never modify) an OHLCV frame."""
    n = len(df)
    idx = df.index
    invalid_dates = int(idx.isna().sum())
    valid_idx = idx[~idx.isna()]

    missing = {c: int(df[c].isna().sum()) for c in df.columns}
    duplicate_dates = int(valid_idx.duplicated(keep="first").sum())
    is_sorted = bool(valid_idx.is_monotonic_increasing)
    invalid_prices = int(_invalid_price_mask(df).sum())
    negative_volume = int((df["volume"] < 0).sum())
    zero_volume = int((df["volume"] == 0).sum())

    largest_gap = 0
    if len(valid_idx) > 1:
        gaps = pd.Series(valid_idx.sort_values().unique()).diff().dropna()
        if len(gaps):
            largest_gap = int(gaps.max().days)

    extreme = 0
    close = df["close"].where(df["close"] > 0)
    if len(valid_idx) > 1:
        ordered = close[~idx.isna()].sort_index()
        extreme = int((ordered.pct_change().abs() > max_abs_return).sum())

    issues: list[str] = []
    price_missing = sum(missing[c] for c in ("open", "high", "low", "close"))
    if invalid_dates:
        issues.append(f"{invalid_dates} row(s) with unparseable dates")
    if price_missing:
        issues.append(f"{price_missing} missing price value(s)")
    if missing.get("volume", 0):
        issues.append(f"{missing['volume']} missing volume value(s)")
    if duplicate_dates:
        issues.append(f"{duplicate_dates} duplicate date(s)")
    if not is_sorted:
        issues.append("dates are not in ascending order")
    if invalid_prices:
        issues.append(f"{invalid_prices} row(s) with invalid prices (<=0 or high/low inconsistent)")
    if negative_volume:
        issues.append(f"{negative_volume} row(s) with negative volume")
    if extreme:
        issues.append(f"{extreme} one-day move(s) larger than {max_abs_return:.0%} (check for splits/errors)")

    return DataQualityReport(
        n_rows=n,
        start=str(valid_idx.min().date()) if len(valid_idx) else None,
        end=str(valid_idx.max().date()) if len(valid_idx) else None,
        missing_values=missing,
        invalid_dates=invalid_dates,
        duplicate_dates=duplicate_dates,
        is_sorted=is_sorted,
        invalid_prices=invalid_prices,
        negative_volume=negative_volume,
        zero_volume=zero_volume,
        largest_gap_days=largest_gap,
        extreme_moves=extreme,
        extreme_move_threshold=max_abs_return,
        issues=issues,
    )


# --------------------------------------------------------------------------- #
# Cleaning
# --------------------------------------------------------------------------- #
def clean_ohlcv(df: pd.DataFrame, use_adjusted: bool = False) -> tuple[pd.DataFrame, dict[str, int]]:
    """Apply the cleaning policy described in the module docstring.

    Returns ``(clean_frame, log)`` where *log* counts rows affected by each step.
    The input frame is not modified.
    """
    log = {
        "rows_in": len(df),
        "dropped_invalid_dates": 0,
        "dropped_duplicate_dates": 0,
        "dropped_missing_prices": 0,
        "filled_missing_volume": 0,
        "dropped_negative_volume": 0,
        "dropped_invalid_prices": 0,
    }
    out = df.copy()

    bad_date = out.index.isna()
    log["dropped_invalid_dates"] = int(bad_date.sum())
    out = out[~bad_date]

    out = out.sort_index(kind="stable")

    dup = out.index.duplicated(keep="last")
    log["dropped_duplicate_dates"] = int(dup.sum())
    out = out[~dup]

    price_cols = ["open", "high", "low", "close"]
    missing_price = out[price_cols].isna().any(axis=1)
    log["dropped_missing_prices"] = int(missing_price.sum())
    out = out[~missing_price]

    log["filled_missing_volume"] = int(out["volume"].isna().sum())
    out["volume"] = out["volume"].fillna(0.0)

    neg_vol = out["volume"] < 0
    log["dropped_negative_volume"] = int(neg_vol.sum())
    out = out[~neg_vol]

    bad_price = _invalid_price_mask(out)
    log["dropped_invalid_prices"] = int(bad_price.sum())
    out = out[~bad_price]

    if use_adjusted and "adj_close" in out.columns:
        factor = out["adj_close"] / out["close"]
        for col in ("open", "high", "low", "close"):
            out[col] = out[col] * factor

    out = out[OHLCV_COLUMNS].astype(float)
    out.index.name = "date"
    log["rows_out"] = len(out)
    return out, log


def process_file(
    raw_path: str | Path, processed_dir: str | Path, use_adjusted: bool = False
) -> dict:
    """Load a raw CSV, validate, clean and write ``<stem>_clean.csv`` to *processed_dir*.

    The raw file is opened read-only; its SHA-256 is returned so the caller (and the
    tests) can prove it was left untouched.
    """
    raw_path = Path(raw_path)
    processed_dir = Path(processed_dir)
    if processed_dir.resolve() == raw_path.resolve().parent:
        raise ValueError("processed_dir must differ from the raw data folder.")
    processed_dir.mkdir(parents=True, exist_ok=True)

    sha_before = file_sha256(raw_path)
    raw = load_ohlcv(raw_path)
    report = validate_ohlcv(raw)
    clean, log = clean_ohlcv(raw, use_adjusted=use_adjusted)
    out_path = processed_dir / f"{raw_path.stem}_clean.csv"
    clean.to_csv(out_path)
    return {
        "raw": raw,
        "clean": clean,
        "report": report,
        "log": log,
        "output_path": out_path,
        "raw_sha256": sha_before,
    }


# --------------------------------------------------------------------------- #
# Synthetic data
# --------------------------------------------------------------------------- #
def generate_synthetic_universe(
    symbols: list[str],
    n_days: int = 1500,
    seed: int = 42,
    start: str = "2018-01-01",
    annual_drift: float = 0.07,
    vol_calm: float = 0.12,
    vol_stress: float = 0.30,
    p_calm_to_stress: float = 0.01,
    p_stress_to_calm: float = 0.05,
    correlation: float = 0.5,
    start_price: float = 100.0,
) -> dict[str, pd.DataFrame]:
    """Simulate correlated OHLCV series with a two-state (calm/stress) volatility regime.

    Daily log-returns follow ``(mu - sigma^2/2)/252 + sigma/sqrt(252) * eps`` with a
    market-wide regime and equicorrelated shocks. There is deliberately **no
    exploitable pattern** (returns are i.i.d. within a regime), so honest strategies
    should *not* beat buy-and-hold here: this is a useful sanity check.
    """
    if n_days < 2:
        raise ValueError("n_days must be >= 2")
    if not -1.0 / max(len(symbols) - 1, 1) < correlation < 1.0:
        raise ValueError("correlation out of range for the number of symbols")
    rng = np.random.default_rng(seed)
    k = len(symbols)

    # Market-wide volatility regime (Markov chain).
    regime = np.zeros(n_days, dtype=int)
    for t in range(1, n_days):
        u = rng.random()
        if regime[t - 1] == 0:
            regime[t] = 1 if u < p_calm_to_stress else 0
        else:
            regime[t] = 0 if u < p_stress_to_calm else 1
    sigma_market = np.where(regime == 1, vol_stress, vol_calm)

    corr = np.full((k, k), correlation)
    np.fill_diagonal(corr, 1.0)
    chol = np.linalg.cholesky(corr)
    eps = rng.standard_normal((n_days, k)) @ chol.T

    dates = pd.bdate_range(start=start, periods=n_days)
    frames: dict[str, pd.DataFrame] = {}
    for j, sym in enumerate(symbols):
        scale = 0.8 + 0.4 * (j / max(k - 1, 1))  # asset-specific vol multiplier
        sigma = sigma_market * scale
        daily_sigma = sigma / np.sqrt(252)
        logret = (annual_drift - 0.5 * sigma**2) / 252 + daily_sigma * eps[:, j]
        close = start_price * np.exp(np.cumsum(logret))
        prev_close = np.concatenate([[start_price], close[:-1]])
        gap = rng.normal(0.0, 0.35 * daily_sigma)
        open_ = prev_close * np.exp(gap)
        hi_pad = np.abs(rng.normal(0.0, 0.4 * daily_sigma))
        lo_pad = np.abs(rng.normal(0.0, 0.4 * daily_sigma))
        high = np.maximum(open_, close) * np.exp(hi_pad)
        low = np.minimum(open_, close) * np.exp(-lo_pad)
        volume = 1_000_000 * np.exp(rng.normal(0.0, 0.3, n_days)) * (1 + np.abs(logret) / (vol_calm / np.sqrt(252)))
        frames[sym] = pd.DataFrame(
            {
                "open": np.round(open_, 4),
                "high": np.round(high, 4),
                "low": np.round(low, 4),
                "close": np.round(close, 4),
                "volume": np.round(volume).astype(float),
            },
            index=pd.DatetimeIndex(dates, name="date"),
        )
    return frames


def generate_synthetic_ohlcv(n_days: int = 1500, seed: int = 42, **kwargs) -> pd.DataFrame:
    """Single-asset convenience wrapper around :func:`generate_synthetic_universe`."""
    return generate_synthetic_universe(["SYNTH"], n_days=n_days, seed=seed, correlation=0.0, **kwargs)["SYNTH"]


def make_dirty(df: pd.DataFrame, seed: int = 7) -> pd.DataFrame:
    """Return a copy of *df* with deliberate defects, to demo the data-quality checks."""
    rng = np.random.default_rng(seed)
    out = df.reset_index().copy()
    n = len(out)
    out.loc[rng.choice(n, 4, replace=False), "close"] = np.nan
    out.loc[rng.choice(n, 3, replace=False), "volume"] = np.nan
    bad_hl = rng.choice(n, 2, replace=False)
    out.loc[bad_hl, ["high", "low"]] = out.loc[bad_hl, ["low", "high"]].to_numpy()
    out.loc[rng.choice(n, 2, replace=False), "open"] = -1.0
    dupes = out.iloc[rng.choice(n, 3, replace=False)]
    out = pd.concat([out, dupes], ignore_index=True)
    return out.sample(frac=1.0, random_state=seed).reset_index(drop=True)
