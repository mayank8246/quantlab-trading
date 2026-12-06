"""Paper (simulated) portfolio. Average-cost accounting; holdings are maintained transactionally with the log.

Rules: no leverage (cash can't go negative), no short selling, prices must lie within the day's [low, high] of the
stored data (so paper fills are realistic), transactions are chronological, dates can't be after the latest data.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.engines.risk_engine import compute_metrics, max_drawdown
from app.models.instrument import Instrument
from app.models.market_data import MarketData
from app.models.portfolio import Portfolio, PortfolioHolding, PortfolioTransaction
from app.models.user import User
from app.services import market_data_service as md
from app.utils.calculations import clean_dict, clean_float
from app.utils.errors import NotFound, Unprocessable

EPS = 1e-9


def default_portfolio(db: Session, user: User) -> Portfolio:
    p = db.scalar(select(Portfolio).where(Portfolio.user_id == user.id).order_by(Portfolio.id))
    if p is None:
        p = Portfolio(user_id=user.id, name="Paper portfolio", initial_cash=1_000_000.0, cash_balance=1_000_000.0)
        db.add(p)
        db.commit()
    return p


def _bar(db: Session, instrument_id: int, on: date | None):
    stmt = select(MarketData).where(MarketData.instrument_id == instrument_id)
    stmt = stmt.where(MarketData.trade_date == on) if on else stmt.order_by(MarketData.trade_date.desc()).limit(1)
    return db.scalar(stmt)


def add_transaction(db: Session, user: User, req) -> dict:
    pf = default_portfolio(db, user)
    inst = md.visible_instrument(db, user, req.instrument_id)
    latest = _bar(db, inst.id, None)
    if latest is None:
        raise Unprocessable(f"{inst.symbol} has no price data.")
    on = req.executed_on or latest.trade_date
    if on > latest.trade_date:
        raise Unprocessable(f"No data after {latest.trade_date}; paper trades must use dates with stored prices.")
    bar = _bar(db, inst.id, on)
    if bar is None:
        raise Unprocessable(f"{inst.symbol} has no price bar on {on} (not a trading day in the stored data).")
    last_tx = db.scalar(select(func.max(PortfolioTransaction.executed_on)).where(PortfolioTransaction.portfolio_id == pf.id))
    if last_tx and on < last_tx:
        raise Unprocessable(f"Transactions must be entered in date order (last transaction was on {last_tx}).")
    price = req.price if req.price is not None else bar.close
    if not (bar.low - EPS <= price <= bar.high + EPS):
        raise Unprocessable(f"Price {price} is outside the day's range [{bar.low}, {bar.high}] on {on}.")

    holding = db.scalar(select(PortfolioHolding).where(PortfolioHolding.portfolio_id == pf.id, PortfolioHolding.instrument_id == inst.id))
    realised = 0.0
    if req.side == "buy":
        cost = req.quantity * price + req.fees
        if cost > pf.cash_balance + EPS:
            raise Unprocessable(f"Insufficient cash: need {cost:,.2f}, have {pf.cash_balance:,.2f}.")
        pf.cash_balance = max(pf.cash_balance - cost, 0.0)
        if holding is None:
            db.add(PortfolioHolding(portfolio_id=pf.id, instrument_id=inst.id, quantity=req.quantity, avg_cost=cost / req.quantity))
        else:  # fees are part of the cost basis
            total_q = holding.quantity + req.quantity
            holding.avg_cost = (holding.quantity * holding.avg_cost + cost) / total_q
            holding.quantity = total_q
    else:
        if holding is None or req.quantity > holding.quantity + EPS:
            have = 0.0 if holding is None else holding.quantity
            raise Unprocessable(f"Cannot sell {req.quantity}: you hold {have}. Short selling is not supported in the paper portfolio.")
        realised = req.quantity * (price - holding.avg_cost) - req.fees
        holding.realised_pnl += realised
        holding.quantity -= req.quantity
        pf.cash_balance += req.quantity * price - req.fees
        if holding.quantity <= EPS:
            db.delete(holding)
    tx = PortfolioTransaction(portfolio_id=pf.id, instrument_id=inst.id, side=req.side, quantity=req.quantity, price=price,
                              fees=req.fees, executed_on=on, realised_pnl=realised, note=req.note)
    db.add(tx)
    db.commit()
    return {"id": tx.id, "side": tx.side, "quantity": tx.quantity, "price": tx.price, "fees": tx.fees, "executed_on": tx.executed_on,
            "realised_pnl": tx.realised_pnl, "symbol": inst.symbol}


def overview(db: Session, user: User) -> dict:
    pf = default_portfolio(db, user)
    holdings, mv, unreal = [], 0.0, 0.0
    for h in db.scalars(select(PortfolioHolding).where(PortfolioHolding.portfolio_id == pf.id)):
        inst = db.get(Instrument, h.instrument_id)
        last = _bar(db, h.instrument_id, None)
        px = last.close
        value = h.quantity * px
        mv += value
        pnl = h.quantity * (px - h.avg_cost)
        unreal += pnl
        holdings.append({"instrument_id": inst.id, "symbol": inst.symbol, "name": inst.name, "quantity": h.quantity, "avg_cost": h.avg_cost,
                         "last_price": px, "last_price_date": last.trade_date, "market_value": value, "unrealised_pnl": pnl,
                         "unrealised_pnl_pct": pnl / (h.quantity * h.avg_cost) if h.avg_cost else None, "realised_pnl": h.realised_pnl})
    realised = float(db.scalar(select(func.coalesce(func.sum(PortfolioTransaction.realised_pnl), 0.0)).where(PortfolioTransaction.portfolio_id == pf.id)))
    total = pf.cash_balance + mv
    allocation = [{"label": "Cash", "value": pf.cash_balance}] + [{"label": h["symbol"], "value": h["market_value"]} for h in holdings]
    for a in allocation:
        a["weight"] = a["value"] / total if total else 0.0
    txs = db.scalars(select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id == pf.id).order_by(PortfolioTransaction.executed_on.desc(), PortfolioTransaction.id.desc()))
    names = {i.id: i.symbol for i in db.scalars(select(Instrument))}
    return {
        "portfolio": {"id": pf.id, "name": pf.name, "currency": pf.currency, "initial_cash": pf.initial_cash},
        "cash": pf.cash_balance, "market_value": mv, "total_value": total, "unrealised_pnl": unreal, "realised_pnl": realised,
        "total_return": total / pf.initial_cash - 1.0, "holdings": holdings, "allocation": allocation,
        "transactions": [{"id": t.id, "symbol": names.get(t.instrument_id), "side": t.side, "quantity": t.quantity, "price": t.price,
                          "fees": t.fees, "executed_on": t.executed_on, "realised_pnl": t.realised_pnl, "note": t.note} for t in txs],
        "disclaimer": "Paper portfolio: simulated transactions only. No real money, no broker.",
    }


def history(db: Session, user: User) -> dict:
    """Daily portfolio value, replayed from the transaction log and stored closes (never stored twice)."""
    pf = default_portfolio(db, user)
    txs = list(db.scalars(select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id == pf.id)
                          .order_by(PortfolioTransaction.executed_on, PortfolioTransaction.id)))
    if not txs:
        return {"dates": [], "total_value": [], "cash": [], "holdings_value": [], "metrics": None, "initial_cash": pf.initial_cash}
    ids = sorted({t.instrument_id for t in txs})
    start = txs[0].executed_on
    closes = {}
    for i in ids:
        rows = db.execute(select(MarketData.trade_date, MarketData.close).where(MarketData.instrument_id == i, MarketData.trade_date >= start)
                          .order_by(MarketData.trade_date)).all()
        closes[i] = pd.Series({pd.Timestamp(d): c for d, c in rows})
    px = pd.DataFrame(closes).sort_index().ffill()
    cash, qty = pf.initial_cash, {i: 0.0 for i in ids}
    k, tot, cashs, hv = 0, [], [], []
    for d in px.index:
        while k < len(txs) and pd.Timestamp(txs[k].executed_on) <= d:
            t = txs[k]
            sign = 1 if t.side == "buy" else -1
            qty[t.instrument_id] += sign * t.quantity
            cash += -sign * t.quantity * t.price - t.fees
            k += 1
        h = sum(q * px.at[d, i] for i, q in qty.items() if q and not np.isnan(px.at[d, i]))
        tot.append(cash + h); cashs.append(cash); hv.append(h)
    s = pd.Series(tot, index=px.index)
    r = s.pct_change().dropna()
    metrics = None
    if len(r) > 2:
        m = compute_metrics(r, 252, 0.0)
        metrics = clean_dict({"total_return": float(s.iloc[-1] / pf.initial_cash - 1), "max_drawdown": max_drawdown(pd.concat([pd.Series([pf.initial_cash]), s], ignore_index=True)),
                              "sharpe": m["sharpe"], "annualised_volatility": m["annualised_volatility"]})
    return {"dates": [d.strftime("%Y-%m-%d") for d in px.index], "total_value": [clean_float(v) for v in tot], "cash": [clean_float(v) for v in cashs],
            "holdings_value": [clean_float(v) for v in hv], "metrics": metrics, "initial_cash": pf.initial_cash}
