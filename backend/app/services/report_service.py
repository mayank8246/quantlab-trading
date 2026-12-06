"""Research reports: save experiments with notes, compare backtests, export CSV / PDF."""

from __future__ import annotations

import csv
import io
from xml.sax.saxutils import escape

from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.backtest import Backtest
from app.models.research import ReportItem, ResearchReport
from app.models.user import User
from app.services import backtest_service
from app.utils.errors import NotFound

DISCLAIMER = ("Simulated historical performance. Backtested results are not actual trading performance, do not guarantee future "
              "returns and are not investment advice.")
KEY = ["total_return", "cagr", "annualised_volatility", "sharpe", "sortino", "max_drawdown", "calmar", "var_95", "expected_shortfall_95", "beta"]
PCT = {"total_return", "cagr", "annualised_volatility", "max_drawdown", "var_95", "expected_shortfall_95"}


def fmt(k: str, v) -> str:
    if v is None:
        return "n/a"
    return f"{v:.2%}" if k in PCT else f"{v:.3f}"


def _owned(db: Session, user: User, report_id: int) -> ResearchReport:
    r = db.scalar(select(ResearchReport).where(ResearchReport.id == report_id, ResearchReport.user_id == user.id))
    if r is None:
        raise NotFound("Report")
    return r


def create(db: Session, user: User, body) -> dict:
    ids = list(dict.fromkeys(body.backtest_ids))
    for i in ids:
        backtest_service.get_owned(db, user, i)  # ownership check (404 for other users' backtests)
    rep = ResearchReport(user_id=user.id, title=body.title.strip(), hypothesis=body.hypothesis, summary=body.summary, notes=body.notes)
    rep.items = [ReportItem(backtest_id=i, position=n) for n, i in enumerate(ids)]
    db.add(rep)
    db.commit()
    return to_dict(db, user, rep)


def to_dict(db: Session, user: User, rep: ResearchReport) -> dict:
    bts = [backtest_service.summary(db, backtest_service.get_owned(db, user, it.backtest_id)) for it in rep.items]
    return {"id": rep.id, "title": rep.title, "hypothesis": rep.hypothesis, "summary": rep.summary, "notes": rep.notes,
            "created_at": rep.created_at, "backtests": bts}


def list_reports(db: Session, user: User) -> list[dict]:
    reps = db.scalars(select(ResearchReport).where(ResearchReport.user_id == user.id).order_by(ResearchReport.created_at.desc(), ResearchReport.id.desc()))
    return [{"id": r.id, "title": r.title, "summary": r.summary, "created_at": r.created_at, "n_backtests": len(r.items)} for r in reps]


def get(db: Session, user: User, report_id: int) -> dict:
    return to_dict(db, user, _owned(db, user, report_id))


def delete(db: Session, user: User, report_id: int) -> None:
    db.delete(_owned(db, user, report_id))
    db.commit()


def _rows(db: Session, user: User, rep: ResearchReport):
    return [backtest_service.detail(db, user, it.backtest_id) for it in rep.items]


def export_csv(db: Session, user: User, report_id: int) -> bytes:
    rep = _owned(db, user, report_id)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["# " + DISCLAIMER])
    w.writerow(["report", rep.title])
    w.writerow(["hypothesis", rep.hypothesis])
    w.writerow([])
    details = _rows(db, user, rep)
    w.writerow(["metric", "scope"] + [f"#{d['id']} {d['name']}" for d in details])
    for scope in ("full", "in_sample", "out_of_sample", "benchmark"):
        for k in KEY:
            vals = [d["metrics"].get(scope, {}).get(k) for d in details]
            if any(v is not None for v in vals):
                w.writerow([k, scope] + ["" if v is None else repr(round(v, 8)) for v in vals])
    w.writerow([])
    w.writerow(["config"] + [""] )
    for d in details:
        s = d["config_snapshot"]
        w.writerow([f"#{d['id']}", s["strategy"]["type"], str(s["strategy"]["params"]), s["instrument"]["symbol"], f"{d['start_date']}..{d['end_date']}",
                    f"commission={d['commission_bps']}bps", f"slippage={d['slippage_bps']}bps", d["execution"], s["param_selection"], d["data_fingerprint"]])
    return out.getvalue().encode("utf-8")


def export_pdf(db: Session, user: User, report_id: int) -> bytes:
    rep = _owned(db, user, report_id)
    details = _rows(db, user, rep)
    st = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=rep.title)
    el = [Paragraph(f"QUANTLAB research report: {escape(rep.title)}", st["Title"]),
          Paragraph(f"<i>{DISCLAIMER}</i>", st["Italic"]), Spacer(1, 6)]
    for label, text in (("Hypothesis", rep.hypothesis), ("Summary", rep.summary), ("Notes", rep.notes)):
        if text:
            el += [Paragraph(label, st["Heading3"]), Paragraph(escape(text).replace("\n", "<br/>"), st["BodyText"])]
    head = ["Metric (full period)"] + [f"#{d['id']}" for d in details]
    rows = [head] + [[k] + [fmt(k, d["metrics"].get("full", {}).get(k)) for d in details] for k in KEY]
    t = Table(rows, hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b2430")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8), ("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    el += [Spacer(1, 8), Paragraph("Performance and risk", st["Heading3"]), t, Spacer(1, 8)]
    for d in details:
        s = d["config_snapshot"]
        el.append(Paragraph(f"<b>#{d['id']} {escape(d['name'])}</b>: {s['strategy']['type']} {escape(str(s['strategy']['params']))} on {escape(s['instrument']['symbol'])}, "
                            f"{d['start_date']} to {d['end_date']}; parameters: {s['param_selection']}; costs {d['commission_bps']}+{d['slippage_bps']} bps; "
                            f"execution {d['execution']}; data: {s['instrument'].get('freshness')}.", st["BodyText"]))
    dr = Drawing(480, 190)
    lp = LinePlot()
    lp.x, lp.y, lp.width, lp.height = 40, 20, 420, 150
    palette = [colors.HexColor(c) for c in ("#2f6df6", "#d29922", "#3fb950", "#a371f7", "#f85149")]
    lp.data = [[(i, v / d["series"]["equity"][0]) for i, v in enumerate(d["series"]["equity"])] for d in details]
    for i in range(len(details)):
        lp.lines[i].strokeColor = palette[i % len(palette)]
        lp.lines[i].strokeWidth = 1
    dr.add(lp)
    el += [Spacer(1, 8), Paragraph("Growth of 1 (strategy equity, normalised)", st["Heading3"]), dr]
    el += [Paragraph("Assumptions and limitations", st["Heading3"])] + [Paragraph("• " + a, st["BodyText"]) for a in details[0]["config_snapshot"]["limitations"]]
    doc.build(el)
    return buf.getvalue()
