from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.portfolio import TransactionIn
from app.services import portfolio_service as svc

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("")
def overview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.overview(db, user)


@router.post("/transactions", status_code=201)
def transact(body: TransactionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.add_transaction(db, user, body)


@router.get("/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.history(db, user)
