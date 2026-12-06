"""Market-data provider interface. Providers return normalised, validated OHLCV frames; they never touch the database."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

import pandas as pd

FRESHNESS = ("live", "delayed", "historical", "demo")


@dataclass(frozen=True)
class InstrumentInfo:
    symbol: str
    name: str
    exchange: str = "NSE"
    asset_type: str = "equity"
    currency: str = "INR"
    timezone: str = "Asia/Kolkata"


class MarketDataProvider(ABC):
    name: str
    kind: str  # csv_upload | provider | sample
    freshness: str

    @abstractmethod
    def search(self, query: str) -> list[InstrumentInfo]: ...

    @abstractmethod
    def fetch_history(self, symbol: str, start: date | None = None, end: date | None = None) -> pd.DataFrame: ...
