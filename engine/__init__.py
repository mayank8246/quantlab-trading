"""QUANTLAB research engine.

Modules
-------
data_engine   Load, validate and clean OHLCV data (raw data is never modified).
statistics    Returns, volatility, correlations and metric explanations.
strategies    Transparent rule-based strategies (hypotheses, not guarantees).
backtester    Bar-by-bar simulation with costs, slippage and no look-ahead.
risk_engine   Drawdown, Sharpe, Sortino, VaR and trade statistics.
validation    Out-of-sample split, walk-forward validation, causality checks.
experiment    Orchestrates one reproducible, recorded research run.
reports       Markdown / PDF experiment reports.
"""

TRADING_DAYS = 252
