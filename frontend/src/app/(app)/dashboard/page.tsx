"use client";
import { useState } from "react";
import Link from "next/link";
import { useQueries, useQuery } from "@tanstack/react-query";
import { Activity, ArrowRight, Gauge, ShieldAlert, TrendingUp, Wallet } from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer } from "recharts";
import { get } from "@/lib/api";
import { useInstruments } from "@/lib/hooks";
import type { BacktestDetail, BacktestSummary, Prices } from "@/lib/types";
import { PageHeader } from "@/components/shell";
import { Card, CardHeader, EmptyState, ErrorState, FreshnessBadge, Notice, PageSkeleton, Select, Table } from "@/components/ui/primitives";
import { Candles, Lines, PALETTE, Sparkline } from "@/components/charts/charts";
import { cn, dateStr, money, num, pct, tone } from "@/lib/utils";

type Mover = { instrument_id: number; symbol: string; name: string; last_close: number; last_date: string; daily_change: number | null; freshness: string | null };
type Dash = {
  kpis: { tracked_assets: number; latest_market_update: string | null; saved_strategies: number; completed_backtests: number; portfolio_value: number; simulated_return: number; max_drawdown: number | null; sharpe: number | null };
  market: Mover[]; top_movers: Mover[]; recent_activity: { type: string; title: string; at: string; ref: number }[]; demo_data_notice: string | null; portfolio_currency: string;
};
type Hist = { dates: string[]; total_value: number[]; initial_cash: number; metrics: Record<string, number> | null };

const HREF: Record<string, string> = { backtest: "/backtesting", strategy: "/strategy-lab", report: "/reports" };
const RANGES: { label: string; bars: number | null }[] = [{ label: "1D", bars: 2 }, { label: "1W", bars: 5 }, { label: "1M", bars: 21 }, { label: "3M", bars: 63 }, { label: "1Y", bars: 252 }, { label: "ALL", bars: null }];

function Kpi({ label, value, sub, icon: Icon, color, series, toneCls }: { label: string; value: string; sub?: string; icon: typeof Wallet; color: string; series?: number[]; toneCls?: string }) {
  return (
    <Card className="flex items-end justify-between gap-2 overflow-hidden p-4">
      <div className="min-w-0">
        <div className="flex items-center gap-2 text-xs text-muted"><span className="grid size-7 place-items-center rounded-md" style={{ background: `${color}22`, color }}><Icon className="size-4" aria-hidden /></span>{label}</div>
        <p className={cn("num mt-2 text-2xl font-semibold", toneCls)}>{value}</p>
        {sub && <p className="mt-0.5 text-[11px] text-muted">{sub}</p>}
      </div>
      <div className="w-2/5 max-w-40"><Sparkline values={series ?? []} color={color} /></div>
    </Card>
  );
}

