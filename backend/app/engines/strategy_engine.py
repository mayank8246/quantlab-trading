"""Strategy engine.

A strategy maps price history to a TARGET DIRECTION in {-1, 0, +1}.

Timing contract (the root of look-ahead safety)
-----------------------------------------------
``signals(df).iloc[t]`` may only use rows ``0..t`` (information available at the close of bar t). The backtester
acts on it at bar t+1. `validation_engine.check_causality` verifies this empirically for every run.

Strategies are hypotheses to test, never guaranteed methods.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from itertools import product

import numpy as np
import pandas as pd


class StrategyError(ValueError):
    pass


def _int(name: str, v, lo: int = 1, hi: int = 5000) -> int:
    if isinstance(v, bool) or int(v) != v or not lo <= v <= hi:
        raise StrategyError(f"{name} must be an integer between {lo} and {hi}")
    return int(v)


def _num(name: str, v, lo: float, hi: float) -> float:
    if isinstance(v, bool) or not np.isfinite(v) or not lo <= v <= hi:
        raise StrategyError(f"{name} must be a number between {lo} and {hi}")
    return float(v)


class Strategy(ABC):
    type_key = ""
    name = ""
    hypothesis = ""
    #: param -> dict(label, type, default, min, max, step)
    SPECS: dict[str, dict] = {}
    #: default search grid for out-of-sample / walk-forward optimisation
    GRID: dict[str, list] = {}

    def __init__(self, allow_short: bool = False, **params):
        unknown = set(params) - set(self.SPECS)
        if unknown:
            raise StrategyError(f"Unknown parameter(s) for {self.type_key}: {sorted(unknown)}")
        self.allow_short = bool(allow_short)
        self.params = {k: s["default"] for k, s in self.SPECS.items()}
        self.params.update(params)
        self._validate()

    @abstractmethod
    def _validate(self) -> None: ...

    @abstractmethod
    def signals(self, df: pd.DataFrame) -> pd.Series: ...

    @abstractmethod
    def rules(self) -> list[str]:
        """Human-readable rules shown before a backtest is run."""

    @property
    def _off(self) -> float:
        return -1.0 if self.allow_short else 0.0


class SmaCrossover(Strategy):
    type_key = "sma_crossover"
    name = "Simple Moving Average Crossover"
    hypothesis = "A short-term average above a long-term average marks an uptrend that tends to persist."
    SPECS = {
        "short_window": dict(label="Short MA period", type="int", default=20, min=2, max=200, step=1),
        "long_window": dict(label="Long MA period", type="int", default=50, min=5, max=400, step=1),
    }
    GRID = {"short_window": [5, 10, 20, 30], "long_window": [50, 100, 150, 200]}

    def _validate(self):
        p = self.params
        p["short_window"] = _int("short_window", p["short_window"], 2, 200)
        p["long_window"] = _int("long_window", p["long_window"], 3, 400)
        if p["short_window"] >= p["long_window"]:
            raise StrategyError("short_window must be smaller than long_window")

    def signals(self, df):
        c = df["close"]
        f = c.rolling(self.params["short_window"], min_periods=self.params["short_window"]).mean()
        s = c.rolling(self.params["long_window"], min_periods=self.params["long_window"]).mean()
        sig = pd.Series(np.where(f > s, 1.0, self._off), index=df.index)
        return sig.where(s.notna(), 0.0)

    def rules(self):
        p = self.params
        r = [f"Compute the {p['short_window']}-day and {p['long_window']}-day simple moving averages of the close.",
             f"Go long when the {p['short_window']}-day average is above the {p['long_window']}-day average (decided at the close).",
             "Otherwise stay flat" + (" or go short." if self.allow_short else "."),
             "Orders are executed on the NEXT bar. No signal before the long average has enough history."]
        return r


class EmaCrossover(Strategy):
    type_key = "ema_crossover"
    name = "Exponential Moving Average Crossover"
    hypothesis = "Recent prices carry more information; a fast EMA above a slow EMA marks a persistent uptrend."
    SPECS = {
        "short_span": dict(label="Short EMA span", type="int", default=12, min=2, max=200, step=1),
        "long_span": dict(label="Long EMA span", type="int", default=26, min=5, max=400, step=1),
    }
    GRID = {"short_span": [8, 12, 20], "long_span": [26, 50, 100]}

    def _validate(self):
        p = self.params
        p["short_span"] = _int("short_span", p["short_span"], 2, 200)
        p["long_span"] = _int("long_span", p["long_span"], 3, 400)
        if p["short_span"] >= p["long_span"]:
            raise StrategyError("short_span must be smaller than long_span")

    def signals(self, df):
        c = df["close"]
        f = c.ewm(span=self.params["short_span"], adjust=False, min_periods=self.params["short_span"]).mean()
        s = c.ewm(span=self.params["long_span"], adjust=False, min_periods=self.params["long_span"]).mean()
        sig = pd.Series(np.where(f > s, 1.0, self._off), index=df.index)
        return sig.where(s.notna(), 0.0)

    def rules(self):
        p = self.params
        return [f"Compute EMAs (span {p['short_span']} and {p['long_span']}, α = 2/(span+1), recursive, no look-ahead).",
                "Go long when the short EMA is above the long EMA (decided at the close)." ,
                "Otherwise stay flat" + (" or go short." if self.allow_short else "."),
                "Orders are executed on the NEXT bar."]


class Momentum(Strategy):
    type_key = "momentum"
    name = "Momentum"
    hypothesis = "Assets that rose over the lookback window tend to keep rising in the near term."
    SPECS = {
        "lookback": dict(label="Lookback period (days)", type="int", default=126, min=5, max=400, step=1),
        "entry_threshold": dict(label="Entry threshold (return)", type="float", default=0.02, min=0.0, max=1.0, step=0.01),
        "exit_threshold": dict(label="Exit threshold (return)", type="float", default=0.0, min=0.0, max=1.0, step=0.01),
    }
    GRID = {"lookback": [21, 63, 126, 252], "entry_threshold": [0.0, 0.05], "exit_threshold": [0.0]}

    def _validate(self):
        p = self.params
        p["lookback"] = _int("lookback", p["lookback"], 5, 400)
        p["entry_threshold"] = _num("entry_threshold", p["entry_threshold"], 0.0, 1.0)
        p["exit_threshold"] = _num("exit_threshold", p["exit_threshold"], 0.0, 1.0)
        if p["exit_threshold"] > p["entry_threshold"]:
            raise StrategyError("exit_threshold must not exceed entry_threshold")

    def signals(self, df):
        c = df["close"]
        past = (c / c.shift(self.params["lookback"]) - 1.0).to_numpy()
        ent, ext = self.params["entry_threshold"], self.params["exit_threshold"]
        pos = np.zeros(len(past))
        state = 0.0
        for i, r in enumerate(past):
            if np.isnan(r):
                state = 0.0
            elif state == 0.0:
                if r > ent:
                    state = 1.0
                elif self.allow_short and r < -ent:
                    state = -1.0
            elif state == 1.0 and r < ext:
                state = 0.0
            elif state == -1.0 and r > -ext:
                state = 0.0
            pos[i] = state
        return pd.Series(pos, index=df.index)

    def rules(self):
        p = self.params
        return [f"Measure the return over the past {p['lookback']} days (close ÷ close {p['lookback']} days ago − 1).",
                f"Enter long when that return exceeds {p['entry_threshold']:.1%}; exit when it falls below {p['exit_threshold']:.1%}.",
                *(["Mirror rules for shorts (return below the negative threshold)."] if self.allow_short else []),
                "Orders are executed on the NEXT bar."]


class MeanReversion(Strategy):
    type_key = "mean_reversion"
    name = "Mean Reversion (z-score)"
    hypothesis = "Prices far from their recent average are temporary over-reactions that tend to snap back."
    SPECS = {
        "lookback": dict(label="Lookback period (days)", type="int", default=20, min=5, max=250, step=1),
        "entry_threshold": dict(label="Entry z-score", type="float", default=2.0, min=0.5, max=5.0, step=0.1),
        "exit_threshold": dict(label="Exit z-score", type="float", default=0.5, min=0.0, max=4.0, step=0.1),
    }
    GRID = {"lookback": [10, 20, 40], "entry_threshold": [1.5, 2.0, 2.5], "exit_threshold": [0.0, 0.5]}

    def _validate(self):
        p = self.params
        p["lookback"] = _int("lookback", p["lookback"], 5, 250)
        p["entry_threshold"] = _num("entry_threshold", p["entry_threshold"], 0.5, 5.0)
        p["exit_threshold"] = _num("exit_threshold", p["exit_threshold"], 0.0, 4.0)
        if not p["entry_threshold"] > p["exit_threshold"]:
            raise StrategyError("entry_threshold must be greater than exit_threshold")

    def signals(self, df):
        c = df["close"]
        n = self.params["lookback"]
        mean, std = c.rolling(n, min_periods=n).mean(), c.rolling(n, min_periods=n).std(ddof=1)
        z = ((c - mean) / std.where(std > 0)).to_numpy()
        ent, ext = self.params["entry_threshold"], self.params["exit_threshold"]
        pos = np.zeros(len(z))
        state = 0.0
        for i, v in enumerate(z):
            if np.isnan(v):
                state = 0.0
            elif state == 0.0:
                if v < -ent:
                    state = 1.0
                elif self.allow_short and v > ent:
                    state = -1.0
            elif state == 1.0 and v >= -ext:
                state = 0.0
            elif state == -1.0 and v <= ext:
                state = 0.0
            pos[i] = state
        return pd.Series(pos, index=df.index)

    def rules(self):
        p = self.params
        return [f"z-score = (close − {p['lookback']}-day mean) ÷ {p['lookback']}-day standard deviation.",
                f"Enter long when z < −{p['entry_threshold']}; exit when z recovers to ≥ −{p['exit_threshold']}.",
                *([f"Enter short when z > {p['entry_threshold']}; exit when z ≤ {p['exit_threshold']}."] if self.allow_short else []),
                "Orders are executed on the NEXT bar. A zero-variance window gives no signal."]


class BuyAndHold(Strategy):
    type_key = "buy_and_hold"
    name = "Buy and hold (benchmark)"
    hypothesis = "Baseline: own the asset."

    def _validate(self): ...
    def signals(self, df): return pd.Series(1.0, index=df.index)
    def rules(self): return ["Buy at the first opportunity and hold."]


STRATEGY_TYPES: dict[str, type[Strategy]] = {c.type_key: c for c in (SmaCrossover, EmaCrossover, Momentum, MeanReversion)}


def build_strategy(type_key: str, params: dict | None = None, allow_short: bool = False) -> Strategy:
    if type_key not in STRATEGY_TYPES:
        raise StrategyError(f"Unknown strategy type {type_key!r}. Available: {sorted(STRATEGY_TYPES)}")
    return STRATEGY_TYPES[type_key](allow_short=allow_short, **(params or {}))


def expand_grid(grid: dict[str, list]) -> list[dict]:
    keys = list(grid)
    return [dict(zip(keys, c)) for c in product(*(grid[k] for k in keys))] if keys else [{}]


def catalogue() -> list[dict]:
    return [
        {"type": k, "name": c.name, "hypothesis": c.hypothesis, "params": c.SPECS, "grid": c.GRID,
         "rules": c().rules()}
        for k, c in STRATEGY_TYPES.items()
    ]
