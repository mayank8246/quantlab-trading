"""Backtest orchestration: load data → run engines → persist a self-contained, reproducible record."""

from __future__ import annotations

import logging

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal  # noqa: F401  (kept for type clarity)
from app.engines import data_engine
from app.engines.backtesting_engine import BacktestConfig, BacktestError, run_backtest
from app.engines.risk_engine import ASSUMPTIONS
from app.engines.strategy_engine import STRATEGY_TYPES, StrategyError, build_strategy
from app.engines.validation_engine import check_causality, select_on_train, walk_forward
from app.models.backtest import Backtest, BacktestEquityPoint, BacktestMetric, BacktestTrade
from app.models.instrument import DataSource
from app.models.strategy import Strategy
from app.models.user import User
from app.services import market_data_service as md
from app.services import strategy_service
from app.utils.calculations import clean_dict, clean_float
from app.utils.errors import NotFound, Unprocessable

log = logging.getLogger("quantlab.backtest")
CODE_VERSION = "quantlab-engine-1.0"

LIMITATIONS = [
    "Simulated historical performance; NOT actual trading performance and not a forecast.",
    "Signals use only information available at the close of a bar; orders execute on the next bar.",
    "Costs: commission and slippage are proportional estimates; real execution can be worse.",
    "No borrow/financing costs for shorts, taxes, market impact, partial fills or circuit limits; daily bars only.",
    "Dividends/splits are only handled if the supplied prices are already adjusted.",
]


def get_owned(db: Session, user: User, backtest_id: int) -> Backtest:
    bt = db.scalar(select(Backtest).where(Backtest.id == backtest_id, Backtest.user_id == user.id))
    if bt is None:
        raise NotFound("Backtest")
    return bt


def _resolve_strategy(db: Session, user: User, req) -> tuple[str, dict, bool, str, float, int | None, str]:
    if req.strategy_id is not None:
        s: Strategy = strategy_service.get_owned(db, user, req.strategy_id)
        params = {p.name: p.value for p in s.parameters}
        return s.type, params, s.allow_short, s.position_sizing, s.position_size, s.id, s.name
    return req.strategy_type, dict(req.parameters), req.allow_short, req.position_sizing, req.position_size, None, ""


