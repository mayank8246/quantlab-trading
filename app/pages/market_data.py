import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import common as C  # noqa: E402

st.title("Market Data")
ctx = C.require_context()
df, rep, log = ctx["df"], ctx["report"], ctx["log"]

tab_prices, tab_quality, tab_export = st.tabs(["Prices & volume", "Data quality", "Raw vs cleaned & export"])

with tab_prices:
    fig, (a1, a2) = C.plt.subplots(2, 1, figsize=(10, 5.5), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    a1.fill_between(df.index, df["low"], df["high"], color=C.COLORS["strategy"], alpha=0.18, label="Daily high–low range")
    a1.plot(df.index, df["close"], color=C.COLORS["strategy"], lw=1.1, label="Close")
    a1.set_title(f"{ctx['symbol']} price"); a1.legend(loc="upper left")
    a2.bar(df.index, df["volume"], color=C.COLORS["benchmark"], width=1.0)
    a2.set_title("Volume")
    fig.tight_layout()
    C.show_fig(fig)
    st.dataframe(df.tail(15).style.format("{:,.2f}"), use_container_width=True)

with tab_quality:
    st.subheader("Raw file validation")
    c = st.columns(5)
    c[0].metric("Rows", f"{rep.n_rows:,}")
    c[1].metric("Duplicate dates", rep.duplicate_dates)
    c[2].metric("Missing prices", sum(rep.missing_values[k] for k in ("open", "high", "low", "close")))
    c[3].metric("Invalid prices", rep.invalid_prices)
    c[4].metric("Largest gap (days)", rep.largest_gap_days)
    if rep.is_clean:
        st.success("No issues detected.")
    else:
        st.warning("Issues found in the raw data:")
        for issue in rep.issues:
            st.write(f"- {issue}")
    st.subheader("Cleaning log (policy applied to produce the processed data)")
    st.dataframe(pd.Series(log, name="rows").to_frame(), use_container_width=True)
    st.caption(
        "Policy: drop unparseable dates → sort → keep last duplicate → drop rows with missing/invalid prices → "
        "missing volume = 0. Prices are never forward-filled (that would invent data)."
    )
    st.subheader("Coverage")
    per_year = df["close"].groupby(df.index.year).count()
    fig, ax = C.plt.subplots(figsize=(10, 2.8))
    ax.bar(per_year.index.astype(str), per_year.values, color=C.COLORS["strategy"])
    ax.set_title("Bars per calendar year (≈252 expected for a full year)")
    C.show_fig(fig)

with tab_export:
    st.write(f"Raw rows: **{len(ctx['raw']):,}** → cleaned rows: **{len(ctx['clean']):,}**")
    st.caption("Raw files in `data/raw/` are never modified; cleaned data is written to `data/processed/`.")
    st.download_button("Download cleaned CSV", ctx["clean"].to_csv().encode(), f"{ctx['symbol']}_clean.csv", "text/csv")
    if ctx["source"] == "file" and st.button("Save cleaned data to data/processed/"):
        C.PROC_DIR.mkdir(parents=True, exist_ok=True)
        out = C.PROC_DIR / f"{Path(ctx['choice']).stem}_clean.csv"
        ctx["clean"].to_csv(out)
        st.success(f"Wrote {out.relative_to(C.ROOT)}")
    with st.expander("First rows of the raw data as delivered"):
        st.dataframe(ctx["raw"].head(20), use_container_width=True)
