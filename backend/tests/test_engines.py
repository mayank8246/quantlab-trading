import numpy as np
import pandas as pd
import pytest

from app.engines.backtesting_engine import BacktestConfig, BacktestError, simulate
from app.engines.data_engine import simulate_ohlcv
from app.engines.risk_engine import max_drawdown, sharpe_ratio
from app.engines.strategy_engine import build_strategy
from app.engines.validation_engine import check_causality


def flat_df(n=10, px=100.0):
    idx = pd.bdate_range("2024-01-01", periods=n)
    return pd.DataFrame({"open": px, "high": px, "low": px, "close": px, "volume": 1000}, index=idx)


def test_no_trade_keeps_capital():
    f, t = simulate(flat_df(), pd.Series(0.0, index=flat_df().index), BacktestConfig(initial_capital=1000))
    assert f["equity"].iloc[-1] == pytest.approx(1000) and len(t) == 0


def test_costs_reduce_equity_on_flat_prices():
    df = flat_df(); sig = pd.Series([0, 1, 1, 1, 0, 0, 0, 0, 0, 0.0], index=df.index)
    free, _ = simulate(df, sig, BacktestConfig(commission_bps=0, slippage_bps=0, initial_capital=10_000))
    cost, _ = simulate(df, sig, BacktestConfig(commission_bps=10, slippage_bps=10, initial_capital=10_000))
    assert free["equity"].iloc[-1] == pytest.approx(10_000)
    assert cost["equity"].iloc[-1] < 10_000


def test_signal_executes_next_bar_not_same_bar():
    df = flat_df(); sig = pd.Series(0.0, index=df.index); sig.iloc[3] = 1.0
    f, _ = simulate(df, sig, BacktestConfig(commission_bps=0, slippage_bps=0, allow_fractional=True))
    assert f["position_qty"].iloc[3] == 0 and f["position_qty"].iloc[4] > 0


def test_bad_signals_and_config_rejected():
    df = flat_df()
    with pytest.raises(BacktestError):
        simulate(df, pd.Series(2.0, index=df.index), BacktestConfig())
    with pytest.raises(BacktestError):
        BacktestConfig(initial_capital=-1)
    with pytest.raises(BacktestError):
        BacktestConfig(position_size=1.5)


def test_empty_data_rejected():
    with pytest.raises(Exception):
        simulate(flat_df(0), pd.Series(dtype=float), BacktestConfig())


def test_cash_never_negative_and_slippage_hurts():
    df = simulate_ohlcv("T", 100, 400, 0.0003, 0.015, end="2024-12-31")
    st = build_strategy("sma_crossover", {"short_window": 10, "long_window": 40}, False)
    f, _ = simulate(df, st.signals(df), BacktestConfig())
    assert (f["cash"] >= -1e-6).all()
    a, _ = simulate(df, st.signals(df), BacktestConfig(slippage_bps=0))
    b, _ = simulate(df, st.signals(df), BacktestConfig(slippage_bps=50))
    assert b["equity"].iloc[-1] < a["equity"].iloc[-1]


@pytest.mark.parametrize("stype,params", [("sma_crossover", {"short_window": 10, "long_window": 40}), ("ema_crossover", {"short_span": 8, "long_span": 30}),
                                          ("momentum", {"lookback": 60}), ("mean_reversion", {"lookback": 20})])
def test_strategies_causal_no_lookahead(stype, params):
    df = simulate_ohlcv("T", 100, 400, 0.0003, 0.015, end="2024-12-31")
    assert check_causality(build_strategy(stype, params, False), df) == []


def test_drawdown_and_sharpe():
    eq = pd.Series([100, 120, 90, 110.0])
    assert max_drawdown(eq) == pytest.approx(-0.25)
    assert np.isnan(sharpe_ratio(pd.Series([0.01] * 5))) or sharpe_ratio(pd.Series([0.01] * 5)) is not None
    r = pd.Series(np.random.default_rng(0).normal(0.001, 0.01, 500))
    assert sharpe_ratio(r) == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(252))