export default function Page() {
  const [range, setRange] = useState("1M");
  const [instId, setInstId] = useState<number | null>(null);
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => get<Dash>("/dashboard") });
  const hist = useQuery({ queryKey: ["portfolio-history"], queryFn: () => get<Hist>("/portfolio/history") });
  const inst = useInstruments();
  const bts = useQuery({ queryKey: ["backtests"], queryFn: () => get<BacktestSummary[]>("/backtests") });
  const cur = instId ?? inst.data?.[0]?.id ?? null;
  const prices = useQuery({ queryKey: ["prices", cur, "", ""], enabled: cur !== null, queryFn: () => get<Prices>(`/instruments/${cur}/prices?`) });
  const top = (bts.data ?? []).slice(0, 3);
  const details = useQueries({ queries: top.map((b) => ({ queryKey: ["backtest", b.id], queryFn: () => get<BacktestDetail>(`/backtests/${b.id}`) })) });

  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const d = q.data!, k = d.kpis, cc = d.portfolio_currency;

  // KPI series from the paper portfolio's replayed history
  const tv = hist.data?.total_value ?? [];
  const retSeries = tv.map((v) => v / (hist.data?.initial_cash ?? 1) - 1);
  const ddSeries = tv.map((v, i) => v / Math.max(...tv.slice(0, i + 1)) - 1);

  // Price chart
  const rg = RANGES.find((r) => r.label === range)!;
  const allBars = prices.data?.bars ?? [];
  const bars = rg.bars ? allBars.slice(-rg.bars) : allBars;
  const first = bars[0], last = bars.at(-1);
  const chg = first && last && first.close ? last.close / first.close - 1 : null;
  const chgAbs = first && last ? last.close - first.close : null;
  const curInst = inst.data?.find((i) => i.id === cur);

  // Strategy performance (cumulative return, % from start)
  const ready = details.filter((x) => x.data).map((x) => x.data!);
  const perf = ready[0]?.series.dates.map((dt, i) => ({ date: dt, ...Object.fromEntries(ready.map((b, j) => [`s${j}`, (b.series.equity[i] ?? NaN) / b.series.equity[0] - 1])) }));
  const latest = ready[0];

  // Risk zone from latest backtest drawdown
  const dd = latest ? Math.abs(latest.metrics.full.max_drawdown ?? 0) : null;
  const zone = dd == null ? null : dd < 0.1 ? { name: "Safe zone", color: "#22c07a" } : dd < 0.2 ? { name: "Moderate risk", color: "#e5a935" } : { name: "High risk", color: "#ef4f5e" };

  return (
    <>
      <PageHeader title="Dashboard" sub="Your quantitative trading research hub"
        right={<div role="tablist" aria-label="Chart range" className="flex rounded-xl border border-line bg-panel p-1 text-xs">
          {RANGES.map((r) => <button key={r.label} role="tab" aria-selected={range === r.label} onClick={() => setRange(r.label)} className={cn("rounded-lg px-3 py-1.5", range === r.label ? "bg-gold font-semibold text-[#04140c]" : "text-muted hover:text-fg")}>{r.label}</button>)}
        </div>} />
      {d.demo_data_notice && <div className="mb-4"><Notice>{d.demo_data_notice} Upload your own CSV in Market Data to research real series.</Notice></div>}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi label="Portfolio value" value={money(k.portfolio_value, cc)} sub="Paper portfolio (simulated)" icon={Wallet} color="#22c07a" series={tv} />
        <Kpi label="Total return" value={pct(k.simulated_return)} sub="vs initial virtual cash" icon={TrendingUp} color="#4c8dff" series={retSeries} toneCls={tone(k.simulated_return)} />
        <Kpi label="Sharpe ratio" value={num(k.sharpe)} sub="Paper portfolio, rf = 0" icon={Gauge} color="#a07bf5" />
        <Kpi label="Max drawdown" value={pct(k.max_drawdown)} sub="Paper portfolio" icon={ShieldAlert} color="#e5a935" series={ddSeries} toneCls={tone(k.max_drawdown)} />
      </div>
      <div className="mt-4 grid grid-cols-3 gap-4">
        {[["Tracked assets", k.tracked_assets], ["Saved strategies", k.saved_strategies], ["Completed backtests", k.completed_backtests]].map(([l, v]) => (
          <Card key={l as string} className="px-4 py-3"><p className="text-xs text-muted">{l}</p><p className="num text-lg font-semibold">{v}</p></Card>
        ))}
      </div>
      <p className="mt-2 text-[11px] text-muted">Latest market data update: {dateStr(k.latest_market_update)}</p>

      <div className="mt-5 grid gap-5 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader title={<>Price: {curInst?.symbol ?? "…"}</>} sub={curInst?.name}
            right={<div className="flex items-center gap-2"><FreshnessBadge value={curInst?.data_source?.freshness} />
              <Select aria-label="Instrument" className="w-36 py-1.5 text-xs" value={cur ?? ""} onChange={(e) => setInstId(Number(e.target.value))}>{(inst.data ?? []).map((i) => <option key={i.id} value={i.id}>{i.symbol}</option>)}</Select></div>} />
          <div className="p-4">
            {prices.isLoading ? <PageSkeleton /> : prices.isError ? <ErrorState error={prices.error} /> : bars.length === 0 ? <EmptyState title="No data" /> : (
              <>
                <p className="num text-3xl font-semibold">{num(last?.close)} <span className={cn("ml-2 text-base font-medium", tone(chg))}>{chg != null && (chg >= 0 ? "▲" : "▼")} {pct(chg)} ({num(chgAbs)})</span></p>
                <p className="mb-2 text-[11px] text-muted">Change over the selected range · last bar {last?.date}</p>
                <Candles bars={bars} height={260} />
              </>
            )}
          </div>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Strategy performance" sub="Cumulative return of your latest backtests (full period)" right={<Link href="/backtesting" className="text-xs text-gold hover:underline">Open</Link>} />
          <div className="p-4">
            {bts.isLoading || details.some((x) => x.isLoading) ? <PageSkeleton /> : !perf ? <EmptyState title="No backtests yet" text="Run one in Backtesting to see it here." action={<Link href="/backtesting" className="text-sm text-gold hover:underline">Go to Backtesting</Link>} /> : (
              <Lines data={perf} series={ready.map((b, j) => ({ key: `s${j}`, label: `${b.strategy_name} · ${b.symbol}`, color: PALETTE[j] }))} fmt={(v) => `${(v * 100).toFixed(0)}%`} height={290} refY={0} />
            )}
          </div>
        </Card>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader title="Key metrics" sub={latest ? `Latest backtest: ${latest.name}` : undefined} />
          {latest ? (
            <ul className="divide-y divide-line/60 text-sm">
              {([["Volatility (ann.)", pct(latest.metrics.full.annualised_volatility)], ["Beta", num(latest.metrics.full.beta)], ["CAGR", pct(latest.metrics.full.cagr)], ["Calmar ratio", num(latest.metrics.full.calmar)]] as const).map(([l, v]) => (
                <li key={l} className="flex justify-between px-4 py-3"><span className="text-muted">{l}</span><span className="num font-semibold">{v}</span></li>
              ))}
            </ul>
          ) : <EmptyState title="No backtest yet" />}
        </Card>
        <Card>
          <CardHeader title="Backtest results" />
          {latest ? (
            <div className="space-y-3 p-4">
              <p className={cn("inline-block rounded-lg px-3 py-1.5 text-lg font-semibold", (latest.metrics.full.total_return ?? 0) >= 0 ? "bg-up/15 text-up" : "bg-down/15 text-down")}>{pct(latest.metrics.full.total_return)} return</p>
              <p className="text-xs text-muted">Buy & hold {latest.config_snapshot.benchmark.symbol}: <span className={tone(latest.metrics.benchmark?.total_return)}>{pct(latest.metrics.benchmark?.total_return)}</span></p>
              <Sparkline values={latest.series.equity} height={70} />
              <Link href="/backtesting" className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs hover:bg-panel2">View details <ArrowRight className="size-3.5" /></Link>
            </div>
          ) : <EmptyState title="No backtest yet" />}
        </Card>
        <Card>
          <CardHeader title="Risk analysis" sub="Zone by max drawdown of the latest backtest" />
          {latest && dd != null && zone ? (
            <div className="flex items-center gap-4 p-4">
              <div className="relative size-32 shrink-0" role="img" aria-label={`Max drawdown ${pct(dd)}`}>
                <ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={[{ v: Math.min(dd, 1) }, { v: Math.max(1 - dd, 0) }]} dataKey="v" innerRadius={42} outerRadius={58} startAngle={90} endAngle={-270} stroke="none" isAnimationActive={false}><Cell fill={zone.color} /><Cell fill="#1b2a47" /></Pie></PieChart></ResponsiveContainer>
                <div className="absolute inset-0 grid place-items-center text-center"><div><p className="num text-lg font-semibold">{pct(dd, 1)}</p><p className="text-[10px] text-muted">Drawdown</p></div></div>
              </div>
              <ul className="space-y-1.5 text-xs">
                {[["Safe zone", "#22c07a", "< 10%"], ["Moderate risk", "#e5a935", "10–20%"], ["High risk", "#ef4f5e", "> 20%"]].map(([n, c, r]) => <li key={n} className={cn("flex items-center gap-2", n === zone.name ? "font-semibold" : "text-muted")}><i className="size-2 rounded-full" style={{ background: c }} />{n} <span className="text-muted">{r}</span></li>)}
                <li><Link href="/risk-analysis" className="mt-1 inline-flex items-center gap-1 text-gold hover:underline">View report <ArrowRight className="size-3" /></Link></li>
              </ul>
            </div>
          ) : <EmptyState title="No backtest yet" />}
        </Card>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Market overview" sub="Last close and 1-day change" />
          {d.market.length === 0 ? <EmptyState title="No instruments" text="Upload a CSV in Market Data." /> : (
            <Table head={["Instrument", "Last close", "1d change", "As of", "Data"]}>
              {d.market.map((m) => (
                <tr key={m.instrument_id}>
                  <td><Link href={`/market-data?q=${m.symbol}`} className="font-medium hover:text-gold">{m.symbol}</Link><span className="ml-2 hidden text-xs text-muted sm:inline">{m.name}</span></td>
                  <td>{num(m.last_close)}</td><td className={tone(m.daily_change)}>{pct(m.daily_change)}</td><td>{m.last_date}</td><td><FreshnessBadge value={m.freshness} /></td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
        <div className="space-y-5">
          <Card>
            <CardHeader title="Top movers" sub="Largest absolute 1-day change" />
            <ul className="divide-y divide-line/60 text-sm">{d.top_movers.map((m) => <li key={m.instrument_id} className="flex justify-between px-4 py-2"><span>{m.symbol}</span><span className={`num ${tone(m.daily_change)}`}>{pct(m.daily_change)}</span></li>)}</ul>
          </Card>
          <Card>
            <CardHeader title="Recent activity" right={<Activity className="size-4 text-muted" aria-hidden />} />
            {d.recent_activity.length === 0 ? <EmptyState title="Nothing yet" text="Create a strategy or run a backtest to get started." /> : (
              <ul className="divide-y divide-line/60 text-sm">
                {d.recent_activity.map((a) => (
                  <li key={`${a.type}-${a.ref}`} className="flex items-center justify-between gap-2 px-4 py-2">
                    <Link href={HREF[a.type]} className="truncate hover:text-gold"><span className="mr-2 text-[10px] uppercase text-muted">{a.type}</span>{a.title}</Link>
                    <span className="shrink-0 text-xs text-muted">{dateStr(a.at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
