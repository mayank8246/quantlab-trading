"""QUANTLAB web API + static frontend (FastAPI).

    python -m uvicorn webapp.server:app --port 8000

The server is stateless: every request names a dataset and a full configuration, and
the engine is deterministic, so saving an experiment simply re-runs it and stores the
result. All numbers come from the same ``engine`` package that the tests cover.
"""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from database.database import DEFAULT_DB_PATH, Database, sanitise  # noqa: E402
from engine import statistics as stx  # noqa: E402
from engine.backtester import EXECUTION_MODES, BacktestConfig  # noqa: E402
from engine.data_engine import (  # noqa: E402
    clean_ohlcv,
    generate_synthetic_ohlcv,
    list_datasets,
    load_ohlcv,
    normalise_columns,
    validate_ohlcv,
)
from engine.experiment import ExperimentOutput, run_experiment, save  # noqa: E402
from engine.reports import DISCLAIMER, experiment_markdown, experiment_pdf  # noqa: E402
from engine.risk_engine import RISK_NOTES, risk_commentary  # noqa: E402
from engine.strategies import STRATEGIES  # noqa: E402
from engine.validation import SELECTION_METRICS, walk_forward  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
SYNTHETIC = "SYNTHETIC"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

app = FastAPI(title="QUANTLAB", docs_url="/api/docs", openapi_url="/api/openapi.json")
_db: Database | None = None
_uploads: dict[str, bytes] = {}
_cache: dict[tuple, dict] = {}


def db() -> Database:
    global _db
    if _db is None:
        _db = Database(DEFAULT_DB_PATH)
    return _db


def ok(payload) -> JSONResponse:
    return JSONResponse(sanitise(payload))


@app.exception_handler(ValueError)
async def value_error_handler(_: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(KeyError)
async def key_error_handler(_: Request, exc: KeyError):
    return JSONResponse({"detail": str(exc.args[0]) if exc.args else "not found"}, status_code=404)


# ------------------------------------------------------------------ datasets
def _is_dirty(name: str) -> bool:
    return "dirty" in name.lower()


def dataset_names() -> list[str]:
    return [p.name for p in list_datasets(RAW_DIR)] + [f"upload:{n}" for n in _uploads] + [SYNTHETIC]


def load_dataset(name: str, seed: int = 42, days: int = 1500) -> dict:
    if name == SYNTHETIC:
        key = (name, seed, days)
        if key not in _cache:
            raw = generate_synthetic_ohlcv(n_days=days, seed=seed)
            _cache[key] = _prepare(raw, f"SYNTH-{seed}", "synthetic")
        return _cache[key]
    if name.startswith("upload:"):
        up = name.removeprefix("upload:")
        if up not in _uploads:
            raise KeyError(f"Unknown upload {up!r}")
        key = (name, len(_uploads[up]), hash(_uploads[up]))
        if key not in _cache:
            _cache[key] = _prepare(normalise_columns(pd.read_csv(io.BytesIO(_uploads[up]))), Path(up).stem.upper(), "upload")
        return _cache[key]
    path = next((p for p in list_datasets(RAW_DIR) if p.name == name), None)  # whitelist: no path traversal
    if path is None:
        raise KeyError(f"Unknown dataset {name!r}")
    key = (name, path.stat().st_mtime)
    if key not in _cache:
        _cache[key] = _prepare(load_ohlcv(path), path.stem.upper(), "file")
    return _cache[key]


def _prepare(raw: pd.DataFrame, symbol: str, source: str) -> dict:
    clean, log = clean_ohlcv(raw)
    return {"raw": raw, "clean": clean, "report": validate_ohlcv(raw), "log": log, "symbol": symbol, "source": source}


def sliced(ds: dict, start: str | None, end: str | None, min_bars: int = 3) -> pd.DataFrame:
    df = ds["clean"]
    if start or end:
        df = df.loc[pd.Timestamp(start) if start else None : pd.Timestamp(end) if end else None]
    if len(df) < min_bars:
        raise ValueError(f"Selected range has {len(df)} bars; need at least {min_bars}.")
    return df


def dates(index) -> list[str]:
    return [d.strftime("%Y-%m-%d") for d in index]


@app.get("/api/datasets")
def api_datasets():
    items = []
    for n in dataset_names():
        items.append({"name": n, "label": n.replace("upload:", "Uploaded: ") if n != SYNTHETIC else "Synthetic generator"})
    return ok({"datasets": items, "disclaimer": DISCLAIMER})


@app.post("/api/upload")
async def api_upload(request: Request, name: str):
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)[:60] or "upload.csv"
    body = await request.body()
    if len(body) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 10 MB).")
    try:
        normalise_columns(pd.read_csv(io.BytesIO(body)))
    except Exception as exc:
        raise HTTPException(422, f"Not a valid OHLCV CSV: {exc}") from exc
    _uploads[safe] = body
    return ok({"name": f"upload:{safe}"})


