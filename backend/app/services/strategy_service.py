from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.strategy_engine import StrategyError, build_strategy
from app.models.strategy import Strategy, StrategyParameter
from app.models.user import User
from app.utils.errors import Conflict, NotFound, Unprocessable


def _resolve(body):
    try:
        strat = build_strategy(body.type, body.parameters, body.allow_short)
    except StrategyError as exc:
        raise Unprocessable(str(exc)) from exc
    if body.position_sizing == "fixed_fraction" and body.position_size > 1:
        raise Unprocessable("fixed_fraction position_size must be in (0, 1]")
    return strat


def to_out(s: Strategy) -> dict:
    strat = build_strategy(s.type, {p.name: p.value for p in s.parameters}, s.allow_short)
    return {
        "id": s.id, "name": s.name, "type": s.type, "description": s.description, "allow_short": s.allow_short,
        "position_sizing": s.position_sizing, "position_size": s.position_size,
        "parameters": {k: float(v) for k, v in strat.params.items()}, "rules": strat.rules(),
        "created_at": s.created_at, "updated_at": s.updated_at,
    }


def get_owned(db: Session, user: User, strategy_id: int) -> Strategy:
    s = db.scalar(select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user.id))
    if s is None:
        raise NotFound("Strategy")
    return s


def list_strategies(db: Session, user: User) -> list[dict]:
    return [to_out(s) for s in db.scalars(select(Strategy).where(Strategy.user_id == user.id).order_by(Strategy.updated_at.desc()))]


def _assign(s: Strategy, body, strat) -> None:
    s.name, s.type, s.description = body.name.strip(), body.type, body.description
    s.allow_short, s.position_sizing, s.position_size = body.allow_short, body.position_sizing, body.position_size
    s.parameters = [StrategyParameter(name=k, value=float(v)) for k, v in strat.params.items()]


def create(db: Session, user: User, body) -> dict:
    strat = _resolve(body)
    if db.scalar(select(Strategy).where(Strategy.user_id == user.id, Strategy.name == body.name.strip())):
        raise Conflict("You already have a strategy with this name")
    s = Strategy(user_id=user.id)
    _assign(s, body, strat)
    db.add(s)
    db.commit()
    return to_out(s)


def update(db: Session, user: User, strategy_id: int, body) -> dict:
    s = get_owned(db, user, strategy_id)
    strat = _resolve(body)
    clash = db.scalar(select(Strategy).where(Strategy.user_id == user.id, Strategy.name == body.name.strip(), Strategy.id != s.id))
    if clash:
        raise Conflict("You already have a strategy with this name")
    _assign(s, body, strat)
    db.commit()
    return to_out(s)


def delete(db: Session, user: User, strategy_id: int) -> None:
    db.delete(get_owned(db, user, strategy_id))  # backtests keep their own snapshot (FK SET NULL)
    db.commit()
