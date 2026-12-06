"""Backtesting engine: bar-by-bar simulation with explicit cash and position tracking.

Execution model (no look-ahead)
-------------------------------
The signal for bar t-1 is computed from data up to the CLOSE of bar t-1. It is acted upon at bar t:

* ``next_open``  – fill at the open of bar t.
* ``next_close`` – fill at the close of bar t.

Equity is marked to the close of every bar: ``equity = cash + quantity × close``.

Fills, costs and sizing
-----------------------
* Slippage moves the fill AGAINST the trader: buys at ``px × (1 + s)``, sells at ``px × (1 − s)``.
* Commission = ``|quantity| × fill × commission_rate`` charged on every fill.
* Orders only occur when the target direction changes (enter / exit / flip); positions are NOT rebalanced.
* ``fixed_fraction``: budget = ``position_size × cash`` at the time of entry (0 < size ≤ 1, so no leverage).
* ``fixed_quantity``: ``position_size`` units, capped so notional never exceeds available cash (no leverage).
* Whole units by default (``allow_fractional=False``); a position that cannot afford one unit is skipped.

Limitations (shown to users): no borrow/financing cost on shorts, no taxes, no market impact or partial fills,
no intraday path, daily bars only, fills always assumed possible at the chosen price (no limit-up/down), and
dividends/splits are only handled if the supplied prices are already adjusted.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from app.engines import TRADING_DAYS
from app.engines.risk_engine import compute_metrics, drawdown_series, trade_stats
from app.engines.strategy_engine import BuyAndHold, Strategy

EXECUTIONS = ("next_open", "next_close")
SIZINGS = ("fixed_fraction", "fixed_quantity")


class BacktestError(ValueError):
    pass


@dataclass(frozen=True)
class BacktestConfig:
    initial_capital: float = 100_000.0
    commission_bps: float = 3.0
    slippage_bps: float = 5.0
    execution: str = "next_open"
    position_sizing: str = "fixed_fraction"
    position_size: float = 1.0
    allow_fractional: bool = False
    periods_per_year: int = TRADING_DAYS
    risk_free_rate: float = 0.0

    def __post_init__(self):
        if self.execution not in EXECUTIONS:
            raise BacktestError(f"execution must be one of {EXECUTIONS}")
        if self.position_sizing not in SIZINGS:
            raise BacktestError(f"position_sizing must be one of {SIZINGS}")
        if not self.initial_capital > 0:
            raise BacktestError("initial_capital must be positive")
        if self.commission_bps < 0 or self.slippage_bps < 0:
            raise BacktestError("costs cannot be negative")
        if not self.position_size > 0:
            raise BacktestError("position_size must be positive")
        if self.position_sizing == "fixed_fraction" and self.position_size > 1:
            raise BacktestError("fixed_fraction position_size must be in (0, 1] (no leverage)")

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class BacktestResult:
    frame: pd.DataFrame
    trades: pd.DataFrame
    config: BacktestConfig
    has_benchmark: bool = False

    @property
    def returns(self) -> pd.Series:
        return self.frame["return"]

    def metrics(self, returns: pd.Series | None = None) -> dict[str, float]:
        r = self.returns if returns is None else returns
        bench = self.frame["benchmark_return"] if self.has_benchmark else None
        m = compute_metrics(r, self.config.periods_per_year, self.config.risk_free_rate, bench)
        m["exposure"] = float((self.frame["position_qty"].reindex(r.index) != 0).mean())
        if returns is None:
            m.update(trade_stats(self.trades))
        return m

    def benchmark_metrics(self, returns: pd.Series | None = None) -> dict[str, float]:
        r = self.frame["benchmark_return"] if returns is None else returns
        return compute_metrics(r, self.config.periods_per_year, self.config.risk_free_rate)


def check_frame(df: pd.DataFrame) -> None:
    for c in ("open", "close"):
        if c not in df.columns:
            raise BacktestError(f"Data needs an {c!r} column")
    if len(df) < 3:
        raise BacktestError("Need at least 3 bars to backtest")
    if not df.index.is_monotonic_increasing or df.index.has_duplicates:
        raise BacktestError("Index must be strictly increasing; clean the data first")
    if df[["open", "close"]].isna().any().any() or (df[["open", "close"]] <= 0).any().any():
        raise BacktestError("open/close must be positive and non-missing; clean the data first")


def simulate(df: pd.DataFrame, signal: pd.Series, config: BacktestConfig, build_trades: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Core loop. ``signal`` values must be in {-1, 0, 1}."""
    check_frame(df)
    sig = signal.reindex(df.index).fillna(0.0).to_numpy()
    if not np.isin(sig, (-1.0, 0.0, 1.0)).all():
        raise BacktestError("signals must be in {-1, 0, +1}")

    n = len(df)
    opens, closes = df["open"].to_numpy(float), df["close"].to_numpy(float)
    comm, slip = config.commission_bps / 1e4, config.slippage_bps / 1e4
    cash, qty = float(config.initial_capital), 0.0
    cash_a, qty_a, eq_a = np.empty(n), np.empty(n), np.empty(n)
    trades: list[dict] = []
    ent_i = ent_px = ent_comm = ent_qty = None

    def record(i: int, exit_px: float, exit_comm: float, is_open: bool):
        side = 1 if ent_qty > 0 else -1
        q = abs(ent_qty)
        pnl = side * q * (exit_px - ent_px) - ent_comm - exit_comm
        trades.append({
            "entry_date": df.index[ent_i], "exit_date": df.index[i], "side": "long" if side > 0 else "short",
            "quantity": q, "entry_price": ent_px, "exit_price": exit_px, "commission": ent_comm + exit_comm,
            "pnl": pnl, "return_pct": pnl / (q * ent_px), "bars_held": i - ent_i, "is_open": is_open,
        })

    for t in range(n):
        if t >= 1:
            desired = int(sig[t - 1])  # decided from data up to the close of bar t-1
            current = int(np.sign(qty))
            if desired != current:
                px = opens[t] if config.execution == "next_open" else closes[t]
                if qty != 0:  # exit (sells fill lower, buy-to-cover fills higher)
                    fill = px * (1 - slip * current)
                    fee = abs(qty) * fill * comm
                    cash += qty * fill - fee
                    if build_trades:
                        record(t, fill, fee, False)
                    qty = 0.0
                if desired != 0:  # entry
                    fill = px * (1 + slip * desired)
                    per_unit = fill * (1 + comm)
                    if config.position_sizing == "fixed_fraction":
                        units = config.position_size * cash / per_unit
                    else:
                        units = config.position_size
                    units = min(units, cash / per_unit)  # never exceed cash (no leverage)
                    if not config.allow_fractional:
                        units = float(np.floor(units + 1e-12))
                    if units > 0:
                        qty = desired * units
                        fee = units * fill * comm
                        cash -= qty * fill + fee
                        ent_i, ent_px, ent_comm, ent_qty = t, fill, fee, qty
        cash_a[t], qty_a[t] = cash, qty
        eq_a[t] = cash + qty * closes[t]

    if build_trades and qty != 0:  # mark the still-open trade at the final close (no exit costs applied)
        record(n - 1, closes[-1], 0.0, True)

    eq = pd.Series(eq_a, index=df.index)
    ret = eq.pct_change().fillna(0.0)
    frame = pd.DataFrame(
        {"signal": sig, "position_qty": qty_a, "cash": cash_a, "equity": eq_a, "return": ret, "drawdown": drawdown_series(eq)},
        index=df.index,
    )
    cols = ["entry_date", "exit_date", "side", "quantity", "entry_price", "exit_price", "commission", "pnl", "return_pct", "bars_held", "is_open"]
    return frame, pd.DataFrame(trades, columns=cols)