@app.get("/api/data")
def api_data(dataset: str, start: str | None = None, end: str | None = None, seed: int = 42, days: int = 1500):
    ds = load_dataset(dataset, seed, days)
    df = sliced(ds, start, end)
    per_year = df["close"].groupby(df.index.year).count()
    raw_preview = ds["raw"].head(20).reset_index()
    raw_preview["date"] = raw_preview["date"].astype(str)
    rets = df["close"].pct_change().dropna()
    return ok(
        {
            "symbol": ds["symbol"],
            "source": ds["source"],
            "full_range": [str(ds["clean"].index.min().date()), str(ds["clean"].index.max().date())],
            "n_bars": len(df),
            "dates": dates(df.index),
            **{c: df[c].round(6).tolist() for c in ("open", "high", "low", "close", "volume")},
            "quality": ds["report"].to_dict(),
            "cleaning_log": ds["log"],
            "coverage": {"years": per_year.index.astype(int).tolist(), "bars": per_year.tolist()},
            "raw_preview": raw_preview.astype(object).where(raw_preview.notna(), None).to_dict("records"),
            "buy_hold_return": float(df["close"].iloc[-1] / df["close"].iloc[0] - 1),
            "max_drawdown": float((df["close"] / df["close"].cummax() - 1).min()),
            "annualised_volatility": stx.annualised_volatility(rets),
        }
    )


@app.get("/api/data/clean.csv")
def api_clean_csv(dataset: str, seed: int = 42, days: int = 1500):
    ds = load_dataset(dataset, seed, days)
    return Response(
        ds["clean"].to_csv(), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{ds["symbol"]}_clean.csv"'},
    )


@app.get("/api/analytics")
def api_analytics(
    dataset: str, start: str | None = None, end: str | None = None, kind: str = "simple",
    window: int = 21, seed: int = 42, days: int = 1500,
):
    if kind not in ("simple", "log"):
        raise ValueError("kind must be 'simple' or 'log'")
    if not 5 <= window <= 252:
        raise ValueError("window must be between 5 and 252")
    ds = load_dataset(dataset, seed, days)
    df = sliced(ds, start, end, min_bars=30)
    rets = stx.simple_returns(df["close"]) if kind == "simple" else stx.log_returns(df["close"])
    h = stx.histogram_with_normal(rets, bins=50)
    rv = stx.rolling_volatility(rets, window).dropna()
    ac = stx.autocorrelation(rets, 10)

    corr = None
    universe = {}
    for p in list_datasets(RAW_DIR):
        if _is_dirty(p.stem):
            continue
        clean = load_dataset(p.name)["clean"]
        if len(clean) > 30:
            universe[p.stem.upper()] = clean["close"].pct_change()
    if len(universe) >= 2:
        panel = pd.DataFrame(universe).dropna()
        c = stx.correlation_matrix(panel)
        corr = {"labels": list(c.columns), "matrix": c.round(4).values.tolist(), "n_days": len(panel)}
    return ok(
        {
            "summary": stx.summary_statistics(rets),
            "normality": stx.normality_test(rets),
            "histogram": {k: v.tolist() for k, v in h.items()},
            "rolling_vol": {"dates": dates(rv.index), "values": rv.tolist(), "window": window},
            "autocorr": {"lags": ac.index.tolist(), "values": ac.tolist(), "bound": 1.96 / len(rets) ** 0.5},
            "correlation": corr,
            "explanations": stx.METRIC_EXPLANATIONS,
        }
    )


