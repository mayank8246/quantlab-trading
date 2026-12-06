"""SAMPLE / DEMO provider: deterministic SIMULATED prices for an Indian watchlist.

These are NOT market quotes. They are random walks (seeded by symbol) with a shared market factor so that
correlations and betas behave plausibly. The start levels are arbitrary simulation inputs. Everything produced here is
labelled freshness='demo' end to end (API, database, UI).
"""

from __future__ import annotations

import zlib
from datetime import date

import numpy as np
import pandas as pd

from app.engines.data_engine import simulate_ohlcv
from app.providers.base import InstrumentInfo, MarketDataProvider

# symbol, name, type, simulated start level, drift, vol, beta to the simulated market factor
WATCHLIST = [
    ("NIFTY50", "NIFTY 50 (simulated)", "index", 17000, 0.10, 0.14, 0.95),
    ("BANKNIFTY", "BANK NIFTY (simulated)", "index", 38000, 0.11, 0.19, 0.85),
    ("RELIANCE", "Reliance Industries (simulated)", "equity", 2400, 0.12, 0.22, 0.70),
    ("TCS", "Tata Consultancy Services (simulated)", "equity", 3300, 0.10, 0.20, 0.55),
    ("HDFCBANK", "HDFC Bank (simulated)", "equity", 1500, 0.10, 0.20, 0.75),
    ("INFY", "Infosys (simulated)", "equity", 1450, 0.09, 0.23, 0.55),
    ("ICICIBANK", "ICICI Bank (simulated)", "equity", 900, 0.13, 0.23, 0.75),
    ("SBIN", "State Bank of India (simulated)", "equity", 550, 0.14, 0.28, 0.70),
    ("ITC", "ITC (simulated)", "equity", 300, 0.11, 0.18, 0.45),
]
N_DAYS = 1260  # ~5 years
END = "2025-12-31"


def _market_factor() -> np.ndarray:
    return np.random.default_rng(zlib.crc32(b"QUANTLAB-MARKET")).standard_normal(N_DAYS)


class SampleProvider(MarketDataProvider):
    name = "QUANTLAB simulated sample data"
    kind = "sample"
    freshness = "demo"

    def search(self, query: str) -> list[InstrumentInfo]:
        q = query.strip().lower()
        return [
            InstrumentInfo(sym, name, "NSE", typ)
            for sym, name, typ, *_ in WATCHLIST
            if not q or q in sym.lower() or q in name.lower()
        ]

    def fetch_history(self, symbol: str, start: date | None = None, end: date | None = None) -> pd.DataFrame:
        row = next((w for w in WATCHLIST if w[0] == symbol.upper()), None)
        if row is None:
            raise KeyError(f"{symbol} is not in the sample watchlist")
        sym, _, _, p0, drift, vol, beta = row
        df = simulate_ohlcv(sym, p0, N_DAYS, drift, vol, END, _market_factor(), beta)
        if start:
            df = df.loc[pd.Timestamp(start):]
        if end:
            df = df.loc[: pd.Timestamp(end)]
        return df
