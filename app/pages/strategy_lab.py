import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine.experiment import run_experiment  # noqa: E402
from engine.strategies import STRATEGIES  # noqa: E402
from engine.validation import SELECTION_METRICS  # noqa: E402

st.title("Strategy Lab")
st.caption("Each strategy is a *hypothesis to test*, not a method that is known to work.")
ctx = C.require_context(min_bars=150)
df = ctx["df"]
s = C.settings()

keys = [k for k in STRATEGIES if k != "buy_and_hold"]
key = st.selectbox("Strategy", keys, format_func=lambda k: STRATEGIES[k].name)
cls = STRATEGIES[key]
st.info(f"**Hypothesis.** {cls.hypothesis}")

mode = st.radio(
    "Parameter selection",
    ["Optimise on training data only (recommended)", "Fixed parameters (I choose)"],
    help="Optimising on the training window and reporting on a held-out test window gives an honest out-of-sample result. "
    "If you pick parameters by eye after looking at the full history, the 'out-of-sample' result is contaminated.",
)
optimise = mode.startswith("Optimise")
allow_short = st.checkbox("Allow short positions", value=False)

params, grid = {}, None
if optimise:
    metric = st.selectbox("Selection metric (training data)", SELECTION_METRICS)
    st.write("Search grid:")
    st.json(cls.DEFAULT_GRID)
    grid = cls.DEFAULT_GRID
else:
    metric = "sharpe"
    cols = st.columns(max(len(cls.PARAM_SPECS), 1))
    for col, (name, (typ, default, lo, hi, step)) in zip(cols, cls.PARAM_SPECS.items()):
        params[name] = col.slider(name, typ(lo), typ(hi), typ(default), typ(step))

test_fraction = st.slider("Hold-out (out-of-sample) fraction", 0.1, 0.5, float(s["test_fraction"]), 0.05)
cfg = C.backtest_config()
st.caption(
    f"Assumptions (change in Settings): {cfg.execution.replace('_', ' ')} execution · commission {cfg.commission_bps} bps · "
    f"slippage {cfg.slippage_bps} bps · capital {cfg.initial_capital:,.0f} · signals use only past data."
)

if st.button("▶ Run experiment", type="primary"):
    try:
        with st.spinner("Running backtest…"):
            out = run_experiment(
                df, ctx["symbol"], key, params, cfg, test_fraction, grid, metric, allow_short
            )
    except ValueError as exc:
        st.error(f"Could not run: {exc}")
    else:
        st.session_state["last_run"] = out
        st.session_state["last_run_df"] = df
        st.session_state.pop("walk_forward", None)
        st.success("Done. Open **Backtesting** and **Risk Analytics** for the full results.")

run = st.session_state.get("last_run")
if run is not None:
    st.subheader("Latest run")
    st.write(f"`{run.strategy_key}` {run.params} on **{run.symbol}** — parameter selection: *{run.selection}*")
    keys_ = ["cagr", "sharpe", "max_drawdown", "total_return"]
    st.dataframe(
        C.metrics_frame({"Strategy": run.metrics, "Buy & hold": run.benchmark}, keys_), use_container_width=True
    )
    st.divider()
    name = st.text_input("Experiment name", value=f"{run.strategy_key} on {run.symbol}")
    notes = st.text_area("Researcher notes (hypothesis, what you learned, what failed)")
    if st.button("💾 Save experiment to database"):
        from engine.experiment import save

        exp_id = save(C.get_db(), run, st.session_state["last_run_df"], name, notes)
        run.experiment_id = exp_id
        st.success(f"Saved as experiment #{exp_id}. Export it from **Reports**.")