def run_backtest(df: pd.DataFrame, strategy: Strategy, config: BacktestConfig | None = None,
                 benchmark_df: pd.DataFrame | None = None, build_trades: bool = True) -> BacktestResult:
    """Backtest ``strategy`` on ``df``. Benchmark = buy & hold under identical costs (on ``benchmark_df`` or ``df``)."""
    config = config or BacktestConfig()
    frame, trades = simulate(df, strategy.signals(df), config, build_trades)
    bdf = df if benchmark_df is None else benchmark_df.loc[df.index.min(): df.index.max()]
    bcfg = BacktestConfig(**{**config.to_dict(), "position_sizing": "fixed_fraction", "position_size": 1.0})
    bframe, _ = simulate(bdf, BuyAndHold().signals(bdf), bcfg, build_trades=False)
    # express the benchmark on the strategy's dates (carry the last value over non-trading days of the benchmark)
    beq = bframe["equity"].reindex(df.index, method="ffill").bfill()
    frame["benchmark_equity"] = beq * (config.initial_capital / beq.iloc[0])
    frame["benchmark_return"] = frame["benchmark_equity"].pct_change().fillna(0.0)
    frame["benchmark_drawdown"] = drawdown_series(frame["benchmark_equity"])
    return BacktestResult(frame, trades, config, has_benchmark=True)
