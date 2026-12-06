"""Configurable external provider (generic CSV-over-HTTP). DISABLED unless QL_PROVIDER_URL_TEMPLATE is set.

Use only data sources whose terms permit it, with your own API key (QL_PROVIDER_API_KEY). QUANTLAB never scrapes
websites or bypasses restrictions, and never labels data 'live' unless the configured provider is live.
"""

from __future__ import annotations

from datetime import date

import httpx
import pandas as pd

from app.config import get_settings
from app.engines.data_engine import DataError, read_csv_bytes
from app.providers.base import InstrumentInfo, MarketDataProvider


class ProviderUnavailable(RuntimeError):
    pass


class HttpCsvProvider(MarketDataProvider):
    name = "External CSV provider"
    kind = "provider"

    def __init__(self):
        s = get_settings()
        if not s.provider_url_template:
            raise ProviderUnavailable("No external provider is configured (set QL_PROVIDER_URL_TEMPLATE).")
        self.template, self.key = s.provider_url_template, s.provider_api_key
        self.freshness = s.provider_freshness if s.provider_freshness in ("live", "delayed", "historical") else "delayed"

    def search(self, query: str) -> list[InstrumentInfo]:
        return [InstrumentInfo(query.strip().upper(), query.strip().upper())] if query.strip() else []

    def fetch_history(self, symbol: str, start: date | None = None, end: date | None = None) -> pd.DataFrame:
        url = self.template.format(symbol=symbol, start=start or "", end=end or "", api_key=self.key)
        try:
            r = httpx.get(url, timeout=15.0, follow_redirects=False)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(f"Provider request failed: {type(exc).__name__}") from exc
        try:
            return read_csv_bytes(r.content)
        except DataError as exc:
            raise ProviderUnavailable(f"Provider returned unusable data: {exc}") from exc
