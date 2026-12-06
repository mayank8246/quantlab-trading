from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

StrategyType = Literal["sma_crossover", "ema_crossover", "momentum", "mean_reversion"]


class StrategyIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    type: StrategyType
    description: str = Field(default="", max_length=2000)
    allow_short: bool = False
    position_sizing: Literal["fixed_fraction", "fixed_quantity"] = "fixed_fraction"
    position_size: float = Field(default=1.0, gt=0, le=1_000_000)
    parameters: dict[str, float] = Field(default_factory=dict)


class StrategyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    type: str
    description: str
    allow_short: bool
    position_sizing: str
    position_size: float
    parameters: dict[str, float]
    rules: list[str]
    created_at: datetime
    updated_at: datetime
