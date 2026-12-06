from __future__ import annotations

from pydantic import BaseModel, Field


class ReportIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    hypothesis: str = Field(default="", max_length=5000)
    summary: str = Field(default="", max_length=5000)
    notes: str = Field(default="", max_length=20000)
    backtest_ids: list[int] = Field(min_length=1, max_length=10)
