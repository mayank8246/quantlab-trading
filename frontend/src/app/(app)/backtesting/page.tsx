"use client";
import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { del, errMsg, get, post } from "@/lib/api";
import { useInstruments } from "@/lib/hooks";
import type { BacktestDetail, BacktestSummary, Strategy, Trade } from "@/lib/types";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, FreshnessBadge, Input, Notice, PageSkeleton, Select, Stat, Table } from "@/components/ui/primitives";
import { ConfirmDialog, useToast } from "@/components/ui/overlay";
import { DrawdownArea, Lines } from "@/components/charts/charts";
import { MetricsTable, fmtMetric } from "@/components/metrics";
import { dateStr, money, num, pct, tone } from "@/lib/utils";

const MODE_HELP: Record<string, string> = {
  full: "Whole period only. Fine for exploring, but NOT evidence of skill.",
  out_of_sample: "Last part of the data is held out. Parameters are never tuned on it.",
  walk_forward: "Re-fit on a rolling training window, test on the next unseen window, repeat.",
};

export function BacktestResults({ bt }: { bt: BacktestDetail }) {
  const trades = useQuery({ queryKey: ["trades", bt.id], queryFn: () => get<Trade[]>(`/backtests/${bt.id}/trades`) });
  const m = bt.metrics, cfg = bt.config_snapshot;
  const cols = [{ title: "Strategy (full)", metrics: m.full }, { title: "Buy & hold", metrics: m.benchmark },
    ...(m.in_sample ? [{ title: "In-sample", metrics: m.in_sample }] : []), ...(m.out_of_sample ? [{ title: "Out-of-sample", metrics: m.out_of_sample }, { title: "Benchmark OOS", metrics: m.benchmark_oos }] : []),
    ...(m.walk_forward ? [{ title: "Walk-forward OOS", metrics: m.walk_forward }] : [])];
  const eq = bt.series.dates.map((d, i) => ({ date: d, strategy: bt.series.equity[i], benchmark: bt.series.benchmark_equity[i], drawdown: bt.series.drawdown[i] }));
  return (
    <div className="space-y-5">
      <Notice>{bt.disclaimer}</Notice>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Total return" value={pct(m.full.total_return)} tone={tone(m.full.total_return)} sub={`Buy & hold ${pct(m.benchmark?.total_return)}`} />
        <Stat label="Sharpe" value={num(m.full.sharpe)} sub={m.out_of_sample ? `Out-of-sample ${num(m.out_of_sample.sharpe)}` : undefined} />
        <Stat label="Max drawdown" value={pct(m.full.max_drawdown)} tone="text-down" />
        <Stat label="Trades" value={fmtMetric("int", m.full.n_trades)} sub={`Win rate ${pct(m.full.win_rate, 0)}`} />
      </div>
      {cfg.param_selection === "train_only_grid_search" && <Notice tone="muted">Parameters were chosen by grid search on the training window only; the held-out window was never used for selection.</Notice>}
      {bt.validation_mode === "full" && <Notice>Full-period run: results are in-sample and likely optimistic. Use out-of-sample or walk-forward to judge robustness.</Notice>}
      {cfg.causality_violations.length > 0 && <Notice>Look-ahead check FAILED at {cfg.causality_violations.length} probe(s). Do not trust this result.</Notice>}
      <Card>
        <CardHeader title="Equity curve" sub={`${bt.symbol} · ${bt.start_date} → ${bt.end_date}${bt.split_date ? ` · out-of-sample starts ${bt.split_date}` : ""}`} />
        <div className="space-y-2 p-4">
          <Lines data={eq} series={[{ key: "strategy", label: bt.strategy_name }, { key: "benchmark", label: `Buy & hold ${cfg.benchmark.symbol}`, dash: true, color: "#8a95a8" }]} fmt={(v) => money(v)} />
          <DrawdownArea data={eq} />
        </div>
      </Card>
      <Card><CardHeader title="Performance & risk" sub="Hover a metric for its definition." /><MetricsTable columns={cols} /></Card>
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="Strategy rules & setup" />
          <div className="space-y-2 p-4 text-sm text-muted">
            <ol className="list-decimal space-y-1 pl-5">{cfg.strategy.rules.map((r) => <li key={r}>{r}</li>)}</ol>
            <p className="num pt-2 text-xs">Capital {money(bt.initial_capital)} · commission {bt.commission_bps} bps · slippage {bt.slippage_bps} bps · execution {bt.execution}</p>
            <p className="text-xs">Data fingerprint <code className="text-fg">{bt.data_fingerprint.slice(0, 16)}…</code> · {bt.code_version}</p>
          </div>
        </Card>
        <Card>
          <CardHeader title="Limitations" />
          <ul className="list-disc space-y-1 p-4 pl-8 text-xs text-muted">{cfg.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Card>
      </div>
      {cfg.walk_forward_windows && (
        <Card><CardHeader title="Walk-forward windows" sub="Parameters selected on each training window, scored on the next unseen window." />
          <Table head={["Train", "Test", "Selected params", "Train score", "Test return (OOS)"]}>
            {cfg.walk_forward_windows.map((w, i) => (
              <tr key={i}><td>{String(w.train_start)} → {String(w.train_end)}</td><td>{String(w.test_start)} → {String(w.test_end)}</td>
                <td className="text-xs">{Object.entries(w).filter(([k]) => k.startsWith("param_")).map(([k, v]) => `${k.slice(6)}=${v}`).join(", ")}</td>
                <td>{num(Number(w.in_sample_score ?? NaN))}</td><td className={tone(Number(w.oos_return ?? 0))}>{pct(Number(w.oos_return ?? NaN))}</td></tr>
            ))}
          </Table>
        </Card>
      )}
      <Card>
        <CardHeader title="Trades" sub={trades.data ? `${trades.data.filter((t) => !t.is_open).length} closed${trades.data.some((t) => t.is_open) ? " + 1 open position (marked at the last close)" : ""}` : undefined} />
        {trades.isLoading ? <PageSkeleton /> : trades.isError ? <ErrorState error={trades.error} /> : trades.data!.length === 0 ? <EmptyState title="No trades" text="The rules never produced a signal in this period." /> : (
          <Table head={["Entry", "Exit", "Side", "Qty", "Entry px", "Exit px", "P&L", "Return", "Bars"]}>
            {trades.data!.slice(0, 200).map((t) => (
              <tr key={t.id}><td>{t.entry_date}</td><td>{t.exit_date}{t.is_open ? " (open)" : ""}</td><td>{t.side}</td><td>{num(t.quantity, 0)}</td><td>{num(t.entry_price)}</td><td>{num(t.exit_price)}</td><td className={tone(t.pnl)}>{num(t.pnl, 0)}</td><td className={tone(t.return_pct)}>{pct(t.return_pct)}</td><td>{t.bars_held}</td></tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const strategies = useQuery({ queryKey: ["strategies"], queryFn: () => get<Strategy[]>("/strategies") });
  const inst = useInstruments();
  const history = useQuery({ queryKey: ["backtests"], queryFn: () => get<BacktestSummary[]>("/backtests") });
  const [f, setF] = useState({ strategy_id: 0, instrument_id: 0, benchmark_instrument_id: 0, initial_capital: 1_000_000, commission_bps: 3, slippage_bps: 5, execution: "next_open", validation_mode: "out_of_sample", optimise: false, test_fraction: 0.3, start: "", end: "" });
  const [openId, setOpenId] = useState<number | null>(null);
  const [toDelete, setToDelete] = useState<BacktestSummary | null>(null);

  const run = useMutation({
    mutationFn: () => post<BacktestDetail>("/backtests", {
      strategy_id: f.strategy_id || strategies.data![0].id, instrument_id: f.instrument_id || inst.data![0].id,
      benchmark_instrument_id: f.benchmark_instrument_id || null, initial_capital: f.initial_capital, commission_bps: f.commission_bps, slippage_bps: f.slippage_bps,
      execution: f.execution, validation_mode: f.validation_mode, optimise: f.optimise, test_fraction: f.test_fraction, ...(f.start && { start: f.start }), ...(f.end && { end: f.end }),
    }),
    onSuccess: (bt) => { toast("success", `Backtest #${bt.id} completed`); setOpenId(bt.id); qc.setQueryData(["backtest", bt.id], bt); qc.invalidateQueries({ queryKey: ["backtests"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); },
    onError: (e) => toast("error", errMsg(e)),
  });
  const detail = useQuery({ queryKey: ["backtest", openId], enabled: openId !== null, queryFn: () => get<BacktestDetail>(`/backtests/${openId}`) });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/backtests/${id}`),
    onSuccess: (_, id) => { toast("success", "Backtest deleted"); if (openId === id) setOpenId(null); setToDelete(null); qc.invalidateQueries({ queryKey: ["backtests"] }); },
    onError: (e) => toast("error", errMsg(e)),
  });
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF({ ...f, [k]: v });

  if (strategies.isLoading || inst.isLoading) return <PageSkeleton />;
  if (strategies.isError || inst.isError) return <ErrorState error={strategies.error ?? inst.error} retry={() => { strategies.refetch(); inst.refetch(); }} />;
  if (strategies.data!.length === 0) return (<><PageHeader title="Backtesting" /><Card><EmptyState title="Create a strategy first" text="Backtests run a saved strategy so its rules are explicit and reproducible." action={<Link href="/strategy-lab"><Button>Open Strategy Lab</Button></Link>} /></Card></>);
  const chosen = strategies.data!.find((s) => s.id === (f.strategy_id || strategies.data![0].id))!;
  const selInst = inst.data!.find((i) => i.id === (f.instrument_id || inst.data![0].id));

  return (
    <>
      <PageHeader title="Backtesting" sub="Simulate a strategy on historical data with costs and slippage. Signals use information up to the close; trades execute on the next bar." />
      <Card>
        <CardHeader title="Configure a run" right={<FreshnessBadge value={selInst?.data_source?.freshness} />} />
        <form className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => { e.preventDefault(); run.mutate(); }}>
          <Field label="Strategy"><Select value={f.strategy_id || chosen.id} onChange={(e) => set("strategy_id", Number(e.target.value))}>{strategies.data!.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
          <Field label="Instrument"><Select value={f.instrument_id || inst.data![0].id} onChange={(e) => set("instrument_id", Number(e.target.value))}>{inst.data!.map((i) => <option key={i.id} value={i.id}>{i.symbol}</option>)}</Select></Field>
          <Field label="Benchmark" hint="Defaults to buy & hold of the same instrument"><Select value={f.benchmark_instrument_id} onChange={(e) => set("benchmark_instrument_id", Number(e.target.value))}><option value={0}>Same instrument</option>{inst.data!.map((i) => <option key={i.id} value={i.id}>{i.symbol}</option>)}</Select></Field>
          <Field label="Initial capital"><Input type="number" min={1000} step={1000} value={f.initial_capital} onChange={(e) => set("initial_capital", Number(e.target.value))} /></Field>
          <Field label="Commission (bps)"><Input type="number" min={0} max={500} step={0.5} value={f.commission_bps} onChange={(e) => set("commission_bps", Number(e.target.value))} /></Field>
          <Field label="Slippage (bps)"><Input type="number" min={0} max={1000} step={0.5} value={f.slippage_bps} onChange={(e) => set("slippage_bps", Number(e.target.value))} /></Field>
          <Field label="Execution"><Select value={f.execution} onChange={(e) => set("execution", e.target.value)}><option value="next_open">Next bar open</option><option value="next_close">Next bar close</option></Select></Field>
          <Field label="Validation" hint={MODE_HELP[f.validation_mode]}><Select value={f.validation_mode} onChange={(e) => set("validation_mode", e.target.value)}><option value="out_of_sample">Out-of-sample</option><option value="walk_forward">Walk-forward</option><option value="full">Full period</option></Select></Field>
          <Field label="From"><Input type="date" value={f.start} onChange={(e) => set("start", e.target.value)} /></Field>
          <Field label="To"><Input type="date" value={f.end} onChange={(e) => set("end", e.target.value)} /></Field>
          <Field label="Held-out fraction"><Input type="number" min={0.05} max={0.7} step={0.05} value={f.test_fraction} onChange={(e) => set("test_fraction", Number(e.target.value))} disabled={f.validation_mode === "full"} /></Field>
          <label className="flex items-end gap-2 pb-2 text-sm"><input type="checkbox" checked={f.optimise} disabled={f.validation_mode === "full"} onChange={(e) => set("optimise", e.target.checked)} />Optimise parameters on training data only</label>
          <div className="sm:col-span-2 lg:col-span-4">
            <div className="mb-3 rounded-md border border-line bg-bg p-3 text-xs text-muted"><p className="mb-1 font-medium text-fg">Rules that will run: {chosen.name}</p><ol className="list-decimal space-y-0.5 pl-5">{chosen.rules.map((r) => <li key={r}>{r}</li>)}</ol></div>
            <Button type="submit" loading={run.isPending}>Run backtest</Button>
          </div>
        </form>
      </Card>

      <div className="mt-5">
        {openId !== null && (detail.isLoading ? <PageSkeleton /> : detail.isError ? <ErrorState error={detail.error} /> : <BacktestResults bt={detail.data!} />)}
      </div>

      <Card className="mt-5">
        <CardHeader title="Backtest history" />
        {history.isLoading ? <PageSkeleton /> : history.isError ? <ErrorState error={history.error} retry={() => history.refetch()} /> : history.data!.length === 0 ? <EmptyState title="No backtests yet" text="Run one above." /> : (
          <Table head={["Name", "Symbol", "Mode", "Return", "Sharpe", "OOS Sharpe", "Max DD", "Created", ""]}>
            {history.data!.map((b) => (
              <tr key={b.id}>
                <td><button className="text-left hover:text-gold" onClick={() => setOpenId(b.id)}>{b.name}</button></td><td>{b.symbol}</td><td className="text-xs">{b.validation_mode}</td>
                <td className={tone(b.total_return)}>{pct(b.total_return)}</td><td>{num(b.sharpe)}</td><td>{num(b.oos_sharpe)}</td><td>{pct(b.max_drawdown)}</td><td className="text-xs">{dateStr(b.created_at)}</td>
                <td><Button variant="ghost" size="sm" aria-label={`Delete ${b.name}`} onClick={() => setToDelete(b)}><Trash2 className="size-4" /></Button></td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
      <ConfirmDialog open={!!toDelete} danger title="Delete backtest?" text={`“${toDelete?.name}” and its trades, metrics and equity curve will be permanently removed. Reports that include it will lose it.`} confirmLabel="Delete" loading={remove.isPending} onConfirm={() => toDelete && remove.mutate(toDelete.id)} onCancel={() => setToDelete(null)} />
    </>
  );
}
