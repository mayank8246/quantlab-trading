"""Risk analysis recomputed from the PERSISTED equity curve (also proves the stored data is consistent)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.engines.risk_engine import ASSUMPTIONS, compute_metrics, monthly_returns
from app.models.user import User
from app.services import backtest_service
from app.utils.calculations import clean_dict


def analyse(db: Session, user: User, backtest_id: int) -> dict:
    bt = backtest_service.get_owned(db, user, backtest_id)
    eq = backtest_service.equity_frame(db, bt)
    cfg = bt.config_snapshot["config"]
    rf, periods = cfg.get("risk_free_rate", 0.0), cfg.get("periods_per_year", 252)
    r = eq["equity"].pct_change().fillna(0.0)
    b = eq["benchmark_equity"].pct_change().fillna(0.0)
    return {
        "backtest_id": bt.id, "name": bt.name, "symbol": bt.config_snapshot["instrument"]["symbol"],
        "benchmark_symbol": bt.config_snapshot["benchmark"]["symbol"],
        "conventions": {"risk_free_rate_annual": rf, "periods_per_year": periods, "var_level": 0.95, "var_method": "historical"},
        "strategy": clean_dict(compute_metrics(r, periods, rf, b)),
        "benchmark": clean_dict(compute_metrics(b, periods, rf)),
        "series": {"dates": [d.strftime("%Y-%m-%d") for d in eq.index], "equity": eq["equity"].round(2).tolist(),
                   "benchmark_equity": eq["benchmark_equity"].round(2).tolist(), "drawdown": eq["drawdown"].round(6).tolist()},
        "monthly_returns": monthly_returns(r), "benchmark_monthly_returns": monthly_returns(b),
        "assumptions": ASSUMPTIONS,
        "disclaimer": "Simulated historical performance; not actual trading performance.",
    }
