from __future__ import annotations

import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.market_data import InstrumentOut, PricesOut, UploadOut
from app.services import market_data_service as md
from app.utils.errors import Unprocessable
from app.utils.rate_limit import rate_limit
from app.utils.validation import validate_date_range

router = APIRouter(tags=["market-data"])


@router.get("/instruments", response_model=list[InstrumentOut])
def instruments(q: str = Query("", max_length=50), asset_type: str | None = Query(None, pattern="^(index|equity)$"),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    return md.list_instruments(db, user, q, asset_type)


@router.get("/instruments/{instrument_id}", response_model=InstrumentOut)
def instrument(instrument_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return md.instrument_out(db, md.visible_instrument(db, user, instrument_id))


@router.get("/instruments/{instrument_id}/prices", response_model=PricesOut)
def prices(instrument_id: int, start: date | None = None, end: date | None = None,
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    validate_date_range(start, end)
    return md.prices_payload(db, user, instrument_id, start, end)


@router.get("/instruments/{instrument_id}/export.csv")
def export_prices(instrument_id: int, start: date | None = None, end: date | None = None,
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    validate_date_range(start, end)
    p = md.prices_payload(db, user, instrument_id, start, end)
    out = io.StringIO()
    w = csv.writer(out)
    inst = p["instrument"]
    src = inst["data_source"]
    w.writerow([f"# {inst['symbol']} | source: {src['name'] if src else 'unknown'} | freshness: {src['freshness'] if src else 'unknown'} | {p['freshness_note']}"])
    w.writerow(["date", "open", "high", "low", "close", "volume", "daily_return"])
    for b in p["bars"]:
        w.writerow([b["date"], b["open"], b["high"], b["low"], b["close"], b["volume"], "" if b["daily_return"] is None else b["daily_return"]])
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{inst["symbol"]}.csv"'})


@router.post("/market-data/upload", response_model=UploadOut, status_code=201, dependencies=[Depends(rate_limit("upload", 20, 3600))])
async def upload(file: UploadFile = File(...), symbol: str = Form(..., max_length=20), name: str = Form("", max_length=200),
                 exchange: str = Form("NSE", max_length=20), asset_type: str = Form("equity"),
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit = get_settings().max_upload_mb * 1024 * 1024
    payload = await file.read(limit + 1)
    if len(payload) > limit:
        raise Unprocessable(f"File exceeds {get_settings().max_upload_mb} MB.")
    return md.upload_csv(db, user, file.filename, payload, symbol, name, exchange, asset_type)
