"""Pytest root config: its presence puts the project root on sys.path (``import engine``)."""

import numpy as np
import pandas as pd
import pytest


def make_ohlc(opens, closes, start="2024-01-01"):
    """Small valid OHLCV frame from explicit open/close lists (business-day index)."""
    o = np.asarray(opens, dtype=float)
    c = np.asarray(closes, dtype=float)
    idx = pd.bdate_range(start, periods=len(o), name="date")
    return pd.DataFrame(
        {
            "open": o,
            "high": np.maximum(o, c) * 1.01,
            "low": np.minimum(o, c) * 0.99,
            "close": c,
            "volume": 1000.0,
        },
        index=idx,
    )


@pytest.fixture
def ohlc():
    return make_ohlc


@pytest.fixture(scope="session")
def synth():
    from engine.data_engine import generate_synthetic_ohlcv

    return generate_synthetic_ohlcv(n_days=1200, seed=123)
