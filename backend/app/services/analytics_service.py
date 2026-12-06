from __future__ import annotations

import pandas as pd
from sqlalchemy.orm import Session

from app.engines import statistics_engine as se
from app.models.user import User
from app.services import market_data_service as md
from app.utils.calculations import clean_dict, clean_float
from app.utils.errors import Unprocessable


def _dates(idx) -> list[str]:
    return [d.strftime("%Y-%m-%d") for d in idx]


def _series(s: pd.Series) -> list:
    return [clean_float(v) for v in s]


def returns_analysis(db: Session, user: User, p) -> dict:
    inst = md.visible_instrument(db, user, p.instrument_id)
    df = md.load_prices(db, inst, p.start, p.end, min_bars=30)
    r = se.simple_returns(df["close"]) if p.kind == "simple" else se.log_returns(df["close"])
    cum = se.cumulative_returns(r)
    return {
        "instrument": md.instrument_out(db, inst), "kind": p.kind, "freshness_note": md.freshness_note(db, inst),
        "dates": _dates(r.index), "returns": _series(r), "cumulative_returns": _series(cum),
        "summary": clean_dict(se.summary(r)),
        "rolling_mean_close": {"window": p.rolling_window, "dates": _dates(df.index), "values": _series(se.rolling_mean(df["close"], p.rolling_window)),
                               "close": _series(df["close"])},
        "distribution": se.distribution(r),
        "explanations": se.EXPLANATIONS,
    }


def volatility_analysis(db: Session, user: User, p) -> dict:
    inst = md.visible_instrument(db, user, p.instrument_id)
    df = md.load_prices(db, inst, p.start, p.end, min_bars=max(30, p.window + 2))
    r = se.simple_returns(df["close"])
    rv = se.rolling_volatility(r, p.window).dropna()
    return {
        "instrument": md.instrument_out(db, inst), "annualised_volatility": clean_float(se.annualised_volatility(r)),
        "daily_std": clean_float(r.std(ddof=1)), "window": p.window, "dates": _dates(rv.index), "rolling_volatility": _series(rv),
        "convention": "Daily sample std (n-1) × sqrt(252).",
    }


def correlation_analysis(db: Session, user: User, p) -> dict:
    ids = list(dict.fromkeys(p.instrument_ids))
    if len(ids) < 2:
        raise Unprocessable("Select at least two different instruments.")
    cols = {}
    for i in ids:
        inst = md.visible_instrument(db, user, i)
        cols[inst.symbol] = se.simple_returns(md.load_prices(db, inst, p.start, p.end, min_bars=30)["close"])
    panel = pd.DataFrame(cols).dropna()
    if len(panel) < 20:
        raise Unprocessable("Fewer than 20 overlapping trading days between the selected instruments.")
    c = se.correlation_matrix(panel)
    return {"labels": list(c.columns), "matrix": [[clean_float(v) for v in row] for row in c.to_numpy()], "n_days": len(panel),
            "note": "Pearson correlation of daily simple returns on common dates."}
