from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.analytics import CorrelationIn, ReturnsIn, VolatilityIn
from app.services import analytics_service as svc

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.post("/returns")
def returns(body: ReturnsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.returns_analysis(db, user, body)


@router.post("/volatility")
def volatility(body: VolatilityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.volatility_analysis(db, user, body)


@router.post("/correlation")
def correlation(body: CorrelationIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.correlation_analysis(db, user, body)
