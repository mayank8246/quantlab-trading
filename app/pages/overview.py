import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine.risk_engine import compute_risk_metrics  # noqa: E402

st.title("QUANTLAB · Research Overview")
st.caption("Quantitative trading research & backtesting platform")
C.disclaimer()

ctx = C.require_context()
df = ctx["df"]
cfg = C.backtest_config()
rets = df["close"].pct_change().dropna()
m = compute_risk_metrics(rets, cfg.periods_per_year, cfg.risk_free_rate)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Instrument", ctx["symbol"])
c2.metric("Bars", f"{len(df):,}")
c3.metric("Last close", f"{df['close'].iloc[-1]:,.2f}")
c4.metric("Buy & hold return", f"{m['total_return']:.1%}")
c5.metric("Max drawdown", f"{m['max_drawdown']:.1%}")
st.caption(f"Date range: {df.index.min().date()} → {df.index.max().date()} · source: {ctx['source']} · returns are close-to-close")

rep = ctx["report"]
if rep.is_clean:
    st.success("Data quality: no issues found in the raw file.")
else:
    st.warning(f"Data quality: {len(rep.issues)} issue(s) in the raw file were repaired by the cleaning policy. See **Market Data**.")

fig, ax = C.plt.subplots(figsize=(10, 3.4))
ax.plot(df.index, df["close"], color=C.COLORS["strategy"], lw=1.2)
ax.set_title(f"{ctx['symbol']} close")
C.show_fig(fig)

left, right = st.columns([3, 2])
with left:
    st.subheader("Recent experiments")
    exps = C.get_db().list_experiments()
    if exps.empty:
        st.info("No saved experiments yet. Run one in **Strategy Lab** and save it.")
    else:
        view = exps.head(5)[["id", "name", "strategy", "cagr", "sharpe", "max_drawdown", "oos_sharpe"]].copy()
        for col in ("cagr", "max_drawdown"):
            view[col] = view[col].map(lambda v: C.format_metric(col, v))
        for col in ("sharpe", "oos_sharpe"):
            view[col] = view[col].map(lambda v: C.format_metric(col, v))
        st.dataframe(view, hide_index=True, use_container_width=True)
with right:
    st.subheader("Research workflow")
    st.markdown(
        "1. **Market Data** – load, validate, clean\n"
        "2. **Analytics** – returns, volatility, correlation\n"
        "3. **Strategy Lab** – state a hypothesis, set parameters\n"
        "4. **Backtesting** – costs, slippage, benchmark, walk-forward\n"
        "5. **Risk Analytics** – drawdown, Sharpe, VaR\n"
        "6. **Reports** – save and export reproducible results"
    )
