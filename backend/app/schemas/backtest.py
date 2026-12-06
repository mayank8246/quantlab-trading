from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.strategy import StrategyType


class BacktestIn(BaseModel):
    name: str = Field(default="", max_length=200)
    # either reference a saved strategy or give an inline configuration
    strategy_id: int | None = None
    strategy_type: StrategyType | None = None
    parameters: dict[str, float] = Field(default_factory=dict)
    allow_short: bool = False

    instrument_id: int
    benchmark_instrument_id: int | None = None
    start: date | None = None
    end: date | None = None

    initial_capital: float = Field(default=1_000_000.0, gt=0, le=1e12)
    commission_bps: float = Field(default=3.0, ge=0, le=500)
    slippage_bps: float = Field(default=5.0, ge=0, le=1000)
    execution: Literal["next_open", "next_close"] = "next_open"
    position_sizing: Literal["fixed_fraction", "fixed_quantity"] = "fixed_fraction"
    position_size: float = Field(default=1.0, gt=0, le=1_000_000)
    allow_fractional: bool = False

    validation_mode: Literal["full", "out_of_sample", "walk_forward"] = "out_of_sample"
    optimise: bool = False  # choose parameters on the training window only (needs out_of_sample/walk_forward)
    selection_metric: Literal["sharpe", "cagr", "calmar", "sortino", "total_return"] = "sharpe"
    test_fraction: float = Field(default=0.3, ge=0.05, le=0.7)
    train_bars: int = Field(default=504, ge=20, le=5000)
    test_bars: int = Field(default=126, ge=20, le=2000)

    @model_validator(mode="after")
    def _checks(self):
        if self.strategy_id is None and self.strategy_type is None:
            raise ValueError("Provide strategy_id or strategy_type")
        if self.start and self.end and self.start > self.end:
            raise ValueError("start must not be after end")
        if self.optimise and self.validation_mode == "full":
            raise ValueError("optimise requires validation_mode out_of_sample or walk_forward (otherwise the result is overfit)")
        return self
