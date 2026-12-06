from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class TransactionIn(BaseModel):
    instrument_id: int
    side: Literal["buy", "sell"]
    quantity: float = Field(gt=0, le=1e9)
    price: float | None = Field(default=None, gt=0, description="Defaults to the close on executed_on")
    fees: float = Field(default=0.0, ge=0)
    executed_on: date | None = None
    note: str = Field(default="", max_length=500)


class PortfolioCreateIn(BaseModel):
    name: str = Field(default="Paper portfolio", min_length=1, max_length=120)
    initial_cash: float = Field(default=1_000_000.0, gt=0, le=1e12)