def run(db: Session, user: User, req) -> Backtest:
    inst = md.visible_instrument(db, user, req.instrument_id)
    bench_inst = md.visible_instrument(db, user, req.benchmark_instrument_id) if req.benchmark_instrument_id else inst
    df = md.load_prices(db, inst, req.start, req.end, min_bars=150)
    bdf = df if bench_inst.id == inst.id else md.load_prices(db, bench_inst, req.start, req.end, min_bars=30)

    stype, params, allow_short, sizing, size, strategy_id, strat_name = _resolve_strategy(db, user, req)
    try:
        cfg = BacktestConfig(
            initial_capital=req.initial_capital, commission_bps=req.commission_bps, slippage_bps=req.slippage_bps,
            execution=req.execution, position_sizing=sizing, position_size=size, allow_fractional=req.allow_fractional,
            risk_free_rate=user.settings.risk_free_rate,
        )
        selection, search_rows = "user_supplied", None
        if req.optimise:
            oos = select_on_train(df, stype, STRATEGY_TYPES[stype].GRID, cfg, req.test_fraction, req.selection_metric, allow_short)
            params, selection = oos.params, "train_only_grid_search"
            search_rows = [{k: clean_float(v) for k, v in r.items()} for r in oos.grid_table.head(10).to_dict("records")]
        strategy = build_strategy(stype, params, allow_short)
        result = run_backtest(df, strategy, cfg, bdf)
        violations = check_causality(strategy, df)

        split = int(len(df) * (1 - req.test_fraction))
        scopes: dict[str, dict] = {"full": result.metrics(), "benchmark": result.benchmark_metrics()}
        split_date = None
        wf_windows = None
        if req.validation_mode in ("out_of_sample", "walk_forward"):
            r, b = result.returns, result.frame["benchmark_return"]
            scopes["in_sample"] = result.metrics(r.iloc[:split])
            scopes["out_of_sample"] = result.metrics(r.iloc[split:])
            scopes["benchmark_oos"] = result.benchmark_metrics(b.iloc[split:])
            split_date = df.index[split].date()
        if req.validation_mode == "walk_forward":
            wf = walk_forward(df, stype, STRATEGY_TYPES[stype].GRID, cfg, req.train_bars, req.test_bars, req.selection_metric, False, allow_short)
            from app.engines.risk_engine import compute_metrics

            scopes["walk_forward"] = compute_metrics(wf.oos_returns, cfg.periods_per_year, cfg.risk_free_rate)
            w = wf.windows.copy()
            for c in ("train_start", "train_end", "test_start", "test_end"):
                w[c] = w[c].dt.strftime("%Y-%m-%d")
            wf_windows = [{k: clean_float(v) if not isinstance(v, str) else v for k, v in row.items()} for row in w.to_dict("records")]
    except (StrategyError, BacktestError, data_engine.DataError) as exc:
        raise Unprocessable(str(exc)) from exc

    src = db.get(DataSource, inst.data_source_id) if inst.data_source_id else None
    snapshot = {
        "strategy": {"type": stype, "name": strat_name or STRATEGY_TYPES[stype].name, "params": strategy.params, "allow_short": allow_short,
                     "rules": strategy.rules(), "hypothesis": STRATEGY_TYPES[stype].hypothesis},
        "config": cfg.to_dict(), "instrument": {"id": inst.id, "symbol": inst.symbol, "freshness": src.freshness if src else None,
                                                 "source": src.name if src else None},
        "benchmark": {"id": bench_inst.id, "symbol": bench_inst.symbol},
        "param_selection": selection, "oos_clean": selection == "train_only_grid_search" and req.validation_mode != "full",
        "causality_violations": violations, "search": search_rows, "walk_forward_windows": wf_windows,
        "selection_metric": req.selection_metric, "assumptions": ASSUMPTIONS, "limitations": LIMITATIONS,
        "bars": len(df),
    }
    bt = Backtest(
        user_id=user.id, name=req.name.strip() or f"{snapshot['strategy']['name']} on {inst.symbol}", strategy_id=strategy_id,
        instrument_id=inst.id, benchmark_instrument_id=bench_inst.id, start_date=df.index[0].date(), end_date=df.index[-1].date(),
        initial_capital=cfg.initial_capital, commission_bps=cfg.commission_bps, slippage_bps=cfg.slippage_bps, execution=cfg.execution,
        validation_mode=req.validation_mode, test_fraction=req.test_fraction if split_date else None, split_date=split_date,
        config_snapshot=snapshot, data_fingerprint=data_engine.fingerprint(df), code_version=CODE_VERSION, status="completed",
    )
    db.add(bt)
    db.flush()
    db.add_all([BacktestMetric(backtest_id=bt.id, scope=scope, name=k, value=clean_float(v)) for scope, m in scopes.items() for k, v in m.items()])
    f = result.frame
    db.add_all([
        BacktestEquityPoint(backtest_id=bt.id, trade_date=d.date(), equity=float(r.equity), benchmark_equity=float(r.benchmark_equity),
                            cash=float(r.cash), position_qty=float(r.position_qty), drawdown=float(r.drawdown))
        for d, r in f.iterrows()
    ])
    db.add_all([
        BacktestTrade(backtest_id=bt.id, entry_date=t.entry_date.date(), exit_date=t.exit_date.date(), side=t.side, quantity=float(t.quantity),
                      entry_price=float(t.entry_price), exit_price=float(t.exit_price), commission=float(t.commission), pnl=float(t.pnl),
                      return_pct=float(t.return_pct), bars_held=int(t.bars_held), is_open=bool(t.is_open))
        for t in result.trades.itertuples(index=False)
    ])
    db.commit()
    log.info("backtest %s completed for user %s", bt.id, user.id)
    return bt


