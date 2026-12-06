import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine.risk_engine import RISK_NOTES, risk_commentary  # noqa: E402
from engine.statistics import rolling_volatility  # noqa: E402

st.title("Risk Analytics")
run = C.require_run()
f = run.result.frame
st.write(f"**{run.result.strategy_name}** `{run.params}` on **{run.symbol}**")

keys = ["annualised_volatility", "sharpe", "sortino", "max_drawdown", "max_drawdown_duration_bars", "calmar",
        "var_95", "cvar_95", "worst_period", "skewness", "excess_kurtosis", "beta", "alpha_annualised"]
st.dataframe(
    C.metrics_frame({"Full period": run.metrics, "In-sample": run.in_sample, "Out-of-sample": run.out_of_sample,
                     "Buy & hold": run.benchmark}, keys),
    use_container_width=True,
)

c1, c2 = st.columns(2)
with c1:
    fig, ax = C.plt.subplots(figsize=(5.5, 3.4))
    ax.fill_between(f.index, f["drawdown"], 0, color=C.COLORS["strategy"], alpha=0.5, label="Strategy")
    ax.plot(f.index, f["benchmark_drawdown"], color=C.COLORS["benchmark"], lw=1, label="Buy & hold")
    ax.axvline(run.split_date, color=C.COLORS["accent"], ls="--", lw=1)
    ax.set_title("Drawdown from peak"); ax.legend(loc="lower left")
    C.show_fig(fig)
with c2:
    vs = rolling_volatility(f["net_return"], 63)
    vb = rolling_volatility(f["benchmark_return"], 63)
    fig, ax = C.plt.subplots(figsize=(5.5, 3.4))
    ax.plot(vs.index, vs, color=C.COLORS["strategy"], label="Strategy")
    ax.plot(vb.index, vb, color=C.COLORS["benchmark"], label="Buy & hold")
    ax.set_title("Rolling 63-bar volatility (annualised)"); ax.legend()
    C.show_fig(fig)

r = f["net_return"].iloc[1:]
var95 = run.metrics["var_95"]
fig, ax = C.plt.subplots(figsize=(10, 3))
ax.hist(r[r != 0], bins=60, color=C.COLORS["strategy"], alpha=0.7)
ax.axvline(-var95, color=C.COLORS["bad"], ls="--", label=f"95% historical VaR = {var95:.2%}")
ax.set_title("Distribution of non-zero strategy returns"); ax.legend()
C.show_fig(fig)
st.caption(f"{(r == 0).mean():.0%} of bars had zero return because the strategy was flat; VaR/CVaR above use all bars.")

st.subheader("Commentary")
for note in risk_commentary(run.metrics, run.benchmark):
    st.write(f"- {note}")
if not np.isnan(run.out_of_sample.get("sharpe", np.nan)) and not np.isnan(run.in_sample.get("sharpe", np.nan)):
    gap = run.in_sample["sharpe"] - run.out_of_sample["sharpe"]
    if gap > 0.5:
        st.write(f"- Sharpe fell by {gap:.2f} from in-sample to out-of-sample: a classic overfitting warning sign.")

with st.expander("Assumptions behind these numbers", expanded=True):
    for n in RISK_NOTES:
        st.write(f"- {n}")
