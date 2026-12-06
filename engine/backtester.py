"""Backtesting Engine.

Timing model (no look-ahead)
----------------------------
A signal is computed from data up to the **close of bar d**. It is executed on bar
``d+1``:

``execution="next_open"``   fill at the open of bar d+1 (default, most realistic for
                            end-of-day signals). Bar d+1 return is split into the
                            overnight gap (earned by the OLD position) and the
                            open-to-close move (earned by the NEW position).
``execution="next_close"``  fill at the close of bar d+1. Bar d+1 close-to-close
                            return is earned by the OLD position; the new position
                            starts earning from that close.

Both are implemented with one rule: ``position[t] = signal[t-1]`` is the position
held *after* trading on bar t, and ``position[t-1]`` is what was carried into bar t.

Costs
-----
Each unit of turnover (|change in position|; a long->short flip is 2) costs
``commission_bps + slippage_bps`` basis points of equity. Short-borrow fees, financing,
taxes, market impact, partial fills and position sizing are **not** modelled.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from engine import TRADING_DAYS
from engine.risk_engine import (
    compute_risk_metrics,
    drawdown_series,
    trade_statistics,
)
from engine.strategies import BuyAndHold, Strategy

EXECUTION_MODES = ("next_open", "next_close")


@dataclass(frozen=True)
class BacktestConfig:
    initial_capital: float = 100_000.0
    commission_bps: float = 1.0
    slippage_bps: float = 5.0
    execution: str = "next_open"
    periods_per_year: int = TRADING_DAYS
    risk_free_rate: float = 0.0

    def __post_init__(self):
        if self.execution not in EXECUTION_MODES:
            raise ValueError(f"execution must be one of {EXECUTION_MODES}")
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        if self.commission_bps < 0 or self.slippage_bps < 0:
            raise ValueError("costs cannot be negative")

    @property
    def cost_rate(self) -> float:
        """Total proportional cost per unit of turnover."""
        return (self.commission_bps + self.slippage_bps) / 1e4

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class BacktestResult:
    frame: pd.DataFrame
    trades: pd.DataFrame
    config: BacktestConfig
    strategy_name: str
    params: dict
    has_benchmark: bool = False

    @property
    def net_returns(self) -> pd.Series:
        return self.frame["net_return"]

    @property
    def equity(self) -> pd.Series:
        return self.frame["equity"]

    def metrics(self, returns: pd.Series | None = None) -> dict[str, float]:
        """Risk/return metrics (default: whole period) plus exposure and trade stats."""
        r = self.net_returns if returns is None else returns
        bench = self.frame["benchmark_return"].reindex(r.index) if self.has_benchmark else None
        m = compute_risk_metrics(
            r, self.config.periods_per_year, self.config.risk_free_rate, benchmark_returns=bench
        )
        m["exposure"] = float((self.frame["position"].reindex(r.index) != 0).mean())
        m["annual_turnover"] = float(
            self.frame["turnover"].reindex(r.index).mean() * self.config.periods_per_year
        )
        if returns is None:
            m.update(trade_statistics(self.trades))
        return m

    def benchmark_metrics(self, returns: pd.Series | None = None) -> dict[str, float]:
        if not self.has_benchmark:
            raise ValueError("This result was produced without a benchmark.")
        r = self.frame["benchmark_return"] if returns is None else returns
        return compute_risk_metrics(r, self.config.periods_per_year, self.config.risk_free_rate)


def _check_frame(df: pd.DataFrame) -> None:
    for col in ("open", "close"):
        if col not in df.columns:
            raise ValueError(f"DataFrame needs an {col!r} column")
    if len(df) < 3:
        raise ValueError("Need at least 3 bars to backtest")
    if not df.index.is_monotonic_increasing or df.index.has_duplicates:
        raise ValueError("Index must be strictly increasing; clean the data first (engine.data_engine.clean_ohlcv)")
    if df[["open", "close"]].isna().any().any() or (df[["open", "close"]] <= 0).any().any():
        raise ValueError("open/close must be positive and non-missing; clean the data first")


def _build_trades(
    df: pd.DataFrame, position: pd.Series, config: BacktestConfig
) -> pd.DataFrame:
    """Round-trip trade list from position changes, using actual fill prices.

    ``position[t]`` is the position after trading on bar t at the bar's fill price
    (open or close, depending on ``execution``). Fills are worsened by slippage.
    Open trades are marked to the final close and flagged ``is_open``.
    """
    fill = df["open"] if config.execution == "next_open" else df["close"]
    slip = config.slippage_bps / 1e4
    comm = config.commission_bps / 1e4
    pos = position.to_numpy()
    prices = fill.to_numpy()
    dates = df.index

    rows = []
    side = 0
    entry_i = entry_px = None

    def close_trade(i: int, exit_px: float, is_open: bool):
        gross = side * (exit_px / entry_px - 1.0)
        cost = comm if is_open else 2 * comm
        rows.append(
            {
                "entry_date": dates[entry_i],
                "exit_date": dates[i],
                "side": "long" if side > 0 else "short",
                "entry_price": entry_px,
                "exit_price": exit_px,
                "bars_held": i - entry_i,
                "return": gross - cost,
                "is_open": is_open,
            }
        )

    prev = 0.0
    for i in range(len(pos)):
        cur = pos[i]
        if cur != prev:
            if side != 0:  # exit: long sells below price, short buys above
                close_trade(i, prices[i] * (1 - slip * side), False)
                side = 0
            if cur != 0:
                side = int(np.sign(cur))
                entry_i = i
                entry_px = prices[i] * (1 + slip * side)  # long buys above, short sells below
        prev = cur
    if side != 0:
        close_trade(len(pos) - 1, float(df["close"].iloc[-1]), True)

    cols = ["entry_date", "exit_date", "side", "entry_price", "exit_price", "bars_held", "return", "is_open"]
    return pd.DataFrame(rows, columns=cols)


def run_backtest_from_signals(
    df: pd.DataFrame,
    signal: pd.Series,
    config: BacktestConfig | None = None,
    compute_trades: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Core simulation. Returns ``(frame, trades)``."""
    config = config or BacktestConfig()
    _check_frame(df)
    sig = signal.reindex(df.index).fillna(0.0)
    if not sig.isin([-1.0, 0.0, 1.0]).all():
        raise ValueError("signals must be in {-1, 0, +1}")

    position = sig.shift(1).fillna(0.0)  # held after trading on bar t
    carried = position.shift(1).fillna(0.0)  # carried into bar t
    turnover = (position - carried).abs()

    open_, close = df["open"], df["close"]
    prev_close = close.shift(1)
    if config.execution == "next_open":
        gap = (open_ / prev_close - 1.0).fillna(0.0)
        intraday = close / open_ - 1.0
        gross = (1.0 + carried * gap) * (1.0 + position * intraday) - 1.0
    else:
        gross = carried * (close / prev_close - 1.0).fillna(0.0)

    cost = turnover * config.cost_rate
    net = (gross - cost).clip(lower=-1.0)
    equity = config.initial_capital * (1.0 + net).cumprod()

    frame = pd.DataFrame(
        {
            "signal": sig,
            "position": position,
            "turnover": turnover,
            "gross_return": gross,
            "cost": cost,
            "net_return": net,
            "equity": equity,
            "drawdown": drawdown_series(equity),
        },
        index=df.index,
    )
    trades = _build_trades(df, position, config) if compute_trades else pd.DataFrame()
    return frame, trades


def run_backtest(
    df: pd.DataFrame,
    strategy: Strategy,
    config: BacktestConfig | None = None,
    with_benchmark: bool = True,
    compute_trades: bool = True,
) -> BacktestResult:
    """Backtest *strategy* on *df*; the benchmark is buy-and-hold under identical costs/timing."""
    config = config or BacktestConfig()
    frame, trades = run_backtest_from_signals(df, strategy.signals(df), config, compute_trades)
    if with_benchmark:
        bframe, _ = run_backtest_from_signals(df, BuyAndHold().signals(df), config, compute_trades=False)
        frame["benchmark_return"] = bframe["net_return"]
        frame["benchmark_equity"] = bframe["equity"]
        frame["benchmark_drawdown"] = bframe["drawdown"]
    return BacktestResult(
        frame=frame,
        trades=trades,
        config=config,
        strategy_name=strategy.name,
        params=strategy.params(),
        has_benchmark=with_benchmark,
    )
