"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { errMsg, get, post } from "@/lib/api";
import { useInstruments } from "@/lib/hooks";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageSkeleton, Select, Stat, Table } from "@/components/ui/primitives";
import { ConfirmDialog, useToast } from "@/components/ui/overlay";
import { Lines, PALETTE } from "@/components/charts/charts";
import { money, num, pct, tone } from "@/lib/utils";

type Ov = {
  portfolio: { currency: string; initial_cash: number }; cash: number; market_value: number; total_value: number; unrealised_pnl: number; realised_pnl: number; total_return: number; disclaimer: string;
  holdings: { instrument_id: number; symbol: string; quantity: number; avg_cost: number; last_price: number; market_value: number; unrealised_pnl: number; unrealised_pnl_pct: number | null; realised_pnl: number }[];
  allocation: { label: string; value: number; weight: number }[];
  transactions: { id: number; symbol: string; side: string; quantity: number; price: number; fees: number; executed_on: string; realised_pnl: number }[];
};
type Hist = { dates: string[]; total_value: number[]; metrics: Record<string, number> | null };

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const inst = useInstruments();
  const ov = useQuery({ queryKey: ["portfolio"], queryFn: () => get<Ov>("/portfolio") });
  const hist = useQuery({ queryKey: ["portfolio-history"], queryFn: () => get<Hist>("/portfolio/history") });
  const [f, setF] = useState({ instrument_id: 0, side: "buy", quantity: 10, price: "", executed_on: "", fees: 0 });
  const [pending, setPending] = useState(false);
  const cur = inst.data?.find((i) => i.id === (f.instrument_id || inst.data![0].id));

  const trade = useMutation({
    mutationFn: () => post("/portfolio/transactions", { instrument_id: f.instrument_id || inst.data![0].id, side: f.side, quantity: f.quantity, fees: f.fees, ...(f.price && { price: Number(f.price) }), ...(f.executed_on && { executed_on: f.executed_on }) }),
    onSuccess: () => { toast("success", `Simulated ${f.side} recorded`); setPending(false); ["portfolio", "portfolio-history", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
    onError: (e) => { setPending(false); toast("error", errMsg(e)); },
  });

  if (ov.isLoading || inst.isLoading) return <PageSkeleton />;
  if (ov.isError || inst.isError) return <ErrorState error={ov.error ?? inst.error} retry={() => { ov.refetch(); inst.refetch(); }} />;
  const p = ov.data!, cc = p.portfolio.currency;

  return (
    <>
      <PageHeader title="Portfolio" sub="A paper portfolio with virtual cash. No real money, no broker, no leverage, no short selling. Average-cost accounting." />
      <Notice tone="muted">{p.disclaimer}</Notice>
      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label="Total value" value={money(p.total_value, cc)} sub={`Started with ${money(p.portfolio.initial_cash, cc)}`} />
        <Stat label="Cash" value={money(p.cash, cc)} />
        <Stat label="Return" value={pct(p.total_return)} tone={tone(p.total_return)} />
        <Stat label="Unrealised P&L" value={money(p.unrealised_pnl, cc)} tone={tone(p.unrealised_pnl)} />
        <Stat label="Realised P&L" value={money(p.realised_pnl, cc)} tone={tone(p.realised_pnl)} />
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Holdings" />
          {p.holdings.length === 0 ? <EmptyState title="No holdings" text="Place a simulated buy below." /> : (
            <Table head={["Symbol", "Qty", "Avg cost", "Last", "Value", "Unrealised", "Realised"]}>
              {p.holdings.map((h) => (
                <tr key={h.instrument_id}><td className="font-medium">{h.symbol}</td><td>{num(h.quantity, 0)}</td><td>{num(h.avg_cost)}</td><td>{num(h.last_price)}</td><td>{money(h.market_value, cc)}</td>
                  <td className={tone(h.unrealised_pnl)}>{money(h.unrealised_pnl, cc)} <span className="text-xs">({pct(h.unrealised_pnl_pct, 1)})</span></td><td className={tone(h.realised_pnl)}>{money(h.realised_pnl, cc)}</td></tr>
              ))}
            </Table>
          )}
        </Card>
        <Card>
          <CardHeader title="Allocation" />
          <div className="p-4">
            <div role="img" aria-label="Allocation pie chart"><ResponsiveContainer width="100%" height={180}>
              <PieChart><Pie data={p.allocation} dataKey="value" nameKey="label" innerRadius={45} outerRadius={75} stroke="#0e1628" isAnimationActive={false}>{p.allocation.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}</Pie>
                <Tooltip formatter={(v) => money(Number(v), cc)} contentStyle={{ background: "#131e36", border: "1px solid #1b2a47", fontSize: 12 }} itemStyle={{ color: "#e6e9ef" }} /></PieChart></ResponsiveContainer></div>
            <ul className="mt-2 space-y-1 text-xs">{p.allocation.map((a, i) => <li key={a.label} className="flex justify-between"><span className="flex items-center gap-2"><i className="size-2 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />{a.label}</span><span className="num">{pct(a.weight, 1)}</span></li>)}</ul>
          </div>
        </Card>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader title="Simulated order" sub="Fills at the day's close unless you set a price within that day's high/low." />
          <form className="space-y-3 p-4" onSubmit={(e) => { e.preventDefault(); setPending(true); }}>
            <Field label="Instrument"><Select value={f.instrument_id || inst.data![0].id} onChange={(e) => setF({ ...f, instrument_id: Number(e.target.value) })}>{inst.data!.map((i) => <option key={i.id} value={i.id}>{i.symbol}</option>)}</Select></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Side"><Select value={f.side} onChange={(e) => setF({ ...f, side: e.target.value })}><option value="buy">Buy</option><option value="sell">Sell</option></Select></Field>
              <Field label="Quantity"><Input type="number" min={0.0001} step="any" value={f.quantity} onChange={(e) => setF({ ...f, quantity: Number(e.target.value) })} /></Field>
              <Field label="Price (optional)"><Input type="number" min={0} step="any" value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} placeholder="close" /></Field>
              <Field label="Fees"><Input type="number" min={0} step="any" value={f.fees} onChange={(e) => setF({ ...f, fees: Number(e.target.value) })} /></Field>
            </div>
            <Field label="Date (optional)" hint={`Defaults to the latest data (${cur?.last_date ?? "n/a"}). Must be in date order.`}><Input type="date" value={f.executed_on} max={cur?.last_date ?? undefined} onChange={(e) => setF({ ...f, executed_on: e.target.value })} /></Field>
            <Button type="submit" className="w-full">Review order</Button>
          </form>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Portfolio value over time" sub={hist.data?.metrics ? `Max drawdown ${pct(hist.data.metrics.max_drawdown)} · Sharpe ${num(hist.data.metrics.sharpe)}` : "Replayed from your transaction log and stored closes"} />
          <div className="p-4">{hist.isLoading ? <PageSkeleton /> : hist.data && hist.data.dates.length > 1 ? <Lines data={hist.data.dates.map((d, i) => ({ date: d, v: hist.data!.total_value[i] }))} series={[{ key: "v", label: "Total value" }]} fmt={(v) => money(v, cc)} /> : <EmptyState title="No history yet" text="History appears after your first transaction." />}</div>
        </Card>
      </div>

      <Card className="mt-5">
        <CardHeader title="Transaction history" />
        {p.transactions.length === 0 ? <EmptyState title="No transactions" /> : (
          <Table head={["Date", "Symbol", "Side", "Qty", "Price", "Fees", "Realised P&L"]}>
            {p.transactions.map((t) => <tr key={t.id}><td>{t.executed_on}</td><td>{t.symbol}</td><td className={t.side === "buy" ? "text-up" : "text-down"}>{t.side}</td><td>{num(t.quantity, 0)}</td><td>{num(t.price)}</td><td>{num(t.fees)}</td><td className={tone(t.realised_pnl)}>{t.side === "sell" ? money(t.realised_pnl, cc) : "–"}</td></tr>)}
          </Table>
        )}
      </Card>
      <ConfirmDialog open={pending} title={`Confirm simulated ${f.side}`} text={`${f.side === "buy" ? "Buy" : "Sell"} ${f.quantity} × ${cur?.symbol} at ${f.price || "the close"}. This is a paper trade with virtual money.`} confirmLabel="Place simulated order" loading={trade.isPending} onConfirm={() => trade.mutate()} onCancel={() => setPending(false)} />
    </>
  );
}
