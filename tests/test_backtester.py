"""Backtest rules verified against hand-worked numbers."""

import numpy as np
import pandas as pd
import pytest

from engine.backtester import BacktestConfig, run_backtest, run_backtest_from_signals
from engine.strategies import BuyAndHold, MovingAverageCrossover

# Five bars. Signal decided at each bar's close.
OPENS = [100, 101, 102, 110, 108]
CLOSES = [100, 103, 108, 109, 112]
SIGNAL = [0, 1, 1, 0, 0]  # -> position after trading: [0, 0, 1, 1, 0]


def zero_cost(**kw):
    return BacktestConfig(commission_bps=0, slippage_bps=0, **kw)


def test_signal_is_executed_on_the_next_bar_never_the_same_bar(ohlc):
    df = ohlc(OPENS, CLOSES)
    sig = pd.Series([0, 0, 1, 0, 0], index=df.index)  # decided at close of bar 2
    frame, _ = run_backtest_from_signals(df, sig, zero_cost())
    assert frame["position"].tolist() == [0, 0, 0, 1, 0]  # held from bar 3, not bar 2
    assert frame["gross_return"].iloc[2] == 0  # bar-2 move not earned by a bar-2 signal


def test_next_open_zero_cost_matches_hand_calculation(ohlc):
    df = ohlc(OPENS, CLOSES)
    frame, trades = run_backtest_from_signals(df, pd.Series(SIGNAL, index=df.index), zero_cost())
    # buy at open of bar 2 (102), sell at open of bar 4 (108)
    assert frame["equity"].iloc[-1] == pytest.approx(100_000 * 108 / 102)
    assert frame["gross_return"].iloc[2] == pytest.approx(108 / 102 - 1)  # open->close of entry bar
    assert frame["gross_return"].iloc[3] == pytest.approx(109 / 108 - 1)  # full bar held
    assert frame["gross_return"].iloc[4] == pytest.approx(108 / 109 - 1)  # only overnight gap earned
    assert len(trades) == 1
    t = trades.iloc[0]
    assert (t["entry_price"], t["exit_price"], t["bars_held"]) == (102, 108, 2)
    assert t["return"] == pytest.approx(108 / 102 - 1)
    assert not t["is_open"]


def test_next_close_zero_cost_matches_hand_calculation(ohlc):
    df = ohlc(OPENS, CLOSES)
    frame, trades = run_backtest_from_signals(
        df, pd.Series(SIGNAL, index=df.index), zero_cost(execution="next_close")
    )
    # buy at close of bar 2 (108), sell at close of bar 4 (112)
    assert frame["equity"].iloc[-1] == pytest.approx(100_000 * 112 / 108)
    assert trades.iloc[0]["entry_price"] == 108 and trades.iloc[0]["exit_price"] == 112


def test_costs_are_charged_per_unit_turnover(ohlc):
    df = ohlc(OPENS, CLOSES)
    cfg = BacktestConfig(commission_bps=10, slippage_bps=0)  # 0.001 per unit turnover
    frame, _ = run_backtest_from_signals(df, pd.Series(SIGNAL, index=df.index), cfg)
    assert frame["cost"].tolist() == pytest.approx([0, 0, 0.001, 0, 0.001])
    g = frame["gross_return"]
    expected = 100_000 * (1 + g.iloc[2] - 0.001) * (1 + g.iloc[3]) * (1 + g.iloc[4] - 0.001)
    assert frame["equity"].iloc[-1] == pytest.approx(expected)


def test_costs_always_reduce_performance(synth):
    s = MovingAverageCrossover(10, 40)
    free = run_backtest(synth, s, zero_cost())
    costly = run_backtest(synth, s, BacktestConfig(commission_bps=5, slippage_bps=10))
    assert costly.equity.iloc[-1] < free.equity.iloc[-1]
    assert (costly.frame["cost"] >= 0).all()


def test_flip_long_to_short_costs_two_units_of_turnover(ohlc):
    df = ohlc([100] * 6, [100] * 6)
    sig = pd.Series([1, 1, -1, -1, -1, -1], index=df.index)
    cfg = BacktestConfig(commission_bps=10, slippage_bps=0)
    frame, trades = run_backtest_from_signals(df, sig, cfg)
    assert frame["turnover"].tolist() == [0, 1, 0, 2, 0, 0]
    assert frame["cost"].iloc[3] == pytest.approx(0.002)
    assert list(trades["side"]) == ["long", "short"]


