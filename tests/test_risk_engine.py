import numpy as np
import pandas as pd
import pytest

from engine import risk_engine as rk


def test_drawdown_hand_worked():
    eq = pd.Series([100.0, 120.0, 90.0, 110.0])
    assert rk.drawdown_series(eq).tolist() == pytest.approx([0.0, 0.0, -0.25, 110 / 120 - 1])
    assert rk.max_drawdown(eq) == pytest.approx(-0.25)
    assert rk.max_drawdown_duration(eq) == 2


def test_drawdown_of_monotone_rise_is_zero():
    eq = pd.Series([1.0, 2.0, 3.0])
    assert rk.max_drawdown(eq) == 0.0
    assert rk.max_drawdown_duration(eq) == 0


def test_sharpe_hand_worked():
    r = pd.Series([0.01, -0.01, 0.02, 0.0])
    # mean 0.005, sample std sqrt(0.0005/3)
    expected = 0.005 / np.sqrt(0.0005 / 3) * np.sqrt(252)
    assert rk.sharpe_ratio(r) == pytest.approx(expected)
    assert expected == pytest.approx(6.148, abs=1e-3)


def test_sharpe_subtracts_risk_free():
    r = pd.Series([0.01, -0.01, 0.02, 0.0])
    with_rf = rk.sharpe_ratio(r, rf=0.252)  # 0.001 per day
    expected = (0.005 - 0.001) / np.sqrt(0.0005 / 3) * np.sqrt(252)
    assert with_rf == pytest.approx(expected)


def test_sharpe_undefined_for_constant_returns():
    assert np.isnan(rk.sharpe_ratio(pd.Series([0.001] * 20)))
    assert np.isnan(rk.sharpe_ratio(pd.Series([0.01])))


def test_sortino_hand_worked():
    r = pd.Series([0.01, -0.01, 0.02, 0.0])
    # downside deviation = sqrt(mean([0,1e-4,0,0])) = 0.005 -> 0.005/0.005 * sqrt(252)
    assert rk.sortino_ratio(r) == pytest.approx(np.sqrt(252))
    assert np.isnan(rk.sortino_ratio(pd.Series([0.01, 0.02, 0.03])))


def test_var_cvar_hand_worked():
    r = pd.Series([-0.05, -0.02, 0.0, 0.01, 0.03])
    var, cvar = rk.historical_var_cvar(r, 0.95)
    assert var == pytest.approx(0.044)  # linear-interpolated 5% quantile = -0.044
    assert cvar == pytest.approx(0.05)  # only -0.05 lies in the tail


def test_compute_metrics_consistency():
    r = pd.Series([0.001] * 252 + [-0.0005] * 252)
    m = rk.compute_risk_metrics(r)
    assert m["total_return"] == pytest.approx(1.001**252 * 0.9995**252 - 1)
    assert m["cagr"] == pytest.approx((1 + m["total_return"]) ** 0.5 - 1)  # 504 bars = 2 years
    assert m["max_drawdown"] == pytest.approx(0.9995**252 - 1)
    assert m["calmar"] == pytest.approx(m["cagr"] / abs(m["max_drawdown"]))
    assert m["n_periods"] == 504


def test_first_period_loss_counts_towards_drawdown():
    m = rk.compute_risk_metrics(pd.Series([-0.10, 0.05, 0.05]))
    assert m["max_drawdown"] == pytest.approx(-0.10)


def test_total_loss_is_handled():
    m = rk.compute_risk_metrics(pd.Series([0.0, -1.0, 0.0]))
    assert m["cagr"] == -1.0


def test_beta_alpha_against_benchmark():
    rng = np.random.default_rng(0)
    b = pd.Series(rng.normal(0.0005, 0.01, 500))
    a = 0.5 * b
    m = rk.compute_risk_metrics(a, benchmark_returns=b)
    assert m["beta"] == pytest.approx(0.5)
    assert m["alpha_annualised"] == pytest.approx(0.0, abs=1e-9)
    assert m["correlation_with_benchmark"] == pytest.approx(1.0)


def test_empty_returns_raise():
    with pytest.raises(ValueError):
        rk.compute_risk_metrics(pd.Series([], dtype=float))


def test_trade_statistics_hand_worked():
    t = pd.DataFrame(
        {
            "return": [0.10, -0.05, 0.20, -0.10, 0.50],
            "bars_held": [5, 3, 10, 2, 4],
            "is_open": [False, False, False, False, True],
        }
    )
    s = rk.trade_statistics(t)
    assert s["n_trades"] == 4  # open trade excluded
    assert s["win_rate"] == pytest.approx(0.5)
    assert s["profit_factor"] == pytest.approx(0.30 / 0.15)
    assert s["avg_win"] == pytest.approx(0.15)
    assert s["avg_loss"] == pytest.approx(-0.075)
    assert s["avg_bars_held"] == pytest.approx(5.0)


def test_trade_statistics_empty_and_all_wins():
    empty = pd.DataFrame(columns=["return", "bars_held", "is_open"])
    assert rk.trade_statistics(empty)["n_trades"] == 0
    wins = pd.DataFrame({"return": [0.1], "bars_held": [1], "is_open": [False]})
    assert rk.trade_statistics(wins)["profit_factor"] == np.inf


def test_commentary_flags_suspiciously_good_sharpe():
    notes = rk.risk_commentary({"sharpe": 3.5, "max_drawdown": -0.05})
    assert any("suspicion" in n for n in notes)
    notes = rk.risk_commentary({"max_drawdown": -0.4})
    assert any("Severe" in n for n in notes)
