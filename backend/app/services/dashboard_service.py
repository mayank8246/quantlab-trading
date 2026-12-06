"""Overview dashboard: every number is computed from stored data (no hard-coded values)."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.backtest import Backtest
from app.models.instrument import Instrument
from app.models.market_data import MarketData
from app.models.research import ResearchReport
from app.models.strategy import Strategy
from app.models.user import User
from app.services import market_data_service as md
from app.services import portfolio_service
from app.utils.calculations import clean_float


def overview(db: Session, user: User) -> dict:
    insts = list(db.scalars(select(Instrument).where(Instrument.is_active.is_(True), or_(Instrument.owner_user_id.is_(None), Instrument.owner_user_id == user.id))))
    market = []
    for i in insts:
        rows = db.execute(select(MarketData.trade_date, MarketData.close).where(MarketData.instrument_id == i.id).order_by(MarketData.trade_date.desc()).limit(2)).all()
        if not rows:
            continue
        chg = (rows[0][1] / rows[1][1] - 1) if len(rows) == 2 else None
        info = md.instrument_out(db, i)
        market.append({"instrument_id": i.id, "symbol": i.symbol, "name": i.name, "asset_type": i.asset_type, "last_close": rows[0][1],
                       "last_date": rows[0][0], "daily_change": clean_float(chg),
                       "freshness": info["data_source"]["freshness"] if info["data_source"] else None})
    movers = sorted([m for m in market if m["daily_change"] is not None], key=lambda m: abs(m["daily_change"]), reverse=True)[:5]
    pf = portfolio_service.overview(db, user)
    hist = portfolio_service.history(db, user)
    n_bt = db.scalar(select(func.count()).select_from(Backtest).where(Backtest.user_id == user.id, Backtest.status == "completed"))
    n_st = db.scalar(select(func.count()).select_from(Strategy).where(Strategy.user_id == user.id))
    last_update = max((i.last_updated for i in insts if i.last_updated), default=None)

    activity = []
    for b in db.scalars(select(Backtest).where(Backtest.user_id == user.id).order_by(Backtest.created_at.desc()).limit(5)):
        activity.append({"type": "backtest", "title": b.name, "at": b.created_at, "ref": b.id})
    for s in db.scalars(select(Strategy).where(Strategy.user_id == user.id).order_by(Strategy.created_at.desc()).limit(5)):
        activity.append({"type": "strategy", "title": s.name, "at": s.created_at, "ref": s.id})
    for r in db.scalars(select(ResearchReport).where(ResearchReport.user_id == user.id).order_by(ResearchReport.created_at.desc()).limit(5)):
        activity.append({"type": "report", "title": r.title, "at": r.created_at, "ref": r.id})
    activity.sort(key=lambda a: a["at"], reverse=True)

    data_modes = sorted({m["freshness"] for m in market if m["freshness"]})
    return {
        "kpis": {"tracked_assets": len(market), "latest_market_update": last_update, "saved_strategies": n_st, "completed_backtests": n_bt,
                 "portfolio_value": pf["total_value"], "simulated_return": pf["total_return"],
                 "max_drawdown": (hist["metrics"] or {}).get("max_drawdown"), "sharpe": (hist["metrics"] or {}).get("sharpe")},
        "market": market, "top_movers": movers, "recent_activity": activity[:8], "data_modes": data_modes,
        "demo_data_notice": "Some or all market data on this page is simulated demo data." if "demo" in data_modes else None,
        "portfolio_currency": pf["portfolio"]["currency"],
    }
