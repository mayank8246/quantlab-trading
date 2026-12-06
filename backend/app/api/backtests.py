from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.backtest import BacktestIn
from app.services import backtest_service as svc
from app.utils.rate_limit import rate_limit

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.post("", status_code=201, dependencies=[Depends(rate_limit("backtest", 30, 60))])
def run(body: BacktestIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bt = svc.run(db, user, body)
    return svc.detail(db, user, bt.id)


@router.get("")
def list_(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.list_backtests(db, user)


@router.get("/{backtest_id}")
def get(backtest_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.detail(db, user, backtest_id)


@router.get("/{backtest_id}/trades")
def trades(backtest_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.trades(db, user, backtest_id)


@router.delete("/{backtest_id}", status_code=204)
def delete(backtest_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete(db, user, backtest_id)
