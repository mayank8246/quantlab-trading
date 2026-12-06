import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402
from engine.reports import experiment_markdown, experiment_pdf  # noqa: E402

st.title("Reports")
db = C.get_db()
exps = db.list_experiments()
if exps.empty:
    st.info("No saved experiments. Run one in **Strategy Lab** and press *Save experiment*.")
    st.stop()

view = exps.copy()
for col in ("cagr", "max_drawdown"):
    view[col] = view[col].map(lambda v, c=col: C.format_metric(c, v))
for col in ("sharpe", "oos_sharpe"):
    view[col] = view[col].map(lambda v, c=col: C.format_metric(c, v))
st.dataframe(view.drop(columns=["params"]), hide_index=True, use_container_width=True)
st.download_button("Download experiment log (CSV)", exps.to_csv(index=False).encode(), "experiments.csv", "text/csv")

st.subheader("Experiment details")
exp_id = st.selectbox("Experiment", exps["id"].tolist(), format_func=lambda i: f"#{i} · {exps.set_index('id').loc[i, 'name']}")
exp = db.get_experiment(int(exp_id))
eq = db.load_equity(int(exp_id))
trades = db.load_trades(int(exp_id))

st.markdown(experiment_markdown(exp))
c1, c2, c3, c4 = st.columns(4)
c1.download_button("Markdown", experiment_markdown(exp).encode(), f"experiment_{exp_id}.md", "text/markdown")
c2.download_button("Equity curve CSV", eq.to_csv().encode(), f"experiment_{exp_id}_equity.csv", "text/csv")
c3.download_button("Trades CSV", trades.to_csv(index=False).encode(), f"experiment_{exp_id}_trades.csv", "text/csv")
c4.download_button("PDF report", experiment_pdf(exp, eq), f"experiment_{exp_id}.pdf", "application/pdf")

st.subheader("Compare experiments")
picked = st.multiselect("Select two or more", exps["id"].tolist(), default=exps["id"].tolist()[:2])
if len(picked) >= 2:
    curves = {}
    for i in picked:
        e = db.load_equity(int(i))["equity"]
        curves[f"#{i}"] = e / e.iloc[0]
    fig, ax = C.plt.subplots(figsize=(10, 3.6))
    for label, series in curves.items():
        ax.plot(series.index, series, label=label)
    ax.set_title("Growth of 1 (each experiment on its own dataset/period)"); ax.legend()
    C.show_fig(fig)

with st.expander("Delete an experiment"):
    if st.checkbox(f"I understand experiment #{exp_id} will be permanently deleted"):
        if st.button("Delete"):
            db.delete_experiment(int(exp_id))
            st.rerun()
