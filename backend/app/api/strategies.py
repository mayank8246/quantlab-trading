from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.engines.strategy_engine import catalogue
from app.models.user import User
from app.schemas.strategy import StrategyIn, StrategyOut
from app.services import strategy_service as svc

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.get("/catalogue")
def strategy_catalogue(user: User = Depends(current_user)):
    return catalogue()


@router.get("", response_model=list[StrategyOut])
def list_(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.list_strategies(db, user)


@router.post("", response_model=StrategyOut, status_code=201)
def create(body: StrategyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.create(db, user, body)


@router.get("/{strategy_id}", response_model=StrategyOut)
def get(strategy_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.to_out(svc.get_owned(db, user, strategy_id))


@router.put("/{strategy_id}", response_model=StrategyOut)
def update(strategy_id: int, body: StrategyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.update(db, user, strategy_id, body)


@router.delete("/{strategy_id}", status_code=204)
def delete(strategy_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    svc.delete(db, user, strategy_id)
