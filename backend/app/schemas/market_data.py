from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class DataSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    kind: str
    freshness: str


class InstrumentOut(BaseModel):
    id: int
    symbol: str
    name: str
    exchange: str
    asset_type: str
    currency: str
    timezone: str
    is_global: bool
    last_updated: datetime | None
    data_source: DataSourceOut | None
    first_date: date | None = None
    last_date: date | None = None
    n_bars: int = 0


class PriceBar(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    daily_return: float | None


class PricesOut(BaseModel):
    instrument: InstrumentOut
    bars: list[PriceBar]
    freshness_note: str


class UploadOut(BaseModel):
    instrument: InstrumentOut
    rows_imported: int
    quality: dict
    cleaning_log: dict