# ---------------------------------------------------------------- strategies
@app.get("/api/strategies")
def api_strategies():
    out = {}
    for key, cls in STRATEGIES.items():
        if key == "buy_and_hold":
            continue
        out[key] = {
            "name": cls.name,
            "hypothesis": cls.hypothesis,
            "params": {
                n: {"type": "int" if t is int else "float", "default": d, "min": lo, "max": hi, "step": st}
                for n, (t, d, lo, hi, st) in cls.PARAM_SPECS.items()
            },
            "grid": cls.DEFAULT_GRID,
        }
    return ok({"strategies": out, "selection_metrics": list(SELECTION_METRICS), "execution_modes": list(EXECUTION_MODES)})


class RunRequest(BaseModel):
    dataset: str
    start: str | None = None
    end: str | None = None
    synthetic_seed: int = Field(42, ge=0, le=10_000_000)
    synthetic_days: int = Field(1500, ge=100, le=20_000)
    strategy: str
    params: dict = {}
    optimise: bool = True
    metric: str = "sharpe"
    allow_short: bool = False
    test_fraction: float = Field(0.3, ge=0.05, le=0.7)
    commission_bps: float = Field(1.0, ge=0, le=500)
    slippage_bps: float = Field(5.0, ge=0, le=1000)
    execution: str = "next_open"
    initial_capital: float = Field(100_000.0, gt=0)
    risk_free_rate: float = Field(0.0, ge=0, le=0.5)


class SaveRequest(RunRequest):
    name: str = Field(..., min_length=1, max_length=200)
    notes: str = Field("", max_length=5000)


class WalkForwardRequest(RunRequest):
    train_bars: int = Field(504, ge=20, le=5000)
    test_bars: int = Field(126, ge=20, le=2000)
    anchored: bool = False


def _config(r: RunRequest) -> BacktestConfig:
    return BacktestConfig(
        initial_capital=r.initial_capital, commission_bps=r.commission_bps, slippage_bps=r.slippage_bps,
        execution=r.execution, risk_free_rate=r.risk_free_rate,
    )


def _execute(r: RunRequest, name: str | None = None, notes: str = "", persist: bool = False):
    if r.strategy not in STRATEGIES or r.strategy == "buy_and_hold":
        raise KeyError(f"Unknown strategy {r.strategy!r}")
    ds = load_dataset(r.dataset, r.synthetic_seed, r.synthetic_days)
    df = sliced(ds, r.start, r.end, min_bars=150)
    cls = STRATEGIES[r.strategy]
    out = run_experiment(
        df, ds["symbol"], r.strategy, r.params, _config(r), r.test_fraction,
        cls.DEFAULT_GRID if r.optimise else None, r.metric, r.allow_short,
        name=name, notes=notes, db=db() if persist else None,
    )
    return out, df


def _run_payload(out: ExperimentOutput, df: pd.DataFrame) -> dict:
    res = out.result
    f = res.frame
    trades = res.trades.copy()
    for c in ("entry_date", "exit_date"):
        trades[c] = trades[c].dt.strftime("%Y-%m-%d")
    return {
        "experiment_id": out.experiment_id,
        "symbol": out.symbol,
        "strategy": out.strategy_key,
        "strategy_name": res.strategy_name,
        "params": out.params,
        "selection": out.selection,
        "oos_is_clean": out.oos_is_clean,
        "split_date": str(out.split_date.date()),
        "fingerprint": out.fingerprint,
        "causality_violations": out.causality_violations,
        "config": res.config.to_dict(),
        "series": {
            "dates": dates(f.index),
            "equity": f["equity"].round(2).tolist(),
            "benchmark_equity": f["benchmark_equity"].round(2).tolist(),
            "drawdown": f["drawdown"].round(6).tolist(),
            "benchmark_drawdown": f["benchmark_drawdown"].round(6).tolist(),
            "position": f["position"].tolist(),
            "net_return": f["net_return"].round(8).tolist(),
            "benchmark_return": f["benchmark_return"].round(8).tolist(),
        },
        "trades": trades.to_dict("records"),
        "metrics": out.metrics,
        "in_sample": out.in_sample,
        "out_of_sample": out.out_of_sample,
        "benchmark": out.benchmark,
        "benchmark_out_of_sample": out.benchmark_out_of_sample,
        "search": None if out.oos_search is None else out.oos_search.grid_table.head(15).to_dict("records"),
        "commentary": risk_commentary(out.metrics, out.benchmark),
        "risk_notes": RISK_NOTES,
    }


