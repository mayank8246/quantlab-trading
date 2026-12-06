"""Risk Analysis Engine.

All metrics take a series of *periodic simple returns*. Assumptions are explicit:

* ``periods`` = number of return periods per year (252 for daily bars).
* ``rf`` is an **annual** risk-free rate, converted to per-period as ``rf / periods``.
* Sharpe/Sortino use the arithmetic mean of excess returns and annualise by
  ``sqrt(periods)``. This assumes i.i.d. returns and is optimistic for strategies
  with autocorrelated or fat-tailed returns.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from engine import TRADING_DAYS

_EPS = 1e-12


def equity_from_returns(returns: pd.Series, start: float = 1.0) -> pd.Series:
    return start * (1.0 + returns.fillna(0.0)).cumprod()


def drawdown_series(equity: pd.Series) -> pd.Series:
    """Fractional decline from the running peak (<= 0)."""
    peak = equity.cummax()
    return equity / peak - 1.0


def max_drawdown(equity: pd.Series) -> float:
    if len(equity) == 0:
        return float("nan")
    return float(drawdown_series(equity).min())


def max_drawdown_duration(equity: pd.Series) -> int:
    """Longest run of consecutive bars spent below a previous peak."""
    underwater = (drawdown_series(equity) < 0).to_numpy()
    longest = current = 0
    for flag in underwater:
        current = current + 1 if flag else 0
        longest = max(longest, current)
    return int(longest)


def sharpe_ratio(returns: pd.Series, rf: float = 0.0, periods: int = TRADING_DAYS) -> float:
    r = returns.dropna()
    if len(r) < 2:
        return float("nan")
    sd = r.std(ddof=1)
    if sd < _EPS:
        return float("nan")
    return float((r.mean() - rf / periods) / sd * np.sqrt(periods))


def sortino_ratio(returns: pd.Series, rf: float = 0.0, periods: int = TRADING_DAYS) -> float:
    """Excess return over downside deviation (target = per-period risk-free rate)."""
    r = returns.dropna()
    if len(r) < 2:
        return float("nan")
    target = rf / periods
    downside = np.minimum(r - target, 0.0)
    dd = np.sqrt(np.mean(downside**2))
    if dd < _EPS:
        return float("nan")
    return float((r.mean() - target) / dd * np.sqrt(periods))


def historical_var_cvar(returns: pd.Series, level: float = 0.95) -> tuple[float, float]:
    """Historical one-period VaR and CVaR, reported as positive loss fractions."""
    r = returns.dropna()
    if len(r) == 0:
        return float("nan"), float("nan")
    q = np.quantile(r, 1.0 - level)
    tail = r[r <= q]
    return float(-q), float(-tail.mean())


def compute_risk_metrics(
    returns: pd.Series,
    periods: int = TRADING_DAYS,
    rf: float = 0.0,
    benchmark_returns: pd.Series | None = None,
    var_level: float = 0.95,
) -> dict[str, float]:
    """Full risk/return summary for a periodic return series."""
    r = returns.dropna()
    n = len(r)
    if n == 0:
        raise ValueError("Empty return series.")
    equity = equity_from_returns(r)
    total = float(equity.iloc[-1] - 1.0)
    if total <= -1.0:
        cagr = -1.0
    else:
        cagr = float((1.0 + total) ** (periods / n) - 1.0)
    vol = float(r.std(ddof=1) * np.sqrt(periods)) if n > 1 else float("nan")
    mdd = max_drawdown(pd.concat([pd.Series([1.0]), equity], ignore_index=True))
    var, cvar = historical_var_cvar(r, var_level)

    out = {
        "total_return": total,
        "cagr": cagr,
        "annualised_volatility": vol,
        "sharpe": sharpe_ratio(r, rf, periods),
        "sortino": sortino_ratio(r, rf, periods),
        "max_drawdown": mdd,
        "max_drawdown_duration_bars": float(max_drawdown_duration(equity)),
        "calmar": float(cagr / abs(mdd)) if mdd < 0 else float("nan"),
        f"var_{int(var_level * 100)}": var,
        f"cvar_{int(var_level * 100)}": cvar,
        "best_period": float(r.max()),
        "worst_period": float(r.min()),
        "positive_periods_pct": float((r > 0).mean()),
        "skewness": float(r.skew()) if n > 2 else float("nan"),
        "excess_kurtosis": float(r.kurt()) if n > 3 else float("nan"),
        "n_periods": float(n),
    }

    if benchmark_returns is not None:
        b = benchmark_returns.reindex(r.index).dropna()
        a = r.reindex(b.index)
        if len(b) > 2 and b.var(ddof=1) > _EPS:
            beta = float(np.cov(a, b, ddof=1)[0, 1] / b.var(ddof=1))
            rf_p = rf / periods
            alpha = float((a.mean() - rf_p - beta * (b.mean() - rf_p)) * periods)
            out.update(
                beta=beta,
                alpha_annualised=alpha,
                correlation_with_benchmark=(
                    float(np.corrcoef(a, b)[0, 1]) if a.std(ddof=1) > _EPS else float("nan")
                ),
            )
        else:
            out.update(beta=float("nan"), alpha_annualised=float("nan"), correlation_with_benchmark=float("nan"))
    return out


def trade_statistics(trades: pd.DataFrame) -> dict[str, float]:
    """Summary of *closed* trades (open trades are excluded from win-rate etc.)."""
    closed = trades[~trades["is_open"]] if len(trades) else trades
    n = len(closed)
    if n == 0:
        return {
            "n_trades": 0.0,
            "win_rate": float("nan"),
            "avg_trade_return": float("nan"),
            "avg_win": float("nan"),
            "avg_loss": float("nan"),
            "profit_factor": float("nan"),
            "avg_bars_held": float("nan"),
        }
    ret = closed["return"].to_numpy()
    wins, losses = ret[ret > 0], ret[ret < 0]
    gross_loss = -losses.sum()
    if gross_loss > 0:
        pf = float(wins.sum() / gross_loss)
    else:
        pf = float("inf") if wins.sum() > 0 else float("nan")
    return {
        "n_trades": float(n),
        "win_rate": float((ret > 0).mean()),
        "avg_trade_return": float(ret.mean()),
        "avg_win": float(wins.mean()) if len(wins) else float("nan"),
        "avg_loss": float(losses.mean()) if len(losses) else float("nan"),
        "profit_factor": pf,
        "avg_bars_held": float(closed["bars_held"].mean()),
    }


RISK_NOTES = [
    "Returns are simple periodic returns; annualisation uses 252 trading days.",
    "Sharpe and Sortino assume i.i.d. returns; fat tails and autocorrelation make them look better than reality.",
    "Maximum drawdown is a single historical path: the true worst case is unknown and is usually worse than any observed.",
    "Historical VaR/CVaR assume the past distribution of returns describes the future.",
    "Costs/slippage are simple proportional estimates; real execution can be much worse in stressed markets.",
    "Results are in-sample or out-of-sample estimates on one history, not forecasts of future performance.",
]


def risk_commentary(metrics: dict[str, float], benchmark: dict[str, float] | None = None) -> list[str]:
    """Rule-based plain-English observations about a metric dictionary."""
    notes: list[str] = []
    mdd = metrics.get("max_drawdown", float("nan"))
    if mdd == mdd:
        if mdd <= -0.30:
            notes.append(f"Severe drawdown of {mdd:.1%}: most investors would struggle to hold through this.")
        elif mdd <= -0.15:
            notes.append(f"Material drawdown of {mdd:.1%}; check how long recovery took.")
        else:
            notes.append(f"Drawdown was contained at {mdd:.1%} on this sample.")
    sh = metrics.get("sharpe", float("nan"))
    if sh == sh:
        if sh < 0:
            notes.append(f"Negative Sharpe ({sh:.2f}): returns did not compensate for volatility.")
        elif sh < 0.5:
            notes.append(f"Low Sharpe ({sh:.2f}): weak risk-adjusted return, likely indistinguishable from noise.")
        elif sh > 2.0:
            notes.append(f"Very high Sharpe ({sh:.2f}): treat with suspicion; look for look-ahead bias, overfitting or unrealistic costs.")
        else:
            notes.append(f"Moderate Sharpe ({sh:.2f}); test significance and out-of-sample stability before trusting it.")
    kurt = metrics.get("excess_kurtosis", float("nan"))
    if kurt == kurt and kurt > 3:
        notes.append(f"Fat tails (excess kurtosis {kurt:.1f}): volatility-based measures understate extreme-loss risk.")
    if benchmark is not None:
        diff = metrics.get("cagr", float("nan")) - benchmark.get("cagr", float("nan"))
        if diff == diff:
            word = "outperformed" if diff > 0 else "underperformed"
            notes.append(f"The strategy {word} the benchmark by {abs(diff):.1%} per year (CAGR) on this sample.")
    return notes
