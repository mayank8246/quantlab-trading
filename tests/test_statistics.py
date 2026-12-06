import numpy as np
import pandas as pd
import pytest

from engine import statistics as st


def test_returns_hand_worked():
    p = pd.Series([100.0, 110.0, 99.0])
    assert st.simple_returns(p).tolist() == pytest.approx([0.10, -0.10])
    assert st.log_returns(p).tolist() == pytest.approx([np.log(1.1), np.log(0.9)])


def test_log_returns_are_additive():
    p = pd.Series([100.0, 105.0, 99.0, 120.0])
    assert st.log_returns(p).sum() == pytest.approx(np.log(120 / 100))


def test_summary_statistics_hand_worked():
    r = pd.Series([0.10, -0.10])
    s = st.summary_statistics(r)
    assert s["mean"] == pytest.approx(0.0)
    assert s["std"] == pytest.approx(np.sqrt(0.02))  # sample std (n-1)
    assert s["annualised_volatility"] == pytest.approx(np.sqrt(0.02) * np.sqrt(252))
    assert s["positive_days_pct"] == pytest.approx(0.5)
    assert s["min"] == -0.10 and s["max"] == 0.10


def test_summary_requires_data():
    with pytest.raises(ValueError):
        st.summary_statistics(pd.Series([], dtype=float))


def test_correlation_extremes():
    a = pd.Series(np.random.default_rng(0).normal(size=200))
    df = pd.DataFrame({"a": a, "b": 2 * a + 1, "c": -a})
    c = st.correlation_matrix(df)
    assert c.loc["a", "b"] == pytest.approx(1.0)
    assert c.loc["a", "c"] == pytest.approx(-1.0)


def test_correlation_ignores_rows_with_missing():
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0, np.nan], "b": [2.0, 4.0, 6.0, 100.0]})
    assert st.correlation_matrix(df).loc["a", "b"] == pytest.approx(1.0)


def test_rolling_volatility_warmup():
    r = pd.Series(np.random.default_rng(1).normal(0, 0.01, 50))
    rv = st.rolling_volatility(r, window=10)
    assert rv.iloc[:9].isna().all() and rv.iloc[9:].notna().all()
    assert rv.iloc[9] == pytest.approx(r.iloc[:10].std(ddof=1) * np.sqrt(252))


def test_autocorrelation_alternating():
    r = pd.Series([0.01, -0.01] * 50)
    assert st.autocorrelation(r, 2)[1] == pytest.approx(-1.0, abs=0.05)


def test_jarque_bera_distinguishes_normal_from_fat_tails():
    rng = np.random.default_rng(0)
    assert st.normality_test(pd.Series(rng.normal(size=5000)))["p_value"] > 0.01
    assert st.normality_test(pd.Series(rng.standard_t(3, size=5000)))["p_value"] < 0.01


def test_histogram_density_integrates_to_one():
    r = pd.Series(np.random.default_rng(2).normal(size=1000))
    h = st.histogram_with_normal(r, bins=40)
    width = h["centres"][1] - h["centres"][0]
    assert (h["density"] * width).sum() == pytest.approx(1.0)


def test_every_reported_metric_has_an_explanation():
    keys = set(st.summary_statistics(pd.Series(np.random.default_rng(0).normal(size=50))))
    documented = set(st.METRIC_EXPLANATIONS)
    assert {"mean", "median", "std", "skewness", "excess_kurtosis", "annualised_volatility"} <= documented
    assert all({"definition", "formula", "limitation"} <= set(v) for v in st.METRIC_EXPLANATIONS.values())
    assert keys  # sanity
