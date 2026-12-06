"""Experiment reports: Markdown text and a 2-page PDF (matplotlib only, no extra deps)."""

from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from engine.risk_engine import RISK_NOTES, risk_commentary  # noqa: E402

DISCLAIMER = (
    "Educational research/simulation only. Backtested results do not guarantee future returns and are "
    "not investment advice."
)

_PCT = {"total_return", "cagr", "annualised_volatility", "max_drawdown", "var_95", "cvar_95",
        "win_rate", "exposure", "positive_periods_pct", "avg_trade_return", "avg_win", "avg_loss",
        "best_period", "worst_period", "mean", "median", "std", "min", "max", "annualised_mean",
        "positive_days_pct", "alpha_annualised"}
_INT = {"n_trades", "n_periods", "max_drawdown_duration_bars", "count"}


def _fmt(key: str, value) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and value != value:
        return "n/a"
    if isinstance(value, float) and value in (float("inf"), float("-inf")):
        return "∞" if value > 0 else "-∞"
    if key in _INT:
        return f"{int(round(value)):,}"
    if key in _PCT:
        return f"{value:.2%}" if key not in ("mean", "median", "std", "min", "max") else f"{value:.4%}"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


format_metric = _fmt

KEY_METRICS = [
    "total_return", "cagr", "annualised_volatility", "sharpe", "sortino", "max_drawdown", "calmar",
    "var_95", "cvar_95", "exposure", "n_trades", "win_rate", "profit_factor",
]


def _metric_rows(exp: dict) -> list[tuple[str, str, str, str, str]]:
    sections = [exp.get("metrics") or {}, exp.get("in_sample") or {}, exp.get("out_of_sample") or {},
                exp.get("benchmark") or {}]
    rows = []
    for key in KEY_METRICS:
        if any(key in s for s in sections):
            rows.append((key, *[_fmt(key, s.get(key)) for s in sections]))
    return rows


def experiment_markdown(exp: dict) -> str:
    cfg = exp.get("config") or {}
    lines = [
        f"# {exp['name']}",
        "",
        f"*Experiment #{exp['id']} · created {exp['created_at']} · code `{exp['code_version']}`*",
        "",
        f"> {DISCLAIMER}",
        "",
        "## Setup",
        f"- **Symbol:** {exp['symbol']}  ({exp['data_start']} → {exp['data_end']}, {exp['n_bars']} bars)",
        f"- **Dataset fingerprint:** `{exp['data_fingerprint']}`",
        f"- **Strategy:** {exp['strategy']}  `{exp['params']}`",
        f"- **Parameter selection:** {exp['param_selection']}"
        + ("" if exp["param_selection"] == "train_only_grid_search"
           else "  ⚠️ parameters were supplied by the user; out-of-sample figures may be optimistic"),
        f"- **Execution:** {cfg.get('execution')}, commission {cfg.get('commission_bps')} bps, "
        f"slippage {cfg.get('slippage_bps')} bps, capital {cfg.get('initial_capital'):,.0f}",
        f"- **Train/test split date:** {exp.get('split_date')}",
        "",
        "## Metrics",
        "| Metric | Full period | In-sample | Out-of-sample | Buy & hold (full) |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {k} | {a} | {b} | {c} | {d} |" for k, a, b, c, d in _metric_rows(exp)]
    notes = risk_commentary(exp.get("metrics") or {}, exp.get("benchmark"))
    lines += ["", "## Commentary"] + [f"- {n}" for n in notes]
    lines += ["", "## Assumptions and limitations"] + [f"- {n}" for n in RISK_NOTES]
    if exp.get("notes"):
        lines += ["", "## Researcher notes", exp["notes"]]
    return "\n".join(lines) + "\n"


def experiment_pdf(exp: dict, equity: pd.DataFrame) -> bytes:
    """Page 1: setup + metrics table + commentary. Page 2: equity curve and drawdown."""
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.07, 0.95, exp["name"], fontsize=16, weight="bold")
        fig.text(0.07, 0.925, f"Experiment #{exp['id']} · {exp['created_at']} · code {exp['code_version']}", fontsize=8)
        cfg = exp.get("config") or {}
        setup = [
            f"Symbol: {exp['symbol']}   ({exp['data_start']} to {exp['data_end']}, {exp['n_bars']} bars)",
            f"Strategy: {exp['strategy']}   {exp['params']}",
            f"Parameter selection: {exp['param_selection']}",
            f"Execution: {cfg.get('execution')}; commission {cfg.get('commission_bps')} bps; slippage {cfg.get('slippage_bps')} bps",
            f"Train/test split: {exp.get('split_date')}    Data fingerprint: {exp['data_fingerprint']}",
        ]
        fig.text(0.07, 0.89, "\n".join(setup), fontsize=8.5, va="top", linespacing=1.6)
        ax = fig.add_axes([0.07, 0.52, 0.86, 0.30])
        ax.axis("off")
        rows = _metric_rows(exp)
        table = ax.table(
            cellText=[list(r) for r in rows],
            colLabels=["Metric", "Full", "In-sample", "Out-of-sample", "Buy & hold"],
            loc="upper center", cellLoc="center",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.25)
        notes = risk_commentary(exp.get("metrics") or {}, exp.get("benchmark"))
        body = "Commentary\n" + "\n".join(f"- {n}" for n in notes) + f"\n\n{DISCLAIMER}"
        fig.text(0.07, 0.47, body, fontsize=8.5, va="top", wrap=True, linespacing=1.5)
        pdf.savefig(fig)
        plt.close(fig)

        fig, (a1, a2) = plt.subplots(2, 1, figsize=(8.27, 11.69), gridspec_kw={"height_ratios": [3, 1]}, sharex=True)
        a1.plot(equity.index, equity["equity"], label="Strategy")
        if "benchmark_equity" in equity and equity["benchmark_equity"].notna().any():
            a1.plot(equity.index, equity["benchmark_equity"], label="Buy & hold", alpha=0.8)
        if exp.get("split_date"):
            a1.axvline(pd.Timestamp(exp["split_date"]), color="grey", ls="--", lw=1, label="Train/test split")
        a1.set_title("Equity curve"); a1.legend(); a1.grid(alpha=0.3)
        a2.fill_between(equity.index, equity["drawdown"], 0, color="tab:red", alpha=0.4)
        a2.set_title("Strategy drawdown"); a2.grid(alpha=0.3)
        fig.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)
    return buf.getvalue()
