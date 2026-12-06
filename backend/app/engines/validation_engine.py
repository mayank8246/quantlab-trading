"""Out-of-sample testing, walk-forward validation and causality (look-ahead) checks.

Parameters are ALWAYS selected on a training window only; performance is reported on data never used to choose them.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.engines.backtesting_engine import BacktestConfig, BacktestError, run_backtest, simulate
from app.engines.risk_engine import compute_metrics
from app.engines.strategy_engine import STRATEGY_TYPES, Strategy, StrategyError, build_strategy, expand_grid

SELECTION_METRICS = ("sharpe", "cagr", "calmar", "sortino", "total_return")


def _score(returns: pd.Series, metric: str, cfg: BacktestConfig) -> float:
    if metric not in SELECTION_METRICS:
        raise BacktestError(f"metric must be one of {SELECTION_METRICS}")
    v = compute_metrics(returns, cfg.periods_per_year, cfg.risk_free_rate)[metric]
    return -np.inf if v != v else v


def check_causality(strategy: Strategy, df: pd.DataFrame, probes: int = 12, min_bars: int = 5) -> list[int]:
    """Positions where signals on a truncated history differ from the full-history signals (empty = causal)."""
    full = strategy.signals(df)
    bad = []
    for k in np.unique(np.linspace(min_bars, len(df), probes).astype(int)):
        if not np.array_equal(strategy.signals(df.iloc[:k]).to_numpy(), full.iloc[:k].to_numpy()):
            bad.append(int(k))
    return bad


def optimise(df: pd.DataFrame, type_key: str, grid: dict, cfg: BacktestConfig, metric: str, allow_short: bool) -> pd.DataFrame:
    rows = []
    for params in expand_grid(grid):
        try:
            strat = build_strategy(type_key, params, allow_short)
        except StrategyError:
            continue
        frame, _ = simulate(df, strat.signals(df), cfg, build_trades=False)
        rows.append({**params, "score": _score(frame["return"], metric, cfg)})
    if not rows:
        raise BacktestError("No valid parameter combination in the search grid.")
    return pd.DataFrame(rows).sort_values("score", ascending=False, kind="stable").reset_index(drop=True)


def _best(table: pd.DataFrame, type_key: str) -> dict:
    specs = STRATEGY_TYPES[type_key].SPECS
    row = table.iloc[0].drop("score").to_dict()
    return {k: (int(v) if specs[k]["type"] == "int" else float(v)) for k, v in row.items()}


@dataclass
class OutOfSample:
    params: dict
    split_date: pd.Timestamp
    grid_table: pd.DataFrame


def select_on_train(df: pd.DataFrame, type_key: str, grid: dict, cfg: BacktestConfig, test_fraction: float,
                    metric: str, allow_short: bool) -> OutOfSample:
    if not 0.05 <= test_fraction <= 0.7:
        raise BacktestError("test_fraction must be between 0.05 and 0.7")
    split = int(len(df) * (1 - test_fraction))
    if split < 30 or len(df) - split < 30:
        raise BacktestError("Not enough data for a train/test split (need >= 30 bars each).")
    table = optimise(df.iloc[:split], type_key, grid, cfg, metric, allow_short)  # training data only
    return OutOfSample(_best(table, type_key), df.index[split], table)


@dataclass
class WalkForward:
    windows: pd.DataFrame
    oos_returns: pd.Series
    benchmark_oos_returns: pd.Series


def walk_forward(df: pd.DataFrame, type_key: str, grid: dict, cfg: BacktestConfig, train_bars: int = 504, test_bars: int = 126,
                 metric: str = "sharpe", anchored: bool = False, allow_short: bool = False) -> WalkForward:
    if min(train_bars, test_bars) < 20:
        raise BacktestError("train_bars and test_bars must each be >= 20")
    rows, oos, bench = [], [], []
    start = 0
    while start + train_bars + test_bars <= len(df):
        lo, hi = (0 if anchored else start), start + train_bars
        end = hi + test_bars
        table = optimise(df.iloc[lo:hi], type_key, grid, cfg, metric, allow_short)
        best = _best(table, type_key)
        res = run_backtest(df.iloc[lo:end], build_strategy(type_key, best, allow_short), cfg, build_trades=False)
        r, b = res.returns.iloc[hi - lo:], res.frame["benchmark_return"].iloc[hi - lo:]
        oos.append(r)
        bench.append(b)
        rows.append({"train_start": df.index[lo], "train_end": df.index[hi - 1], "test_start": df.index[hi], "test_end": df.index[end - 1],
                     **{f"param_{k}": v for k, v in best.items()}, "in_sample_score": float(table.iloc[0]["score"]),
                     "oos_return": float((1 + r).prod() - 1), "benchmark_oos_return": float((1 + b).prod() - 1)})
        start += test_bars
    if not rows:
        raise BacktestError("Data too short for even one walk-forward window.")
    return WalkForward(pd.DataFrame(rows), pd.concat(oos), pd.concat(bench))
