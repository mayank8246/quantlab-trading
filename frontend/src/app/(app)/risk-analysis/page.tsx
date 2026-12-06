"use client";
import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";
import type { BacktestSummary, Metrics } from "@/lib/types";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, Notice, PageSkeleton, Select, Stat } from "@/components/ui/primitives";
import { Bars, DrawdownArea, Lines } from "@/components/charts/charts";
import { MetricsTable } from "@/components/metrics";
import { pct, num, tone } from "@/lib/utils";

type Risk = {
  name: string; symbol: string; benchmark_symbol: string; conventions: { risk_free_rate_annual: number; periods_per_year: number; var_level: number; var_method: string };
  strategy: Metrics; benchmark: Metrics; series: { dates: string[]; equity: number[]; benchmark_equity: number[]; drawdown: number[] };
  monthly_returns: { year: number; month: number; return: number }[]; assumptions: string[]; disclaimer: string;
};

export default function Page() {
  const list = useQuery({ queryKey: ["backtests"], queryFn: () => get<BacktestSummary[]>("/backtests") });
  const [id, setId] = useState<number | null>(null);
  const cur = id ?? list.data?.[0]?.id ?? null;
  const risk = useQuery({ queryKey: ["risk", cur], enabled: cur !== null, queryFn: () => get<Risk>(`/risk/backtests/${cur}`) });

  if (list.isLoading) return <PageSkeleton />;
  if (list.isError) return <ErrorState error={list.error} retry={() => list.refetch()} />;
  if (list.data!.length === 0) return (<><PageHeader title="Risk Analysis" /><Card><EmptyState title="No backtests to analyse" text="Risk metrics are computed from a backtest's equity curve." action={<Link href="/backtesting"><Button>Run a backtest</Button></Link>} /></Card></>);
  const r = risk.data, s = r?.strategy;

  return (
    <>
      <PageHeader title="Risk Analysis" sub="Risk and return statistics recomputed from the stored equity curve of a backtest, compared with its benchmark." />
      <Card className="mb-5 p-4"><Field label="Backtest"><Select value={cur ?? ""} onChange={(e) => setId(Number(e.target.value))}>{list.data!.map((b) => <option key={b.id} value={b.id}>#{b.id} {b.name} ({b.symbol})</option>)}</Select></Field></Card>
      {risk.isLoading ? <PageSkeleton /> : risk.isError ? <ErrorState error={risk.error} retry={() => risk.refetch()} /> : r && s && (
        <div className="space-y-5">
          <Notice>{r.disclaimer}</Notice>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Sharpe" value={num(s.sharpe)} sub={`Benchmark ${num(r.benchmark.sharpe)}`} />
            <Stat label="Sortino" value={num(s.sortino)} />
            <Stat label="Max drawdown" value={pct(s.max_drawdown)} tone="text-down" sub={`${s.max_drawdown_duration_bars ?? "n/a"} bars underwater at worst`} />
            <Stat label="Beta" value={num(s.beta)} sub={`vs ${r.benchmark_symbol}`} />
            <Stat label="CAGR" value={pct(s.cagr)} tone={tone(s.cagr)} />
            <Stat label="Calmar" value={num(s.calmar)} />
            <Stat label="VaR 95% (1-day loss)" value={pct(s.var_95)} tone="text-down" sub="Historical" />
            <Stat label="Expected shortfall" value={pct(s.expected_shortfall_95)} tone="text-down" sub="Mean of days beyond VaR" />
          </div>
          <Card><CardHeader title="Strategy vs benchmark" sub={`Risk-free rate ${pct(r.conventions.risk_free_rate_annual)} (set in Settings) · ${r.conventions.var_method} VaR`} />
            <MetricsTable columns={[{ title: r.name, metrics: r.strategy }, { title: `Buy & hold ${r.benchmark_symbol}`, metrics: r.benchmark }]} /></Card>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card><CardHeader title="Equity" /><div className="p-4"><Lines data={r.series.dates.map((d, i) => ({ date: d, s: r.series.equity[i], b: r.series.benchmark_equity[i] }))} series={[{ key: "s", label: "Strategy" }, { key: "b", label: "Benchmark", dash: true, color: "#8a95a8" }]} /></div></Card>
            <Card><CardHeader title="Drawdown" /><div className="p-4"><DrawdownArea data={r.series.dates.map((d, i) => ({ date: d, drawdown: r.series.drawdown[i] }))} height={280} /></div></Card>
          </div>
          <Card><CardHeader title="Monthly returns" /><div className="p-4"><Bars data={r.monthly_returns.map((m) => ({ label: `${m.year}-${String(m.month).padStart(2, "0")}`, return: m.return }))} x="label" y="return" signed fmt={(v) => `${(v * 100).toFixed(0)}%`} /></div></Card>
          <Card><CardHeader title="Assumptions & limitations" /><ul className="list-disc space-y-1 p-4 pl-8 text-xs text-muted">{r.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></Card>
        </div>
      )}
    </>
  );
}
