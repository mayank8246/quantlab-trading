from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class RangeIn(BaseModel):
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def _order(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("start must not be after end")
        return self


class ReturnsIn(RangeIn):
    instrument_id: int
    kind: Literal["simple", "log"] = "simple"
    rolling_window: int = Field(default=21, ge=2, le=252)


class VolatilityIn(RangeIn):
    instrument_id: int
    window: int = Field(default=21, ge=5, le=252)


class CorrelationIn(RangeIn):
    instrument_ids: list[int] = Field(min_length=2, max_length=15)
