import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine.backtester import EXECUTION_MODES  # noqa: E402
from engine.data_engine import normalise_columns  # noqa: E402

st.title("Settings")
s = C.settings()

st.subheader("Backtest assumptions")
c1, c2, c3 = st.columns(3)
s["commission_bps"] = c1.number_input("Commission (bps per side)", 0.0, 200.0, float(s["commission_bps"]), 0.5)
s["slippage_bps"] = c2.number_input("Slippage (bps per side)", 0.0, 500.0, float(s["slippage_bps"]), 0.5)
s["execution"] = c3.selectbox("Execution", EXECUTION_MODES, index=EXECUTION_MODES.index(s["execution"]))
c4, c5, c6 = st.columns(3)
s["initial_capital"] = c4.number_input("Initial capital", 1_000.0, 1e9, float(s["initial_capital"]), 1_000.0)
s["risk_free_rate"] = c5.number_input("Risk-free rate (annual)", 0.0, 0.25, float(s["risk_free_rate"]), 0.005, format="%.3f")
s["test_fraction"] = c6.slider("Default hold-out fraction", 0.1, 0.5, float(s["test_fraction"]), 0.05)
st.caption("1 bps = 0.01%. Costs apply to every unit of turnover. Changing these affects the *next* experiment you run.")

st.subheader("Data source")
st.write(f"Raw CSV folder: `{C.RAW_DIR.relative_to(C.ROOT)}` · processed folder: `{C.PROC_DIR.relative_to(C.ROOT)}`")
st.write("CSV files need Date, Open, High, Low, Close, Volume columns (e.g. a Yahoo Finance export). Drop them into the raw folder, or upload below.")
up = st.file_uploader("Upload an OHLCV CSV (kept in memory for this session only)", type="csv")
if up is not None and up.name not in C.uploaded():
    payload = up.getvalue()
    try:
        normalise_columns(pd.read_csv(io.BytesIO(payload)))
    except Exception as exc:
        st.error(f"Not a valid OHLCV file: {exc}")
    else:
        C.uploaded()[up.name] = payload
        st.rerun()

st.markdown("**Synthetic generator** (offline, reproducible; random walk with volatility regimes – contains no exploitable edge)")
d1, d2 = st.columns(2)
s["synthetic_seed"] = int(d1.number_input("Seed", 0, 10_000_000, int(s["synthetic_seed"])))
s["synthetic_days"] = int(d2.number_input("Days", 100, 20_000, int(s["synthetic_days"]), 100))

st.subheader("Storage")
st.write(f"SQLite database: `{s['db_path']}`")
n = len(C.get_db().list_experiments())
st.write(f"{n} saved experiment(s). Raw data is never modified by the app.")

st.subheader("Display")
st.caption("Trading days per year: 252 (fixed). All charts use close-to-close simple returns unless stated.")
