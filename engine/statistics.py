"""Statistical Analysis Engine.

Every function is a thin, well-defined wrapper so each number can be verified by
hand (see ``tests/test_statistics.py``). ``METRIC_EXPLANATIONS`` states what each
metric means and, just as importantly, where it misleads.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

from engine import TRADING_DAYS


def simple_returns(prices: pd.Series) -> pd.Series:
    """r_t = P_t / P_{t-1} - 1"""
    return prices.pct_change().dropna()


def log_returns(prices: pd.Series) -> pd.Series:
    """r_t = ln(P_t / P_{t-1}); additive over time."""
    return np.log(prices).diff().dropna()


def annualised_volatility(returns: pd.Series, periods: int = TRADING_DAYS) -> float:
    """Sample standard deviation (ddof=1) scaled by sqrt(periods)."""
    if len(returns) < 2:
        return float("nan")
    return float(returns.std(ddof=1) * np.sqrt(periods))


def rolling_volatility(returns: pd.Series, window: int = 21, periods: int = TRADING_DAYS) -> pd.Series:
    return returns.rolling(window, min_periods=window).std(ddof=1) * np.sqrt(periods)


def summary_statistics(returns: pd.Series, periods: int = TRADING_DAYS) -> dict[str, float]:
    r = returns.dropna()
    if len(r) == 0:
        raise ValueError("No returns to summarise.")
    return {
        "count": float(len(r)),
        "mean": float(r.mean()),
        "median": float(r.median()),
        "std": float(r.std(ddof=1)) if len(r) > 1 else float("nan"),
        "min": float(r.min()),
        "max": float(r.max()),
        "skewness": float(r.skew()) if len(r) > 2 else float("nan"),
        "excess_kurtosis": float(r.kurt()) if len(r) > 3 else float("nan"),
        "annualised_mean": float(r.mean() * periods),
        "annualised_volatility": annualised_volatility(r, periods),
        "positive_days_pct": float((r > 0).mean()),
    }


def correlation_matrix(returns: pd.DataFrame, method: str = "pearson") -> pd.DataFrame:
    """Pairwise correlation on rows where all series are observed."""
    return returns.dropna().corr(method=method)


def rolling_correlation(a: pd.Series, b: pd.Series, window: int = 63) -> pd.Series:
    return a.rolling(window, min_periods=window).corr(b)


def autocorrelation(returns: pd.Series, max_lag: int = 10) -> pd.Series:
    r = returns.dropna()
    return pd.Series({lag: r.autocorr(lag) for lag in range(1, max_lag + 1)}, name="autocorrelation")


def normality_test(returns: pd.Series) -> dict[str, float]:
    """Jarque-Bera test. A small p-value rejects normality (fat tails/skew)."""
    r = returns.dropna()
    if len(r) < 8:
        raise ValueError("Need at least 8 observations for the Jarque-Bera test.")
    res = sp_stats.jarque_bera(r)
    return {"statistic": float(res.statistic), "p_value": float(res.pvalue)}


def histogram_with_normal(returns: pd.Series, bins: int = 50) -> dict[str, np.ndarray]:
    """Histogram density and the normal curve with the same mean/std (for plotting)."""
    r = returns.dropna().to_numpy()
    density, edges = np.histogram(r, bins=bins, density=True)
    centres = 0.5 * (edges[:-1] + edges[1:])
    mu, sd = r.mean(), r.std(ddof=1)
    return {"centres": centres, "density": density, "normal": sp_stats.norm.pdf(centres, mu, sd)}


METRIC_EXPLANATIONS: dict[str, dict[str, str]] = {
    "mean": {
        "definition": "Average one-period return.",
        "formula": "mean = (1/n) * sum(r_t)",
        "limitation": "Very noisy: the standard error is sigma/sqrt(n), so even years of data cannot pin down expected return precisely.",
    },
    "median": {
        "definition": "Middle one-period return.",
        "formula": "50th percentile of r_t",
        "limitation": "Ignores the size of tail events that dominate risk.",
    },
    "std": {
        "definition": "Dispersion of returns around their mean.",
        "formula": "std = sqrt( sum((r_t - mean)^2) / (n-1) )",
        "limitation": "Treats upside and downside symmetrically and assumes volatility is stable, which it is not.",
    },
    "annualised_volatility": {
        "definition": "Daily standard deviation scaled to a year.",
        "formula": "vol = std * sqrt(252)",
        "limitation": "The sqrt(252) scaling assumes independent daily returns; autocorrelation or volatility clustering breaks it.",
    },
    "skewness": {
        "definition": "Asymmetry of the return distribution.",
        "formula": "E[(r-mean)^3] / std^3",
        "limitation": "Sample skewness is unstable with few observations or extreme outliers.",
    },
    "excess_kurtosis": {
        "definition": "Tail heaviness relative to a normal distribution (0 = normal).",
        "formula": "E[(r-mean)^4] / std^4 - 3",
        "limitation": "Dominated by a handful of extreme days.",
    },
    "correlation": {
        "definition": "Linear co-movement of two return series, between -1 and +1.",
        "formula": "cov(a,b) / (std_a * std_b)",
        "limitation": "Only measures linear dependence and typically rises in crises, exactly when diversification is needed.",
    },
    "jarque_bera": {
        "definition": "Test of whether returns are normally distributed.",
        "formula": "JB = n/6 * (S^2 + K^2/4)",
        "limitation": "With large n it rejects normality for tiny deviations; judge the size of the deviation, not only the p-value.",
    },
}
