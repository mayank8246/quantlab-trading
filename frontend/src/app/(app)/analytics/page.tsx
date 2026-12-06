"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { errMsg, post } from "@/lib/api";
import { useInstruments } from "@/lib/hooks";
import { PageHeader } from "@/components/shell";
import { Card, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageSkeleton, Select, Stat } from "@/components/ui/primitives";
import { Bars, Heatmap, Lines } from "@/components/charts/charts";
import { num, pct } from "@/lib/utils";

type Returns = {
  freshness_note: string; dates: string[]; returns: number[]; cumulative_returns: number[]; summary: Record<string, number | null>;
  rolling_mean_close: { window: number; dates: string[]; values: number[]; close: number[] }; distribution: { centres: number[]; density: number[]; normal_density: number[]; jarque_bera: { statistic: number; p_value: number } | null };
  explanations: Record<string, string>;
};
type Vol = { annualised_volatility: number; daily_std: number; dates: string[]; rolling_volatility: number[]; convention: string; window: number };
type Corr = { labels: string[]; matrix: number[][]; n_days: number; note: string };

export default function Page() {
  const inst = useInstruments();
  const [id, setId] = useState<number | null>(null);
  const [win, setWin] = useState(21);
  const [kind, setKind] = useState<"simple" | "log">("simple");
  const [corrIds, setCorrIds] = useState<number[]>([]);
  const cur = id ?? inst.data?.[0]?.id ?? null;
  const corrSel = corrIds.length >= 2 ? corrIds : (inst.data ?? []).slice(0, 5).map((i) => i.id);

  const ret = useQuery({ queryKey: ["a-ret", cur, win, kind], enabled: cur !== null, queryFn: () => post<Returns>("/analytics/returns", { instrument_id: cur, kind, rolling_window: win }) });
  const vol = useQuery({ queryKey: ["a-vol", cur, win], enabled: cur !== null, queryFn: () => post<Vol>("/analytics/volatility", { instrument_id: cur, window: win }) });
  const corr = useQuery({ queryKey: ["a-corr", corrSel.join()], enabled: corrSel.length >= 2, queryFn: () => post<Corr>("/analytics/correlation", { instrument_ids: corrSel }) });

  if (inst.isLoading) return <PageSkeleton />;
  if (inst.isError) return <ErrorState error={inst.error} retry={() => inst.refetch()} />;
  const s = ret.data?.summary, ex = ret.data?.explanations ?? {};
  const dist = ret.data ? ret.data.distribution.centres.map((c, i) => ({ x: `${(c * 100).toFixed(1)}%`, density: ret.data!.distribution.density[i], normal: ret.data!.distribution.normal_density[i] })) : [];

  return (
    <>
      <PageHeader title="Analytics" sub="Descriptive statistics of returns, with plain-language explanations. These describe the past; they do not predict the future." />
      <Card className="mb-5 p-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Instrument"><Select value={cur ?? ""} onChange={(e) => setId(Number(e.target.value))}>{inst.data!.map((i) => <option key={i.id} value={i.id}>{i.symbol}: {i.name}</option>)}</Select></Field>
          <Field label="Return type"><Select value={kind} onChange={(e) => setKind(e.target.value as "simple" | "log")}><option value="simple">Simple</option><option value="log">Log</option></Select></Field>
          <Field label="Rolling window (days)"><Input type="number" min={5} max={252} value={win} onChange={(e) => setWin(Math.min(252, Math.max(5, Number(e.target.value) || 21)))} /></Field>
        </div>
      </Card>

      {ret.isLoading ? <PageSkeleton /> : ret.isError ? <ErrorState error={ret.error} retry={() => ret.refetch()} /> : s && (
        <div className="space-y-5">
          <Notice tone="muted">{ret.data!.freshness_note}</Notice>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Mean (daily)" value={pct(s.mean, 3)} sub={ex.mean} />
            <Stat label="Median (daily)" value={pct(s.median, 3)} sub={ex.median} />
            <Stat label="Std dev (daily)" value={pct(s.std, 3)} sub={ex.std} />
            <Stat label="Variance" value={num(s.variance != null ? s.variance * 1e4 : null, 3) + "e-4"} sub={ex.variance} />
            <Stat label="Annualised volatility" value={pct(vol.data?.annualised_volatility ?? s.annualised_volatility)} sub={vol.data?.convention} />
            <Stat label="Skewness" value={num(s.skewness)} sub={ex.skewness} />
            <Stat label="Excess kurtosis" value={num(s.excess_kurtosis)} sub={ex.excess_kurtosis} />
            <Stat label="Positive days" value={pct(s.positive_days_pct, 1)} sub={`${s.count} observations`} />
          </div>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card><CardHeader title="Cumulative returns" /><div className="p-4"><Lines data={ret.data!.dates.map((d, i) => ({ date: d, cum: ret.data!.cumulative_returns[i] }))} series={[{ key: "cum", label: "Cumulative return" }]} fmt={(v) => `${(v * 100).toFixed(0)}%`} refY={0} /></div></Card>
            <Card><CardHeader title={`Price vs ${ret.data!.rolling_mean_close.window}-day moving average`} /><div className="p-4"><Lines data={ret.data!.rolling_mean_close.dates.map((d, i) => ({ date: d, close: ret.data!.rolling_mean_close.close[i], ma: ret.data!.rolling_mean_close.values[i] }))} series={[{ key: "close", label: "Close" }, { key: "ma", label: "Rolling mean", dash: true }]} /></div></Card>
            <Card><CardHeader title={`Rolling ${win}-day annualised volatility`} /><div className="p-4">{vol.data ? <Lines data={vol.data.dates.map((d, i) => ({ date: d, vol: vol.data!.rolling_volatility[i] }))} series={[{ key: "vol", label: "Annualised volatility" }]} fmt={(v) => `${(v * 100).toFixed(0)}%`} /> : <PageSkeleton />}</div></Card>
            <Card>
              <CardHeader title="Return distribution" sub={ret.data!.distribution.jarque_bera ? `Jarque–Bera p = ${ret.data!.distribution.jarque_bera.p_value.toFixed(4)} (low p ⇒ returns are not normal)` : undefined} />
              <div className="p-4"><Bars data={dist} x="x" y="density" fmt={(v) => v.toFixed(0)} /><p className="mt-2 text-xs text-muted">Histogram density of daily returns. Fat tails make extreme days more frequent than a normal distribution implies.</p></div>
            </Card>
          </div>
        </div>
      )}

      <Card className="mt-5">
        <CardHeader title="Correlation matrix" sub="Pearson correlation of daily returns on common dates. Select 2+ instruments." />
        <div className="space-y-3 p-4">
          <div className="flex flex-wrap gap-2">
            {inst.data!.map((i) => {
              const on = corrSel.includes(i.id);
              return <button key={i.id} aria-pressed={on} onClick={() => setCorrIds(on ? corrSel.filter((x) => x !== i.id) : [...corrSel, i.id])} className={`rounded-full border px-3 py-1 text-xs ${on ? "border-gold bg-gold/10 text-gold" : "border-line text-muted"}`}>{i.symbol}</button>;
            })}
          </div>
          {corr.isLoading ? <PageSkeleton /> : corr.isError ? <ErrorState error={corr.error} /> : corr.data ? <><Heatmap labels={corr.data.labels} matrix={corr.data.matrix} /><p className="text-xs text-muted">{corr.data.note} ({corr.data.n_days} days). Correlation is unstable over time and does not imply causation.</p></> : <EmptyState title="Select at least two instruments" />}
        </div>
      </Card>
    </>
  );
}
