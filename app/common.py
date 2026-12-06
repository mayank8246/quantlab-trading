"""Shared helpers for the Streamlit dashboard (state, data loading, plotting)."""

from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from database.database import DEFAULT_DB_PATH, Database  # noqa: E402
from engine.backtester import BacktestConfig  # noqa: E402
from engine.data_engine import (  # noqa: E402
    clean_ohlcv,
    generate_synthetic_ohlcv,
    list_datasets,
    load_ohlcv,
    normalise_columns,
    validate_ohlcv,
)
from engine.reports import DISCLAIMER, format_metric  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
SYNTHETIC_LABEL = "Synthetic (seeded generator)"

DEFAULT_SETTINGS = {
    "initial_capital": 100_000.0,
    "commission_bps": 1.0,
    "slippage_bps": 5.0,
    "execution": "next_open",
    "risk_free_rate": 0.0,
    "test_fraction": 0.3,
    "synthetic_seed": 42,
    "synthetic_days": 1500,
    "db_path": str(DEFAULT_DB_PATH),
}

plt.rcParams.update(
    {
        "figure.dpi": 110,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
    }
)
COLORS = {"strategy": "#1f77b4", "benchmark": "#7f7f7f", "bad": "#d62728", "good": "#2ca02c", "accent": "#ff7f0e"}


# ------------------------------------------------------------------ settings
def settings() -> dict:
    return st.session_state.setdefault("settings", dict(DEFAULT_SETTINGS))


def backtest_config() -> BacktestConfig:
    s = settings()
    return BacktestConfig(
        initial_capital=float(s["initial_capital"]),
        commission_bps=float(s["commission_bps"]),
        slippage_bps=float(s["slippage_bps"]),
        execution=s["execution"],
        risk_free_rate=float(s["risk_free_rate"]),
    )


@st.cache_resource
def _db(path: str) -> Database:
    return Database(path)


def get_db() -> Database:
    return _db(settings()["db_path"])


# ------------------------------------------------------------------- loading
@st.cache_data(show_spinner=False)
def _load_file(path: str, mtime: float):
    raw = load_ohlcv(path)
    clean, log = clean_ohlcv(raw)
    return raw, clean, validate_ohlcv(raw), log


@st.cache_data(show_spinner=False)
def _load_bytes(name: str, payload: bytes):
    raw = normalise_columns(pd.read_csv(io.BytesIO(payload)))
    clean, log = clean_ohlcv(raw)
    return raw, clean, validate_ohlcv(raw), log


@st.cache_data(show_spinner=False)
def _synthetic(seed: int, days: int):
    raw = generate_synthetic_ohlcv(n_days=days, seed=seed)
    clean, log = clean_ohlcv(raw)
    return raw, clean, validate_ohlcv(raw), log


def uploaded() -> dict[str, bytes]:
    return st.session_state.setdefault("uploaded", {})


def dataset_options() -> list[str]:
    files = [p.name for p in list_datasets(RAW_DIR)]
    ups = [f"Uploaded: {n}" for n in uploaded()]
    return files + ups + [SYNTHETIC_LABEL]


def load_choice(choice: str) -> dict:
    s = settings()
    if choice == SYNTHETIC_LABEL:
        raw, clean, report, log = _synthetic(int(s["synthetic_seed"]), int(s["synthetic_days"]))
        symbol, source = f"SYNTH-{s['synthetic_seed']}", "synthetic"
    elif choice.startswith("Uploaded: "):
        name = choice.removeprefix("Uploaded: ")
        raw, clean, report, log = _load_bytes(name, uploaded()[name])
        symbol, source = Path(name).stem.upper(), "upload"
    else:
        path = RAW_DIR / choice
        raw, clean, report, log = _load_file(str(path), path.stat().st_mtime)
        symbol, source = path.stem.upper(), "file"
    return {"choice": choice, "symbol": symbol, "source": source, "raw": raw, "clean": clean, "report": report, "log": log}


def all_clean_universe() -> dict[str, pd.DataFrame]:
    """Cleaned frames for every CSV in data/raw (used for cross-asset correlation)."""
    out = {}
    for p in list_datasets(RAW_DIR):
        try:
            _, clean, _, _ = _load_file(str(p), p.stat().st_mtime)
        except ValueError:
            continue
        if len(clean) > 30 and "dirty" not in p.stem.lower():
            out[p.stem.upper()] = clean
    return out


def build_sidebar() -> None:
    """Dataset + date-range selection; stores the working context in session state."""
    st.sidebar.header("Instrument")
    choice = st.sidebar.selectbox("Dataset", dataset_options(), key="dataset_choice")
    try:
        ctx = load_choice(choice)
    except Exception as exc:  # unreadable file -> tell the user, do not crash the app
        st.sidebar.error(f"Could not load {choice}: {exc}")
        st.session_state["ctx"] = None
        return
    clean = ctx["clean"]
    if len(clean) < 3:
        st.sidebar.error("Dataset has fewer than 3 valid rows after cleaning.")
        st.session_state["ctx"] = None
        return
    lo, hi = clean.index.min().date(), clean.index.max().date()
    picked = st.sidebar.date_input("Date range", value=(lo, hi), min_value=lo, max_value=hi, key=f"range::{choice}")
    if not (isinstance(picked, (tuple, list)) and len(picked) == 2):
        st.sidebar.info("Pick both a start and an end date.")
        st.session_state["ctx"] = None
        return
    df = clean.loc[pd.Timestamp(picked[0]) : pd.Timestamp(picked[1])]
    ctx["df"] = df
    ctx["range"] = (picked[0], picked[1])
    st.session_state["ctx"] = ctx
    st.sidebar.caption(f"{len(df):,} bars · {df.index.min().date()} → {df.index.max().date()}")
    st.sidebar.divider()
    st.sidebar.caption("Educational simulation only. Not investment advice.")


def require_context(min_bars: int = 3) -> dict:
    ctx = st.session_state.get("ctx")
    if not ctx:
        st.warning("No usable dataset selected. Choose one in the sidebar or add data in **Settings**.")
        st.stop()
    if len(ctx["df"]) < min_bars:
        st.warning(f"Selected range has only {len(ctx['df'])} bars; need at least {min_bars}. Widen the date range.")
        st.stop()
    return ctx


def require_run():
    run = st.session_state.get("last_run")
    if run is None:
        st.info("No experiment has been run yet. Go to **Strategy Lab**, configure a strategy and press *Run experiment*.")
        st.stop()
    return run


# ---------------------------------------------------------------- formatting
def metrics_frame(columns: dict[str, dict], keys: list[str]) -> pd.DataFrame:
    """Side-by-side formatted metrics. ``columns`` = {column title: metric dict}."""
    rows = {k: [format_metric(k, cols.get(k)) for cols in columns.values()] for k in keys if any(k in c for c in columns.values())}
    return pd.DataFrame(rows, index=list(columns)).T.rename_axis("metric")


def disclaimer() -> None:
    st.caption(DISCLAIMER)


def show_fig(fig) -> None:
    st.pyplot(fig, clear_figure=True)
    plt.close(fig)