@app.post("/api/run")
def api_run(req: RunRequest):
    out, df = _execute(req)
    return ok(_run_payload(out, df))


@app.post("/api/walk_forward")
def api_walk_forward(req: WalkForwardRequest):
    if req.strategy not in STRATEGIES or req.strategy == "buy_and_hold":
        raise KeyError(f"Unknown strategy {req.strategy!r}")
    ds = load_dataset(req.dataset, req.synthetic_seed, req.synthetic_days)
    df = sliced(ds, req.start, req.end, min_bars=150)
    cls = STRATEGIES[req.strategy]
    wf = walk_forward(df, cls, cls.DEFAULT_GRID, _config(req), req.train_bars, req.test_bars,
                      metric=req.metric, anchored=req.anchored, allow_short=req.allow_short)
    eq = (1 + pd.DataFrame({"s": wf.oos_returns, "b": wf.benchmark_oos_returns})).cumprod()
    windows = wf.windows.copy()
    for c in ("train_start", "train_end", "test_start", "test_end"):
        windows[c] = windows[c].dt.strftime("%Y-%m-%d")
    return ok(
        {
            "windows": windows.to_dict("records"),
            "metrics": wf.oos_metrics,
            "benchmark_metrics": wf.benchmark_oos_metrics,
            "series": {"dates": dates(eq.index), "strategy": eq["s"].round(6).tolist(), "benchmark": eq["b"].round(6).tolist()},
        }
    )


# --------------------------------------------------------------- experiments
@app.post("/api/experiments")
def api_save(req: SaveRequest):
    out, df = _execute(req, name=req.name, notes=req.notes, persist=True)
    return ok({"id": out.experiment_id})


@app.get("/api/experiments")
def api_experiments():
    return ok({"experiments": db().list_experiments().to_dict("records")})


def _experiment(exp_id: int) -> dict:
    exp = db().get_experiment(exp_id)
    if exp is None:
        raise KeyError(f"Experiment {exp_id} not found")
    return exp


@app.get("/api/experiments/{exp_id}")
def api_experiment(exp_id: int):
    exp = _experiment(exp_id)
    eq = db().load_equity(exp_id)
    return ok(
        {
            "experiment": exp,
            "markdown": experiment_markdown(exp),
            "series": {
                "dates": dates(eq.index),
                "equity": eq["equity"].tolist(),
                "benchmark_equity": eq["benchmark_equity"].tolist(),
                "drawdown": eq["drawdown"].tolist(),
            },
            "trades_count": len(db().load_trades(exp_id)),
        }
    )


@app.delete("/api/experiments/{exp_id}")
def api_delete(exp_id: int):
    if not db().delete_experiment(exp_id):
        raise KeyError(f"Experiment {exp_id} not found")
    return ok({"deleted": exp_id})


@app.get("/api/experiments/{exp_id}/export.{fmt}")
def api_export(exp_id: int, fmt: str):
    exp = _experiment(exp_id)
    name = f"experiment_{exp_id}"
    if fmt == "md":
        body, mime = experiment_markdown(exp).encode(), "text/markdown"
    elif fmt == "equity.csv" or fmt == "equity":
        body, mime = db().load_equity(exp_id).to_csv().encode(), "text/csv"
        name += "_equity"
        fmt = "csv"
    elif fmt == "trades":
        body, mime = db().load_trades(exp_id).to_csv(index=False).encode(), "text/csv"
        name += "_trades"
        fmt = "csv"
    elif fmt == "pdf":
        body, mime = experiment_pdf(exp, db().load_equity(exp_id)), "application/pdf"
    else:
        raise KeyError(f"Unknown export format {fmt!r}")
    return Response(body, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}.{fmt}"'})


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
