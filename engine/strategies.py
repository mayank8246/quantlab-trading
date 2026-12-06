"""Strategy Engine.

A strategy maps price history to a **target position** in {-1, 0, +1}.

Timing contract (the root of look-ahead safety)
-----------------------------------------------
``signals(df).iloc[t]`` may only use rows ``0..t`` (information available at the
close of bar *t*). The backtester then acts on that signal at the **next** bar, so
a signal can never earn the return of the bar it was computed from. This contract
is enforced by ``engine.validation.check_causality`` and by the unit tests.

Strategies are *hypotheses to test*, not recommendations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from itertools import product

import numpy as np
import pandas as pd


class Strategy(ABC):
    name: str = "strategy"
    hypothesis: str = ""
    #: UI/documentation metadata: param -> (type, default, min, max, step)
    PARAM_SPECS: dict[str, tuple] = {}
    #: Default search grid used for out-of-sample / walk-forward optimisation.
    DEFAULT_GRID: dict[str, list] = {}

    def __init__(self, allow_short: bool = False):
        self.allow_short = bool(allow_short)

    @abstractmethod
    def params(self) -> dict:
        """Parameters needed to reproduce this strategy instance."""

    @abstractmethod
    def signals(self, df: pd.DataFrame) -> pd.Series:
        """Target position per bar using only information up to that bar's close."""

    @property
    def _flat_or_short(self) -> int:
        return -1 if self.allow_short else 0

    def __repr__(self) -> str:
        args = ", ".join(f"{k}={v!r}" for k, v in self.params().items())
        return f"{type(self).__name__}({args})"


def _require_int(name: str, value, minimum: int = 1) -> int:
    if int(value) != value or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")
    return int(value)


class MovingAverageCrossover(Strategy):
    name = "Moving-average crossover"
    hypothesis = (
        "When a short-term average of price is above a long-term average, the asset is in an "
        "uptrend that tends to persist, so being long earns a premium over being out."
    )
    PARAM_SPECS = {"fast": (int, 20, 2, 100, 1), "slow": (int, 50, 5, 300, 5)}
    DEFAULT_GRID = {"fast": [5, 10, 20, 30], "slow": [50, 100, 150, 200]}

    def __init__(self, fast: int = 20, slow: int = 50, allow_short: bool = False):
        super().__init__(allow_short)
        self.fast = _require_int("fast", fast)
        self.slow = _require_int("slow", slow)
        if self.fast >= self.slow:
            raise ValueError("fast window must be smaller than slow window")

    def params(self) -> dict:
        return {"fast": self.fast, "slow": self.slow, "allow_short": self.allow_short}

    def signals(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        fast = close.rolling(self.fast, min_periods=self.fast).mean()
        slow = close.rolling(self.slow, min_periods=self.slow).mean()
        sig = pd.Series(np.where(fast > slow, 1.0, float(self._flat_or_short)), index=df.index)
        return sig.where(slow.notna(), 0.0)


class Momentum(Strategy):
    name = "Time-series momentum"
    hypothesis = (
        "Assets that rose over the past lookback window tend to keep rising in the near term "
        "(investor under-reaction / herding), so past return predicts the sign of future return."
    )
    PARAM_SPECS = {"lookback": (int, 126, 10, 400, 1), "skip": (int, 0, 0, 40, 1)}
    DEFAULT_GRID = {"lookback": [21, 63, 126, 252], "skip": [0, 5]}

    def __init__(self, lookback: int = 126, skip: int = 0, allow_short: bool = False):
        super().__init__(allow_short)
        self.lookback = _require_int("lookback", lookback)
        self.skip = _require_int("skip", skip, minimum=0)
        if self.skip >= self.lookback:
            raise ValueError("skip must be smaller than lookback")

    def params(self) -> dict:
        return {"lookback": self.lookback, "skip": self.skip, "allow_short": self.allow_short}

    def signals(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        past = close.shift(self.skip) / close.shift(self.lookback) - 1.0
        sig = pd.Series(np.where(past > 0, 1.0, float(self._flat_or_short)), index=df.index)
        return sig.where(past.notna(), 0.0)


class MeanReversion(Strategy):
    name = "Mean reversion (z-score)"
    hypothesis = (
        "Prices that stretch far from their recent average are temporary over-reactions and tend "
        "to snap back, so buy unusually low prices and exit when the price normalises."
    )
    PARAM_SPECS = {
        "lookback": (int, 20, 5, 120, 1),
        "entry_z": (float, 2.0, 0.5, 4.0, 0.1),
        "exit_z": (float, 0.5, 0.0, 2.0, 0.1),
    }
    DEFAULT_GRID = {"lookback": [10, 20, 40], "entry_z": [1.5, 2.0, 2.5], "exit_z": [0.0, 0.5]}

    def __init__(
        self,
        lookback: int = 20,
        entry_z: float = 2.0,
        exit_z: float = 0.5,
        allow_short: bool = False,
    ):
        super().__init__(allow_short)
        self.lookback = _require_int("lookback", lookback, minimum=2)
        self.entry_z = float(entry_z)
        self.exit_z = float(exit_z)
        if not (self.entry_z > self.exit_z >= 0):
            raise ValueError("require entry_z > exit_z >= 0")

    def params(self) -> dict:
        return {
            "lookback": self.lookback,
            "entry_z": self.entry_z,
            "exit_z": self.exit_z,
            "allow_short": self.allow_short,
        }

    def signals(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        mean = close.rolling(self.lookback, min_periods=self.lookback).mean()
        std = close.rolling(self.lookback, min_periods=self.lookback).std(ddof=1)
        z = ((close - mean) / std.where(std > 0)).to_numpy()

        pos = np.zeros(len(z))
        state = 0.0
        for i, zi in enumerate(z):
            if np.isnan(zi):
                state = 0.0
            elif state == 0.0:
                if zi < -self.entry_z:
                    state = 1.0
                elif self.allow_short and zi > self.entry_z:
                    state = -1.0
            elif state == 1.0 and zi >= -self.exit_z:
                state = 0.0
            elif state == -1.0 and zi <= self.exit_z:
                state = 0.0
            pos[i] = state
        return pd.Series(pos, index=df.index)


class BuyAndHold(Strategy):
    name = "Buy and hold (benchmark)"
    hypothesis = "Baseline: simply own the asset. Any active strategy must beat this after costs and risk."

    def params(self) -> dict:
        return {}

    def signals(self, df: pd.DataFrame) -> pd.Series:
        return pd.Series(1.0, index=df.index)


STRATEGIES: dict[str, type[Strategy]] = {
    "ma_crossover": MovingAverageCrossover,
    "momentum": Momentum,
    "mean_reversion": MeanReversion,
    "buy_and_hold": BuyAndHold,
}


def make_strategy(key: str, **params) -> Strategy:
    if key not in STRATEGIES:
        raise KeyError(f"Unknown strategy {key!r}. Available: {sorted(STRATEGIES)}")
    return STRATEGIES[key](**params)


def expand_grid(grid: dict[str, list]) -> list[dict]:
    """Cartesian product of a parameter grid."""
    if not grid:
        return [{}]
    keys = list(grid)
    return [dict(zip(keys, combo)) for combo in product(*(grid[k] for k in keys))]