def test_short_position_profits_from_falling_prices(ohlc):
    df = ohlc([100, 100, 100, 90, 80], [100, 100, 100, 90, 80])
    sig = pd.Series([0, -1, -1, -1, -1], index=df.index)
    frame, trades = run_backtest_from_signals(df, sig, zero_cost())
    assert frame["equity"].iloc[-1] > 100_000
    t = trades.iloc[0]
    assert t["side"] == "short" and t["is_open"] and t["return"] > 0


def test_open_trade_is_marked_and_flagged(ohlc):
    df = ohlc([100, 100, 100, 100], [100, 100, 100, 120])
    sig = pd.Series([1, 1, 1, 1], index=df.index)
    _, trades = run_backtest_from_signals(df, sig, zero_cost())
    assert len(trades) == 1 and trades.iloc[0]["is_open"]
    assert trades.iloc[0]["exit_price"] == 120


def test_trade_prices_include_slippage(ohlc):
    df = ohlc(OPENS, CLOSES)
    cfg = BacktestConfig(commission_bps=0, slippage_bps=100)  # 1%
    _, trades = run_backtest_from_signals(df, pd.Series(SIGNAL, index=df.index), cfg)
    t = trades.iloc[0]
    assert t["entry_price"] == pytest.approx(102 * 1.01)  # buys above the open
    assert t["exit_price"] == pytest.approx(108 * 0.99)  # sells below the open


def test_buy_and_hold_benchmark_enters_next_open(ohlc):
    df = ohlc(OPENS, CLOSES)
    res = run_backtest(df, BuyAndHold(), zero_cost())
    # signal on bar 0 -> filled at open of bar 1 (101); final close 112
    assert res.equity.iloc[-1] == pytest.approx(100_000 * 112 / 101)
    assert res.frame["benchmark_equity"].equals(res.frame["equity"])


def test_flat_strategy_has_zero_return(ohlc):
    df = ohlc(OPENS, CLOSES)
    frame, trades = run_backtest_from_signals(df, pd.Series(0, index=df.index), BacktestConfig())
    assert (frame["net_return"] == 0).all() and frame["equity"].iloc[-1] == 100_000
    assert trades.empty


def test_backtest_on_truncated_data_equals_prefix_of_full_backtest(synth):
    """Whole-pipeline look-ahead test: the future must not change the past."""
    s = MovingAverageCrossover(10, 40)
    cfg = BacktestConfig()
    full = run_backtest(synth, s, cfg)
    for k in (100, 400, 900):
        part = run_backtest(synth.iloc[:k], s, cfg)
        np.testing.assert_allclose(part.net_returns.to_numpy(), full.net_returns.iloc[:k].to_numpy(), atol=1e-12)
        np.testing.assert_allclose(
            part.frame["benchmark_return"].to_numpy(), full.frame["benchmark_return"].iloc[:k].to_numpy(), atol=1e-12
        )


def test_future_data_change_does_not_alter_past_equity(synth):
    s = MovingAverageCrossover(10, 40)
    base = run_backtest(synth, s)
    tampered = synth.copy()
    tampered.iloc[800:, :4] *= 3.0  # crash/boom after bar 800
    alt = run_backtest(tampered, s)
    np.testing.assert_allclose(base.net_returns.iloc[:800].to_numpy(), alt.net_returns.iloc[:800].to_numpy(), atol=1e-12)


def test_equity_is_compounded_net_returns(synth):
    res = run_backtest(synth, MovingAverageCrossover(10, 40))
    expected = 100_000 * (1 + res.net_returns).cumprod()
    np.testing.assert_allclose(res.equity.to_numpy(), expected.to_numpy())
    assert res.frame["drawdown"].max() <= 0


def test_invalid_inputs_rejected(ohlc):
    df = ohlc(OPENS, CLOSES)
    with pytest.raises(ValueError):
        run_backtest_from_signals(df, pd.Series([0, 0.5, 1, 0, 0], index=df.index))  # fractional signal
    with pytest.raises(ValueError):
        run_backtest_from_signals(df.iloc[::-1], pd.Series(0, index=df.index))  # unsorted
    bad = df.copy()
    bad.iloc[2, bad.columns.get_loc("close")] = np.nan
    with pytest.raises(ValueError):
        run_backtest_from_signals(bad, pd.Series(0, index=bad.index))
    with pytest.raises(ValueError):
        BacktestConfig(execution="same_bar")
    with pytest.raises(ValueError):
        BacktestConfig(commission_bps=-1)


def test_result_metrics_include_exposure_and_trades(synth):
    res = run_backtest(synth, MovingAverageCrossover(10, 40))
    m = res.metrics()
    assert 0 < m["exposure"] < 1
    assert m["n_trades"] > 0
    assert "beta" in m
