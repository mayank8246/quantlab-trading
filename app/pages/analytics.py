import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine import statistics as stx  # noqa: E402

st.title("Analytics")
ctx = C.require_context(min_bars=30)
df = ctx["df"]

kind = st.radio("Return type", ["Simple", "Log"], horizontal=True)
rets = stx.simple_returns(df["close"]) if kind == "Simple" else stx.log_returns(df["close"])

st.subheader("Summary statistics")
summary = stx.summary_statistics(rets)
st.dataframe(
    pd.DataFrame({"value": {k: C.format_metric(k, v) if k not in ("count",) else f"{int(v):,}" for k, v in summary.items()}}),
    use_container_width=True,
)
with st.expander("What do these mean – and when do they mislead?"):
    for name, info in stx.METRIC_EXPLANATIONS.items():
        st.markdown(f"**{name}** – {info['definition']}  \n`{info['formula']}`  \n*Limitation:* {info['limitation']}")

c1, c2 = st.columns(2)
with c1:
    h = stx.histogram_with_normal(rets, bins=50)
    fig, ax = C.plt.subplots(figsize=(5.5, 3.4))
    ax.bar(h["centres"], h["density"], width=(h["centres"][1] - h["centres"][0]), color=C.COLORS["strategy"], alpha=0.6, label="Observed")
    ax.plot(h["centres"], h["normal"], color=C.COLORS["bad"], lw=1.5, label="Normal, same mean/std")
    ax.set_title("Return distribution"); ax.legend()
    C.show_fig(fig)
    jb = stx.normality_test(rets)
    st.caption(
        f"Jarque–Bera = {jb['statistic']:.1f}, p = {jb['p_value']:.4f} → "
        + ("normality rejected (fat tails / skew)." if jb["p_value"] < 0.05 else "no evidence against normality.")
    )
with c2:
    window = st.slider("Rolling volatility window (bars)", 5, 126, 21)
    rv = stx.rolling_volatility(rets, window)
    fig, ax = C.plt.subplots(figsize=(5.5, 3.4))
    ax.plot(rv.index, rv, color=C.COLORS["accent"], lw=1.1)
    ax.set_title(f"Annualised volatility ({window}-bar rolling)")
    C.show_fig(fig)

st.subheader("Autocorrelation of returns")
ac = stx.autocorrelation(rets, 10)
bound = 1.96 / len(rets) ** 0.5
fig, ax = C.plt.subplots(figsize=(10, 2.8))
ax.bar(ac.index, ac.values, color=C.COLORS["strategy"])
ax.axhline(bound, color=C.COLORS["bad"], ls="--", lw=1); ax.axhline(-bound, color=C.COLORS["bad"], ls="--", lw=1)
ax.set_title("Lag autocorrelation (dashed = approx. 95% noise band)"); ax.set_xlabel("lag")
C.show_fig(fig)
st.caption("Bars inside the dashed band are statistically indistinguishable from zero: no evidence of exploitable serial dependence.")

st.subheader("Cross-asset correlation")
universe = C.all_clean_universe()
if len(universe) < 2:
    st.info("Add at least two CSV files to `data/raw/` to see a correlation matrix (run `scripts/generate_sample_data.py`).")
else:
    cols = st.multiselect("Instruments", list(universe), default=list(universe))
    if len(cols) >= 2:
        panel = pd.DataFrame({k: universe[k]["close"].pct_change() for k in cols}).dropna()
        corr = stx.correlation_matrix(panel)
        fig, ax = C.plt.subplots(figsize=(5.2, 4.2))
        im = ax.imshow(corr.values, vmin=-1, vmax=1, cmap="RdBu_r")
        ax.set_xticks(range(len(cols)), cols); ax.set_yticks(range(len(cols)), cols); ax.grid(False)
        for i in range(len(cols)):
            for j in range(len(cols)):
                ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", fontsize=9)
        fig.colorbar(im, ax=ax); ax.set_title(f"Daily-return correlation ({len(panel)} common days)")
        C.show_fig(fig)
        st.caption("Correlation is linear, unstable over time, and tends to rise in crises.")
