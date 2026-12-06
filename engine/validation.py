"""Validation: out-of-sample testing, walk-forward validation and causality checks.

Why this exists
---------------
Choosing strategy parameters by looking at the whole history and then reporting the
result on that same history is *overfitting*: the number is optimistic by
construction. Here parameters are always selected on a training window only, and
performance is reported on data that was never used to choose them.

Causality (look-ahead) is verified empirically: ``check_causality`` recomputes the
signal on truncated histories and requires the answers to match the full-history
run bar by bar. A strategy that peeks into the future fails this test.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from engine.backtester import BacktestConfig, run_backtest, run_backtest_from_signals
from engine.risk_engine import compute_risk_metrics
from engine.strategies import Strategy, expand_grid

SELECTION_METRICS = ("sharpe", "cagr", "calmar", "sortino", "total_return")


def _metric_value(returns: pd.Series, metric: str, config: BacktestConfig) -> float:
    if metric not in SELECTION_METRICS:
        raise ValueError(f"metric must be one of {SELECTION_METRICS}")
    v = compute_risk_metrics(returns, config.periods_per_year, config.risk_free_rate)[metric]
    return -np.inf if v != v else v  # NaN never wins


def check_causality(
    strategy: Strategy, df: pd.DataFrame, n_probes: int = 12, min_bars: int = 5
) -> list[int]:
    """Return the probe positions where signals differ between truncated and full runs.

    An empty list means the strategy only used past information at every probe.
    """
    full = strategy.signals(df)
    probes = np.unique(np.linspace(min_bars, len(df), n_probes).astype(int))
    bad = []
    for k in probes:
        trunc = strategy.signals(df.iloc[:k])
        if not np.array_equal(trunc.to_numpy(), full.iloc[:k].to_numpy()):
            bad.append(int(k))
    return bad


def optimise(
    df: pd.DataFrame,
    strategy_cls: type[Strategy],
    grid: dict[str, list],
    config: BacktestConfig,
    metric: str = "sharpe",
    allow_short: bool = False,
) -> pd.DataFrame:
    """Backtest every valid parameter combination on *df*; best first.

    Invalid combinations (e.g. fast >= slow) are skipped. Raises if none are valid.
    """
    rows = []
    for params in expand_grid(grid):
        try:
            strat = strategy_cls(**params, allow_short=allow_short)
        except ValueError:
            continue
        frame, _ = run_backtest_from_signals(df, strat.signals(df), config, compute_trades=False)
        rows.append({**params, "score": _metric_value(frame["net_return"], metric, config)})
    if not rows:
        raise ValueError("No valid parameter combination in the grid.")
    out = pd.DataFrame(rows).sort_values("score", ascending=False, kind="stable").reset_index(drop=True)
    return out


def _best_params(table: pd.DataFrame) -> dict:
    row = table.iloc[0].drop("score").to_dict()
    return {k: (int(v) if float(v).is_integer() and k in ("fast", "slow", "lookback", "skip") else v) for k, v in row.items()}


@dataclass
class OutOfSampleResult:
    best_params: dict
    split_date: pd.Timestamp
    train_metrics: dict
    test_metrics: dict
    benchmark_test_metrics: dict
    grid_table: pd.DataFrame
    test_returns: pd.Series
    benchmark_test_returns: pd.Series


def out_of_sample_test(
    df: pd.DataFrame,
    strategy_cls: type[Strategy],
    grid: dict[str, list],
    config: BacktestConfig | None = None,
    test_fraction: float = 0.3,
    metric: str = "sharpe",
    allow_short: bool = False,
) -> OutOfSampleResult:
    """Select parameters on the first ``1 - test_fraction`` of data, evaluate on the rest."""
    config = config or BacktestConfig()
    if not 0.05 <= test_fraction <= 0.7:
        raise ValueError("test_fraction should be between 0.05 and 0.7")
    split = int(len(df) * (1 - test_fraction))
    if split < 30 or len(df) - split < 30:
        raise ValueError("Not enough data for a train/test split (need >= 30 bars each).")

    table = optimise(df.iloc[:split], strategy_cls, grid, config, metric, allow_short)  # train only
    best = _best_params(table)
    strat = strategy_cls(**best, allow_short=allow_short)

    # Signals are causal, so the full-history run reproduces what a live run would have done;
    # the test slice starts with indicators already warmed up from the training period.
    result = run_backtest(df, strat, config, compute_trades=False)
    train_r = result.net_returns.iloc[:split]
    test_r = result.net_returns.iloc[split:]
    bench_test = result.frame["benchmark_return"].iloc[split:]
    return OutOfSampleResult(
        best_params=best,
        split_date=df.index[split],
        train_metrics=compute_risk_metrics(train_r, config.periods_per_year, config.risk_free_rate),
        test_metrics=compute_risk_metrics(test_r, config.periods_per_year, config.risk_free_rate),
        benchmark_test_metrics=compute_risk_metrics(bench_test, config.periods_per_year, config.risk_free_rate),
        grid_table=table,
        test_returns=test_r,
        benchmark_test_returns=bench_test,
    )


@dataclass
class WalkForwardResult:
    windows: pd.DataFrame
    oos_returns: pd.Series
    oos_metrics: dict
    benchmark_oos_returns: pd.Series
    benchmark_oos_metrics: dict


def walk_forward(
    df: pd.DataFrame,
    strategy_cls: type[Strategy],
    grid: dict[str, list],
    config: BacktestConfig | None = None,
    train_bars: int = 504,
    test_bars: int = 126,
    step_bars: int | None = None,
    metric: str = "sharpe",
    anchored: bool = False,
    allow_short: bool = False,
) -> WalkForwardResult:
    """Rolling (or anchored) re-optimisation. Reports only stitched out-of-sample returns.

    For each window: pick parameters on the training bars, then trade the following
    ``test_bars`` with those frozen parameters. Test windows never overlap when
    ``step_bars == test_bars`` (default), so every bar is evaluated at most once.
    """
    config = config or BacktestConfig()
    step = step_bars or test_bars
    if min(train_bars, test_bars, step) < 20:
        raise ValueError("train_bars, test_bars and step_bars must each be >= 20")

    rows, oos_parts, bench_parts = [], [], []
    start = 0
    while start + train_bars + test_bars <= len(df):
        tr_lo = 0 if anchored else start
        tr_hi = start + train_bars
        te_hi = tr_hi + test_bars

        table = optimise(df.iloc[tr_lo:tr_hi], strategy_cls, grid, config, metric, allow_short)
        best = _best_params(table)
        strat = strategy_cls(**best, allow_short=allow_short)

        window_df = df.iloc[tr_lo:te_hi]
        res = run_backtest(window_df, strat, config, compute_trades=False)
        test_r = res.net_returns.iloc[tr_hi - tr_lo:]
        bench_r = res.frame["benchmark_return"].iloc[tr_hi - tr_lo:]
        oos_parts.append(test_r)
        bench_parts.append(bench_r)
        rows.append(
            {
                "train_start": df.index[tr_lo],
                "train_end": df.index[tr_hi - 1],
                "test_start": df.index[tr_hi],
                "test_end": df.index[te_hi - 1],
                **{f"param_{k}": v for k, v in best.items()},
                "in_sample_score": float(table.iloc[0]["score"]),
                "oos_score": _metric_value(test_r, metric, config),
                "oos_return": float((1 + test_r).prod() - 1),
                "benchmark_oos_return": float((1 + bench_r).prod() - 1),
            }
        )
        start += step

    if not rows:
        raise ValueError("Data too short for even one walk-forward window.")
    oos = pd.concat(oos_parts)
    bench = pd.concat(bench_parts)
    if oos.index.has_duplicates:
        raise ValueError("Overlapping test windows: set step_bars >= test_bars.")
    return WalkForwardResult(
        windows=pd.DataFrame(rows),
        oos_returns=oos,
        oos_metrics=compute_risk_metrics(oos, config.periods_per_year, config.risk_free_rate),
        benchmark_oos_returns=bench,
        benchmark_oos_metrics=compute_risk_metrics(bench, config.periods_per_year, config.risk_free_rate),
    )
