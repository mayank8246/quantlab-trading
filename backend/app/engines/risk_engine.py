"""Risk engine. Inputs are periodic SIMPLE returns.

Conventions (documented in the UI as well):
* ``periods`` = bars per year (252 for daily).
* ``rf`` = ANNUAL risk-free rate; per-period rate = rf / periods.
* Sharpe = (mean(r) − rf_p) / std(r, ddof=1) × √periods ; Sortino uses downside deviation √mean(min(r − rf_p, 0)²).
* CAGR = (1 + total)^(periods/n) − 1 ; Calmar = CAGR / |max drawdown| (max drawdown measured from the starting value).
* Beta = cov(r, benchmark) / var(benchmark). Alpha is annualised Jensen's alpha.
* VaR / Expected Shortfall are HISTORICAL, one-period, reported as positive loss fractions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.engines import TRADING_DAYS

_EPS = 1e-12


def equity_from_returns(r: pd.Series, start: float = 1.0) -> pd.Series:
    return start * (1.0 + r.fillna(0.0)).cumprod()


def drawdown_series(equity: pd.Series) -> pd.Series:
    return equity / equity.cummax() - 1.0


def max_drawdown(equity: pd.Series) -> float:
    return float(drawdown_series(equity).min()) if len(equity) else float("nan")


def max_drawdown_duration(equity: pd.Series) -> int:
    longest = cur = 0
    for under in (drawdown_series(equity) < 0).to_numpy():
        cur = cur + 1 if under else 0
        longest = max(longest, cur)
    return int(longest)


def sharpe_ratio(r: pd.Series, rf: float = 0.0, periods: int = TRADING_DAYS) -> float:
    r = r.dropna()
    if len(r) < 2 or r.std(ddof=1) < _EPS:
        return float("nan")
    return float((r.mean() - rf / periods) / r.std(ddof=1) * np.sqrt(periods))


def sortino_ratio(r: pd.Series, rf: float = 0.0, periods: int = TRADING_DAYS) -> float:
    r = r.dropna()
    if len(r) < 2:
        return float("nan")
    t = rf / periods
    dd = np.sqrt(np.mean(np.minimum(r - t, 0.0) ** 2))
    return float((r.mean() - t) / dd * np.sqrt(periods)) if dd >= _EPS else float("nan")


def var_es(r: pd.Series, level: float = 0.95) -> tuple[float, float]:
    r = r.dropna()
    if len(r) == 0:
        return float("nan"), float("nan")
    q = np.quantile(r, 1 - level)
    return float(-q), float(-r[r <= q].mean())


def monthly_returns(returns: pd.Series) -> list[dict]:
    """Compounded return per calendar month: [{year, month, return}]."""
    if len(returns) == 0:
        return []
    m = (1 + returns.fillna(0)).groupby([returns.index.year, returns.index.month]).prod() - 1
    return [{"year": int(y), "month": int(mo), "return": float(v)} for (y, mo), v in m.items()]


def compute_metrics(returns: pd.Series, periods: int = TRADING_DAYS, rf: float = 0.0,
                    benchmark: pd.Series | None = None, level: float = 0.95) -> dict[str, float]:
    r = returns.dropna()
    n = len(r)
    if n == 0:
        raise ValueError("Empty return series.")
    eq = equity_from_returns(r)
    total = float(eq.iloc[-1] - 1)
    cagr = -1.0 if total <= -1 else float((1 + total) ** (periods / n) - 1)
    mdd = max_drawdown(pd.concat([pd.Series([1.0]), eq], ignore_index=True))
    var, es = var_es(r, level)
    out = {
        "total_return": total, "cagr": cagr,
        "annualised_volatility": float(r.std(ddof=1) * np.sqrt(periods)) if n > 1 else float("nan"),
        "sharpe": sharpe_ratio(r, rf, periods), "sortino": sortino_ratio(r, rf, periods),
        "max_drawdown": mdd, "max_drawdown_duration_bars": float(max_drawdown_duration(eq)),
        "calmar": float(cagr / abs(mdd)) if mdd < 0 else float("nan"),
        "var_95": var, "expected_shortfall_95": es,
        "best_period": float(r.max()), "worst_period": float(r.min()),
        "positive_periods_pct": float((r > 0).mean()),
        "skewness": float(r.skew()) if n > 2 else float("nan"),
        "excess_kurtosis": float(r.kurt()) if n > 3 else float("nan"),
        "n_periods": float(n),
    }
    if benchmark is not None:
        b = benchmark.reindex(r.index).dropna()
        a = r.reindex(b.index)
        if len(b) > 2 and b.var(ddof=1) > _EPS:
            beta = float(np.cov(a, b, ddof=1)[0, 1] / b.var(ddof=1))
            rfp = rf / periods
            out["beta"] = beta
            out["alpha_annualised"] = float((a.mean() - rfp - beta * (b.mean() - rfp)) * periods)
            out["correlation_with_benchmark"] = float(np.corrcoef(a, b)[0, 1]) if a.std(ddof=1) > _EPS else float("nan")
        else:
            out.update(beta=float("nan"), alpha_annualised=float("nan"), correlation_with_benchmark=float("nan"))
    return out


def trade_stats(trades: pd.DataFrame) -> dict[str, float]:
    closed = trades[~trades["is_open"]] if len(trades) else trades
    if len(closed) == 0:
        return {k: float("nan") for k in ("win_rate", "avg_trade_return", "profit_factor", "avg_bars_held")} | {"n_trades": 0.0}
    ret, pnl = closed["return_pct"].to_numpy(), closed["pnl"].to_numpy()
    gp, gl = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    return {
        "n_trades": float(len(closed)), "win_rate": float((pnl > 0).mean()), "avg_trade_return": float(ret.mean()),
        "profit_factor": float(gp / gl) if gl > 0 else (float("inf") if gp > 0 else float("nan")),
        "avg_bars_held": float(closed["bars_held"].mean()),
    }


ASSUMPTIONS = [
    "Simple periodic returns; annualisation uses 252 trading days.",
    "Risk-free rate is an ANNUAL rate supplied by the user (Settings); per-period rate = rf/252.",
    "Sharpe/Sortino assume i.i.d. returns; fat tails and autocorrelation make them look better than reality.",
    "Maximum drawdown is one historical path; the true worst case is unknown and usually worse.",
    "VaR / Expected Shortfall are historical (empirical) and assume the past distribution describes the future.",
    "Beta is estimated by OLS against the chosen benchmark over the same dates.",
    "These are SIMULATED historical results, not actual trading performance and not a forecast.",
]
