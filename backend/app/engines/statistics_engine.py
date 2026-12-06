"""Statistics engine: returns, dispersion, rolling measures, correlation, distribution. Pure functions."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sp

from app.engines import TRADING_DAYS


def simple_returns(prices: pd.Series) -> pd.Series:
    return prices.pct_change().dropna()


def log_returns(prices: pd.Series) -> pd.Series:
    return np.log(prices).diff().dropna()


def cumulative_returns(returns: pd.Series) -> pd.Series:
    """Compounded: prod(1+r) - 1."""
    return (1.0 + returns).cumprod() - 1.0


def annualised_volatility(returns: pd.Series, periods: int = TRADING_DAYS) -> float:
    return float(returns.std(ddof=1) * np.sqrt(periods)) if len(returns) > 1 else float("nan")


def summary(returns: pd.Series, periods: int = TRADING_DAYS) -> dict[str, float]:
    r = returns.dropna()
    if len(r) < 2:
        raise ValueError("Need at least 2 returns.")
    return {
        "count": float(len(r)),
        "mean": float(r.mean()),
        "median": float(r.median()),
        "variance": float(r.var(ddof=1)),
        "std": float(r.std(ddof=1)),
        "min": float(r.min()),
        "max": float(r.max()),
        "skewness": float(r.skew()) if len(r) > 2 else float("nan"),
        "excess_kurtosis": float(r.kurt()) if len(r) > 3 else float("nan"),
        "annualised_mean": float(r.mean() * periods),
        "annualised_volatility": annualised_volatility(r, periods),
        "positive_days_pct": float((r > 0).mean()),
    }


def rolling_mean(s: pd.Series, window: int) -> pd.Series:
    return s.rolling(window, min_periods=window).mean()


def rolling_volatility(returns: pd.Series, window: int, periods: int = TRADING_DAYS) -> pd.Series:
    return returns.rolling(window, min_periods=window).std(ddof=1) * np.sqrt(periods)


def correlation_matrix(returns: pd.DataFrame) -> pd.DataFrame:
    """Pearson correlation on dates where every series is observed."""
    return returns.dropna().corr()


def distribution(returns: pd.Series, bins: int = 40) -> dict:
    r = returns.dropna().to_numpy()
    dens, edges = np.histogram(r, bins=bins, density=True)
    centres = 0.5 * (edges[:-1] + edges[1:])
    mu, sd = r.mean(), r.std(ddof=1)
    jb = sp.jarque_bera(r) if len(r) >= 8 else None
    return {
        "centres": centres.tolist(), "density": dens.tolist(), "normal_density": sp.norm.pdf(centres, mu, sd).tolist(),
        "jarque_bera": None if jb is None else {"statistic": float(jb.statistic), "p_value": float(jb.pvalue)},
    }


EXPLANATIONS = {
    "mean": "Average daily return. Very noisy: its standard error is std/sqrt(n).",
    "median": "Middle daily return; robust to outliers but ignores tail size.",
    "variance": "Average squared deviation from the mean (n-1 denominator). Units are return².",
    "std": "Square root of variance; the typical daily deviation from the mean.",
    "annualised_volatility": "Daily std × sqrt(252). Assumes independent daily returns.",
    "skewness": "Asymmetry. Negative = longer left (loss) tail.",
    "excess_kurtosis": "Tail heaviness relative to a normal distribution (0 = normal).",
    "correlation": "Linear co-movement in [-1,1]; unstable and tends to rise in crises.",
    "cumulative_return": "Compounded return since the start: Π(1+r) − 1.",
    "rolling_volatility": "Annualised std over a moving window; shows volatility clustering.",
}
