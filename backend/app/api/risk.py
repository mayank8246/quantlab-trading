from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.services import risk_service

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/backtests/{backtest_id}")
def risk(backtest_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return risk_service.analyse(db, user, backtest_id)
