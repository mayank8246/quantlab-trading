import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine.strategies import STRATEGIES  # noqa: E402
from engine.validation import walk_forward  # noqa: E402

st.title("Backtesting")
run = C.require_run()
res, df = run.result, st.session_state["last_run_df"]
cfg = res.config

st.write(f"**{res.strategy_name}** `{run.params}` on **{run.symbol}** · {df.index[0].date()} → {df.index[-1].date()}")

if run.causality_violations:
    st.error(f"Look-ahead detected: signals changed when future data was removed (probes {run.causality_violations}). Results are invalid.")
else:
    st.success("Causality check passed: signals depend only on past data.")
if not run.oos_is_clean:
    st.warning(
        "Parameters were supplied by you, possibly after seeing this data, so the out-of-sample column may be optimistic. "
        "Use *Optimise on training data only* for a clean test."
    )

st.dataframe(
    C.metrics_frame(
        {"Full period": run.metrics, "In-sample": run.in_sample, "Out-of-sample": run.out_of_sample,
         "Buy & hold (full)": run.benchmark, "Buy & hold (OOS)": run.benchmark_out_of_sample},
        ["total_return", "cagr", "annualised_volatility", "sharpe", "max_drawdown", "exposure", "n_trades", "win_rate", "profit_factor"],
    ),
    use_container_width=True,
)

f = res.frame
fig, (a1, a2) = C.plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
a1.plot(f.index, f["equity"], color=C.COLORS["strategy"], label="Strategy (after costs)")
a1.plot(f.index, f["benchmark_equity"], color=C.COLORS["benchmark"], label="Buy & hold (same costs)")
a1.axvline(run.split_date, color=C.COLORS["accent"], ls="--", lw=1.2, label="Train / test split")
a1.set_title("Equity curve"); a1.legend()
a2.fill_between(f.index, f["position"], 0, step="post", color=C.COLORS["strategy"], alpha=0.5)
a2.set_title("Position held"); a2.set_yticks([-1, 0, 1])
fig.tight_layout()
C.show_fig(fig)

tab_trades, tab_assump, tab_grid, tab_wf = st.tabs(["Trades", "Assumptions", "Parameter search", "Walk-forward"])
with tab_trades:
    if res.trades.empty:
        st.info("No trades were generated.")
    else:
        t = res.trades.copy()
        t["return"] = t["return"].map(lambda v: f"{v:.2%}")
        st.dataframe(t, hide_index=True, use_container_width=True)
        st.download_button("Download trades CSV", res.trades.to_csv(index=False).encode(), "trades.csv", "text/csv")
with tab_assump:
    st.markdown(
        f"- **Execution:** {cfg.execution.replace('_', ' ')} — a signal computed at the close of bar *d* is filled on bar *d+1*.\n"
        f"- **Costs:** commission {cfg.commission_bps} bps + slippage {cfg.slippage_bps} bps per unit of turnover "
        f"(a long→short flip counts twice).\n"
        f"- **Benchmark:** buy & hold, same costs and timing.\n"
        f"- **Position size:** 100% of equity, long (or short if enabled); no leverage, no borrow fees, no taxes, no market impact.\n"
        f"- **Capital:** {cfg.initial_capital:,.0f}; **risk-free rate** {cfg.risk_free_rate:.2%}.\n"
        f"- **Data fingerprint:** `{run.fingerprint}`"
    )
with tab_grid:
    if run.oos_search is None:
        st.info("Parameters were fixed by you; no search was performed.")
    else:
        st.write(f"Grid searched on data **before {run.split_date.date()}** only. Best first:")
        st.dataframe(run.oos_search.grid_table.head(15), hide_index=True, use_container_width=True)
        st.caption("If many combinations score similarly, the choice is fragile; if only one does, suspect overfitting.")
with tab_wf:
    cls = STRATEGIES[run.strategy_key]
    if not cls.DEFAULT_GRID:
        st.info("Walk-forward needs a parameter grid; this strategy has none.")
    else:
        st.write("Re-optimise on a rolling training window, then trade the next unseen window. Only stitched out-of-sample returns are reported.")
        c1, c2, c3 = st.columns(3)
        train_bars = c1.number_input("Training bars", 100, 2000, 504, 21)
        test_bars = c2.number_input("Test bars", 21, 500, 126, 21)
        anchored = c3.checkbox("Anchored (growing) training window")
        if st.button("Run walk-forward"):
            try:
                with st.spinner("Optimising each window…"):
                    st.session_state["walk_forward"] = walk_forward(
                        df, cls, cls.DEFAULT_GRID, cfg, int(train_bars), int(test_bars),
                        anchored=anchored, allow_short=run.params.get("allow_short", False),
                    )
            except ValueError as exc:
                st.error(str(exc))
        wf = st.session_state.get("walk_forward")
        if wf is not None:
            st.dataframe(
                C.metrics_frame({"Walk-forward OOS": wf.oos_metrics, "Buy & hold (same bars)": wf.benchmark_oos_metrics},
                                ["total_return", "cagr", "sharpe", "max_drawdown"]),
                use_container_width=True,
            )
            eq = (1 + pd.DataFrame({"Strategy OOS": wf.oos_returns, "Buy & hold": wf.benchmark_oos_returns})).cumprod()
            fig, ax = C.plt.subplots(figsize=(10, 3.4))
            ax.plot(eq.index, eq["Strategy OOS"], color=C.COLORS["strategy"], label="Strategy (stitched OOS)")
            ax.plot(eq.index, eq["Buy & hold"], color=C.COLORS["benchmark"], label="Buy & hold")
            ax.set_title("Walk-forward out-of-sample growth of 1"); ax.legend()
            C.show_fig(fig)
            st.dataframe(wf.windows, hide_index=True, use_container_width=True)
