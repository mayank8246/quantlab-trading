"""Run one reproducible, recorded research experiment.

Connects the modules: strategy -> backtest -> risk metrics -> in/out-of-sample split
-> (optional) SQLite record. Honesty rules enforced here:

* If ``optimise_grid`` is given, parameters are chosen on the training part only.
* If parameters are user-supplied they may have been tuned by eye on the full data,
  so the "out-of-sample" figures are flagged as *not clean* (``selection`` field).
* Causality of the strategy is checked and reported with every run.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from database.database import Database, get_code_version
from engine.backtester import BacktestConfig, BacktestResult, run_backtest
from engine.data_engine import data_fingerprint
from engine.strategies import STRATEGIES, make_strategy
from engine.validation import OutOfSampleResult, check_causality, out_of_sample_test

SELECTION_TRAIN_ONLY = "train_only_grid_search"
SELECTION_USER = "user_supplied"


@dataclass
class ExperimentOutput:
    result: BacktestResult
    symbol: str
    strategy_key: str
    params: dict
    selection: str
    split_date: pd.Timestamp
    metrics: dict
    in_sample: dict
    out_of_sample: dict
    benchmark: dict
    benchmark_out_of_sample: dict
    causality_violations: list[int]
    fingerprint: str
    oos_search: OutOfSampleResult | None = None
    experiment_id: int | None = None

    @property
    def oos_is_clean(self) -> bool:
        return self.selection == SELECTION_TRAIN_ONLY


def run_experiment(
    df: pd.DataFrame,
    symbol: str,
    strategy_key: str,
    params: dict | None = None,
    config: BacktestConfig | None = None,
    test_fraction: float = 0.3,
    optimise_grid: dict | None = None,
    metric: str = "sharpe",
    allow_short: bool = False,
    name: str | None = None,
    notes: str = "",
    db: Database | None = None,
) -> ExperimentOutput:
    if strategy_key not in STRATEGIES:
        raise KeyError(f"Unknown strategy {strategy_key!r}")
    config = config or BacktestConfig()
    strategy_cls = STRATEGIES[strategy_key]

    oos_search = None
    if optimise_grid:
        oos_search = out_of_sample_test(df, strategy_cls, optimise_grid, config, test_fraction, metric, allow_short)
        params = dict(oos_search.best_params)
        selection = SELECTION_TRAIN_ONLY
    else:
        params = {k: v for k, v in (params or {}).items() if k != "allow_short"}
        selection = SELECTION_USER

    strategy = make_strategy(strategy_key, **params, allow_short=allow_short)
    result = run_backtest(df, strategy, config)
    violations = check_causality(strategy, df)

    split = int(len(df) * (1 - test_fraction))
    returns = result.net_returns
    out = ExperimentOutput(
        result=result,
        symbol=symbol,
        strategy_key=strategy_key,
        params=strategy.params(),
        selection=selection,
        split_date=df.index[split],
        metrics=result.metrics(),
        in_sample=result.metrics(returns.iloc[:split]),
        out_of_sample=result.metrics(returns.iloc[split:]),
        benchmark=result.benchmark_metrics(),
        benchmark_out_of_sample=result.benchmark_metrics(result.frame["benchmark_return"].iloc[split:]),
        causality_violations=violations,
        fingerprint=data_fingerprint(df),
        oos_search=oos_search,
    )

    if db is not None:
        out.experiment_id = save(db, out, df, name or f"{strategy.name} on {symbol}", notes)
    return out


def save(db: Database, out: ExperimentOutput, df: pd.DataFrame, name: str, notes: str = "") -> int:
    """Persist an experiment (with everything needed to reproduce it)."""
    return db.save_experiment(
        name=name,
        symbol=out.symbol,
        strategy=out.strategy_key,
        params=out.params,
        config=out.result.config.to_dict(),
        param_selection=out.selection,
        data_fingerprint=out.fingerprint,
        data_start=str(df.index[0].date()),
        data_end=str(df.index[-1].date()),
        n_bars=len(df),
        split_date=str(out.split_date.date()),
        metrics=out.metrics,
        in_sample=out.in_sample,
        out_of_sample=out.out_of_sample,
        benchmark=out.benchmark,
        notes=notes,
        equity=out.result.frame,
        trades=out.result.trades,
        code_version=get_code_version(),
    )
