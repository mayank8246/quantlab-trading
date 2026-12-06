"""QUANTLAB dashboard entry point.

    streamlit run app/main.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="QUANTLAB", page_icon="📈", layout="wide")

from app import common  # noqa: E402

common.settings()
common.build_sidebar()

pages = [
    st.Page("pages/overview.py", title="Overview", icon="🏠", default=True),
    st.Page("pages/market_data.py", title="Market Data", icon="🗂️"),
    st.Page("pages/analytics.py", title="Analytics", icon="📊"),
    st.Page("pages/strategy_lab.py", title="Strategy Lab", icon="🧪"),
    st.Page("pages/backtesting.py", title="Backtesting", icon="⏱️"),
    st.Page("pages/risk_analysis.py", title="Risk Analytics", icon="🛡️"),
    st.Page("pages/reports.py", title="Reports", icon="📄"),
    st.Page("pages/settings.py", title="Settings", icon="⚙️"),
]
st.navigation(pages).run()
