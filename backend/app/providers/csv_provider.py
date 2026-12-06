"""CSV upload provider: parse + normalise + validate + clean a user-supplied OHLCV file."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.engines.data_engine import DataError, QualityReport, clean_ohlcv, read_csv_bytes, validate_ohlcv


@dataclass
class ParsedUpload:
    clean: pd.DataFrame
    report: QualityReport
    log: dict


class CsvUploadProvider:
    name = "User CSV upload"
    kind = "csv_upload"
    freshness = "historical"

    def parse(self, payload: bytes, timezone: str = "Asia/Kolkata") -> ParsedUpload:
        raw = read_csv_bytes(payload, timezone)
        report = validate_ohlcv(raw)
        clean, log = clean_ohlcv(raw)
        if len(clean) < 30:
            raise DataError(f"Only {len(clean)} valid rows after cleaning; at least 30 are required.")
        return ParsedUpload(clean, report, log)
