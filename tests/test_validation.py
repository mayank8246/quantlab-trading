import numpy as np
import pandas as pd
import pytest

from engine.backtester import BacktestConfig
from engine.strategies import MeanReversion, Momentum, MovingAverageCrossover
from engine.validation import optimise, out_of_sample_test, walk_forward

GRID = {"fast": [5, 10, 20], "slow": [40, 80]}
CFG = BacktestConfig()


def test_optimise_skips_invalid_combinations_and_sorts(synth):
    t = optimise(synth, MovingAverageCrossover, {"fast": [10, 50, 100], "slow": [40, 80]}, CFG)
    assert (t["fast"] < t["slow"]).all()
    assert len(t) == 3  # valid: (10,40), (10,80), (50,80); the other three have fast >= slow
    assert t["score"].is_monotonic_decreasing


def test_optimise_raises_when_nothing_valid(synth):
    with pytest.raises(ValueError):
        optimise(synth, MovingAverageCrossover, {"fast": [100], "slow": [10]}, CFG)


def test_oos_split_and_train_only_selection(synth):
    res = out_of_sample_test(synth, MovingAverageCrossover, GRID, CFG, test_fraction=0.3)
    split = int(len(synth) * 0.7)
    assert res.split_date == synth.index[split]
    assert len(res.test_returns) == len(synth) - split
    assert res.test_returns.index[0] == synth.index[split]
    expected = optimise(synth.iloc[:split], MovingAverageCrossover, GRID, CFG)
    pd.testing.assert_frame_equal(res.grid_table, expected)  # search saw training data only


def test_oos_parameters_do_not_depend_on_test_data(synth):
    base = out_of_sample_test(synth, MovingAverageCrossover, GRID, CFG)
    split = int(len(synth) * 0.7)
    tampered = synth.copy()
    tampered.iloc[split:, :4] *= np.linspace(1, 5, len(synth) - split)[:, None]  # wild test period
    alt = out_of_sample_test(tampered, MovingAverageCrossover, GRID, CFG)
    assert alt.best_params == base.best_params
    assert alt.test_metrics["total_return"] != pytest.approx(base.test_metrics["total_return"])


def test_oos_rejects_tiny_samples(synth):
    with pytest.raises(ValueError):
        out_of_sample_test(synth.iloc[:50], MovingAverageCrossover, GRID, CFG)
    with pytest.raises(ValueError):
        out_of_sample_test(synth, MovingAverageCrossover, GRID, CFG, test_fraction=0.9)


def test_walk_forward_windows_are_contiguous_and_non_overlapping(synth):
    wf = walk_forward(synth, MovingAverageCrossover, GRID, CFG, train_bars=300, test_bars=100)
    n_expected = (len(synth) - 300 - 100) // 100 + 1
    w = wf.windows
    assert len(w) == n_expected
    assert (w["train_end"] < w["test_start"]).all()
    assert (w["test_start"].iloc[1:].to_numpy() > w["test_end"].iloc[:-1].to_numpy()).all()
    assert wf.oos_returns.index.is_unique and wf.oos_returns.index.is_monotonic_increasing
    assert len(wf.oos_returns) == 100 * n_expected
    assert wf.oos_returns.index[0] == w["test_start"].iloc[0]
    assert wf.oos_returns.index[-1] == w["test_end"].iloc[-1]


def test_walk_forward_first_window_ignores_the_future(synth):
    full = walk_forward(synth, MovingAverageCrossover, GRID, CFG, train_bars=300, test_bars=100)
    first_only = walk_forward(synth.iloc[:400], MovingAverageCrossover, GRID, CFG, train_bars=300, test_bars=100)
    assert len(first_only.windows) == 1
    a, b = full.windows.iloc[0], first_only.windows.iloc[0]
    assert (a["param_fast"], a["param_slow"]) == (b["param_fast"], b["param_slow"])
    assert a["oos_return"] == pytest.approx(b["oos_return"])


def test_walk_forward_anchored_grows_training_window(synth):
    wf = walk_forward(synth, MovingAverageCrossover, GRID, CFG, train_bars=300, test_bars=100, anchored=True)
    assert (wf.windows["train_start"] == synth.index[0]).all()


def test_walk_forward_works_for_other_strategies(synth):
    wf = walk_forward(synth, Momentum, {"lookback": [21, 63], "skip": [0]}, CFG, train_bars=300, test_bars=150)
    assert "param_lookback" in wf.windows
    wf2 = walk_forward(
        synth, MeanReversion, {"lookback": [10, 20], "entry_z": [2.0], "exit_z": [0.5]}, CFG, train_bars=300, test_bars=150
    )
    assert len(wf2.windows) >= 1


def test_walk_forward_input_checks(synth):
    with pytest.raises(ValueError):
        walk_forward(synth, MovingAverageCrossover, GRID, CFG, train_bars=5000, test_bars=100)
    with pytest.raises(ValueError):
        walk_forward(synth, MovingAverageCrossover, GRID, CFG, train_bars=300, test_bars=100, step_bars=50)
    with pytest.raises(ValueError):
        walk_forward(synth, MovingAverageCrossover, GRID, CFG, train_bars=5, test_bars=100)
