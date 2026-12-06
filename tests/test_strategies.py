import numpy as np
import pandas as pd
import pytest

from engine.strategies import (
    BuyAndHold,
    MeanReversion,
    Momentum,
    MovingAverageCrossover,
    Strategy,
    expand_grid,
    make_strategy,
)
from engine.validation import check_causality


def frame(closes):
    c = pd.Series(closes, dtype=float)
    return pd.DataFrame({"close": c.to_numpy()}, index=pd.bdate_range("2024-01-01", periods=len(c)))


def test_ma_crossover_hand_worked():
    df = frame([1, 2, 3, 4, 5, 4, 3, 2, 1])
    sig = MovingAverageCrossover(fast=2, slow=3).signals(df)
    assert sig.tolist() == [0, 0, 1, 1, 1, 1, 0, 0, 0]


def test_ma_crossover_short_variant():
    df = frame([1, 2, 3, 4, 5, 4, 3, 2, 1])
    sig = MovingAverageCrossover(fast=2, slow=3, allow_short=True).signals(df)
    assert sig.tolist() == [0, 0, 1, 1, 1, 1, -1, -1, -1]  # warm-up stays flat, never short


def test_ma_validation():
    with pytest.raises(ValueError):
        MovingAverageCrossover(fast=50, slow=20)
    with pytest.raises(ValueError):
        MovingAverageCrossover(fast=0, slow=5)
    with pytest.raises(ValueError):
        MovingAverageCrossover(fast=2.5, slow=5)


def test_momentum_hand_worked():
    df = frame([10, 11, 12, 11, 9, 8])
    assert Momentum(lookback=2).signals(df).tolist() == [0, 0, 1, 0, 0, 0]


def test_momentum_skip_ignores_most_recent_bars():
    df = frame([10, 12, 14, 8, 6])
    # skip=1, lookback=2: signal[t] = close[t-1]/close[t-2]-1
    assert Momentum(lookback=2, skip=1).signals(df).tolist() == [0, 0, 1, 1, 0]
    with pytest.raises(ValueError):
        Momentum(lookback=3, skip=3)


def test_mean_reversion_enter_and_exit():
    df = frame([10, 10, 10, 5, 10, 10, 10])
    sig = MeanReversion(lookback=3, entry_z=1.0, exit_z=0.5).signals(df)
    assert sig.tolist() == [0, 0, 0, 1, 0, 0, 0]


def test_mean_reversion_holds_until_exit_band():
    df = frame([10, 10, 10, 5, 4, 10])
    sig = MeanReversion(lookback=3, entry_z=1.0, exit_z=0.5).signals(df)
    assert sig.tolist() == [0, 0, 0, 1, 1, 0]  # still stretched at bar 4 -> stays long


def test_mean_reversion_flat_when_no_variation():
    sig = MeanReversion(lookback=3).signals(frame([5] * 10))
    assert (sig == 0).all()


def test_mean_reversion_validation():
    with pytest.raises(ValueError):
        MeanReversion(entry_z=0.5, exit_z=1.0)


def test_buy_and_hold_and_factory():
    df = frame([1, 2, 3])
    assert (BuyAndHold().signals(df) == 1).all()
    assert isinstance(make_strategy("momentum", lookback=5), Momentum)
    with pytest.raises(KeyError):
        make_strategy("does_not_exist")


def test_expand_grid():
    assert expand_grid({}) == [{}]
    g = expand_grid({"a": [1, 2], "b": [10, 20, 30]})
    assert len(g) == 6 and {"a": 2, "b": 30} in g


@pytest.mark.parametrize("allow_short", [False, True])
@pytest.mark.parametrize(
    "strategy",
    [
        MovingAverageCrossover(10, 40),
        Momentum(60, 5),
        MeanReversion(20, 1.5, 0.5),
    ],
    ids=lambda s: type(s).__name__,
)
def test_signals_are_causal_and_valid(strategy, allow_short, synth):
    strategy.allow_short = allow_short
    assert check_causality(strategy, synth) == []
    sig = strategy.signals(synth)
    assert set(sig.unique()) <= {-1.0, 0.0, 1.0}
    assert len(sig) == len(synth)
    if not allow_short:
        assert (sig >= 0).all()


def test_causality_check_catches_look_ahead(synth):
    class Cheater(Strategy):
        name = "cheater"

        def params(self):
            return {}

        def signals(self, df):  # peeks at tomorrow's close
            return (df["close"].shift(-1) > df["close"]).astype(float)

    assert len(check_causality(Cheater(), synth)) > 0
