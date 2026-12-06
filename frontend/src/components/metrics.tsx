import { Table } from "./ui/primitives";
import { num, pct, tone } from "@/lib/utils";
import type { Metrics } from "@/lib/types";

export const METRIC_ROWS: { key: string; label: string; kind: "pct" | "num" | "int"; hint: string }[] = [
  { key: "total_return", label: "Total return", kind: "pct", hint: "Growth over the whole period" },
  { key: "cagr", label: "CAGR", kind: "pct", hint: "Compound annual growth rate" },
  { key: "annualised_volatility", label: "Annualised volatility", kind: "pct", hint: "Std of returns × √252" },
  { key: "sharpe", label: "Sharpe ratio", kind: "num", hint: "Excess return per unit of volatility" },
  { key: "sortino", label: "Sortino ratio", kind: "num", hint: "Like Sharpe but penalises only downside" },
  { key: "max_drawdown", label: "Max drawdown", kind: "pct", hint: "Worst peak-to-trough fall" },
  { key: "calmar", label: "Calmar ratio", kind: "num", hint: "CAGR ÷ |max drawdown|" },
  { key: "var_95", label: "VaR 95% (1 day loss)", kind: "pct", hint: "Loss exceeded on only 5% of days (historical), shown as a positive loss" },
  { key: "expected_shortfall_95", label: "Expected shortfall 95%", kind: "pct", hint: "Average loss on the days worse than VaR, shown as a positive loss" },
  { key: "beta", label: "Beta", kind: "num", hint: "Sensitivity to the benchmark" },
  { key: "alpha_annualised", label: "Alpha (annualised)", kind: "pct", hint: "Return unexplained by beta" },
  { key: "n_trades", label: "Trades", kind: "int", hint: "Completed + open trades" },
  { key: "win_rate", label: "Win rate", kind: "pct", hint: "Share of profitable trades" },
];

const SIGNED = new Set(["total_return", "cagr", "max_drawdown", "alpha_annualised"]);

export function fmtMetric(kind: string, v: number | null | undefined) {
  return kind === "pct" ? pct(v) : kind === "int" ? (v == null ? "n/a" : String(Math.round(v))) : num(v);
}

export function MetricsTable({ columns }: { columns: { title: string; metrics: Metrics | undefined }[] }) {
  const rows = METRIC_ROWS.filter((r) => columns.some((c) => c.metrics?.[r.key] != null));
  return (
    <Table head={["Metric", ...columns.map((c) => c.title)]}>
      {rows.map((r) => (
        <tr key={r.key}>
          <td title={r.hint}><span className="border-b border-dotted border-muted">{r.label}</span></td>
          {columns.map((c) => <td key={c.title} className={SIGNED.has(r.key) ? tone(c.metrics?.[r.key]) : ""}>{fmtMetric(r.kind, c.metrics?.[r.key])}</td>)}
        </tr>
      ))}
    </Table>
  );
}