def _metrics(db: Session, bt: Backtest) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for m in db.scalars(select(BacktestMetric).where(BacktestMetric.backtest_id == bt.id)):
        out.setdefault(m.scope, {})[m.name] = m.value
    return out


def summary(db: Session, bt: Backtest) -> dict:
    m = _metrics(db, bt)
    full = m.get("full", {})
    snap = bt.config_snapshot
    return {
        "id": bt.id, "name": bt.name, "created_at": bt.created_at, "symbol": snap["instrument"]["symbol"],
        "strategy": snap["strategy"]["type"], "strategy_name": snap["strategy"]["name"], "params": snap["strategy"]["params"],
        "start_date": bt.start_date, "end_date": bt.end_date, "validation_mode": bt.validation_mode,
        "total_return": full.get("total_return"), "cagr": full.get("cagr"), "sharpe": full.get("sharpe"), "max_drawdown": full.get("max_drawdown"),
        "oos_sharpe": m.get("out_of_sample", {}).get("sharpe"), "n_trades": full.get("n_trades"), "oos_clean": snap.get("oos_clean"),
        "data_freshness": snap["instrument"].get("freshness"),
    }


def list_backtests(db: Session, user: User) -> list[dict]:
    return [summary(db, b) for b in db.scalars(select(Backtest).where(Backtest.user_id == user.id).order_by(Backtest.created_at.desc(), Backtest.id.desc()))]


def equity_frame(db: Session, bt: Backtest) -> pd.DataFrame:
    rows = db.execute(select(BacktestEquityPoint.trade_date, BacktestEquityPoint.equity, BacktestEquityPoint.benchmark_equity,
                             BacktestEquityPoint.cash, BacktestEquityPoint.position_qty, BacktestEquityPoint.drawdown)
                      .where(BacktestEquityPoint.backtest_id == bt.id).order_by(BacktestEquityPoint.trade_date)).all()
    df = pd.DataFrame(rows, columns=["date", "equity", "benchmark_equity", "cash", "position_qty", "drawdown"])
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")


def detail(db: Session, user: User, backtest_id: int) -> dict:
    bt = get_owned(db, user, backtest_id)
    eq = equity_frame(db, bt)
    s = summary(db, bt)
    return {
        **s, "split_date": bt.split_date, "test_fraction": bt.test_fraction, "initial_capital": bt.initial_capital,
        "commission_bps": bt.commission_bps, "slippage_bps": bt.slippage_bps, "execution": bt.execution,
        "data_fingerprint": bt.data_fingerprint, "code_version": bt.code_version, "config_snapshot": bt.config_snapshot,
        "metrics": {scope: clean_dict(v) for scope, v in _metrics(db, bt).items()},
        "series": {"dates": [d.strftime("%Y-%m-%d") for d in eq.index], "equity": eq["equity"].round(2).tolist(),
                   "benchmark_equity": eq["benchmark_equity"].round(2).tolist(), "drawdown": eq["drawdown"].round(6).tolist(),
                   "position_qty": eq["position_qty"].tolist(), "cash": eq["cash"].round(2).tolist()},
        "disclaimer": LIMITATIONS[0],
    }


def trades(db: Session, user: User, backtest_id: int) -> list[dict]:
    bt = get_owned(db, user, backtest_id)
    rows = db.scalars(select(BacktestTrade).where(BacktestTrade.backtest_id == bt.id).order_by(BacktestTrade.entry_date, BacktestTrade.id))
    return [{"id": t.id, "entry_date": t.entry_date, "exit_date": t.exit_date, "side": t.side, "quantity": t.quantity,
             "entry_price": t.entry_price, "exit_price": t.exit_price, "commission": t.commission, "pnl": t.pnl,
             "return_pct": t.return_pct, "bars_held": t.bars_held, "is_open": t.is_open} for t in rows]


def delete(db: Session, user: User, backtest_id: int) -> None:
    db.delete(get_owned(db, user, backtest_id))
    db.commit()
