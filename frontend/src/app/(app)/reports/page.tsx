"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Trash2 } from "lucide-react";
import Link from "next/link";
import { del, download, errMsg, get, post } from "@/lib/api";
import type { BacktestSummary } from "@/lib/types";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageSkeleton, Table, Textarea } from "@/components/ui/primitives";
import { ConfirmDialog, useToast } from "@/components/ui/overlay";
import { dateStr, num, pct, tone } from "@/lib/utils";

type Report = { id: number; title: string; hypothesis: string; summary: string; notes: string; created_at: string; backtests: BacktestSummary[] };
type Row = { id: number; title: string; summary: string; created_at: string; n_backtests: number };

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const reports = useQuery({ queryKey: ["reports"], queryFn: () => get<Row[]>("/reports") });
  const bts = useQuery({ queryKey: ["backtests"], queryFn: () => get<BacktestSummary[]>("/backtests") });
  const [f, setF] = useState({ title: "", hypothesis: "", summary: "", notes: "" });
  const [sel, setSel] = useState<number[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  const [toDelete, setToDelete] = useState<Row | null>(null);
  const detail = useQuery({ queryKey: ["report", open], enabled: open !== null, queryFn: () => get<Report>(`/reports/${open}`) });

  const create = useMutation({
    mutationFn: () => post<Report>("/reports", { ...f, backtest_ids: sel }),
    onSuccess: (r) => { toast("success", "Report saved"); setF({ title: "", hypothesis: "", summary: "", notes: "" }); setSel([]); setOpen(r.id); qc.invalidateQueries({ queryKey: ["reports"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); },
    onError: (e) => toast("error", errMsg(e)),
  });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/reports/${id}`),
    onSuccess: (_, id) => { toast("success", "Report deleted"); if (open === id) setOpen(null); setToDelete(null); qc.invalidateQueries({ queryKey: ["reports"] }); },
    onError: (e) => toast("error", errMsg(e)),
  });
  const dl = (id: number, ext: "csv" | "pdf") => download(`/reports/${id}/export.${ext}`, `quantlab-report-${id}.${ext}`).catch((e) => toast("error", errMsg(e)));

  if (reports.isLoading || bts.isLoading) return <PageSkeleton />;
  if (reports.isError || bts.isError) return <ErrorState error={reports.error ?? bts.error} retry={() => { reports.refetch(); bts.refetch(); }} />;

  return (
    <>
      <PageHeader title="Research Reports" sub="Record a hypothesis, attach backtests, compare results side by side and export to CSV or PDF." />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="New report" />
          {bts.data!.length === 0 ? <EmptyState title="No backtests to include" text="Run a backtest first." action={<Link href="/backtesting"><Button>Go to Backtesting</Button></Link>} /> : (
            <form className="space-y-3 p-4" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
              <Field label="Title"><Input required maxLength={200} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
              <Field label="Hypothesis"><Textarea value={f.hypothesis} maxLength={5000} onChange={(e) => setF({ ...f, hypothesis: e.target.value })} placeholder="What do you expect, and why?" /></Field>
              <Field label="Summary"><Textarea value={f.summary} maxLength={5000} onChange={(e) => setF({ ...f, summary: e.target.value })} /></Field>
              <Field label="Notes"><Textarea value={f.notes} maxLength={20000} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
              <fieldset className="space-y-1"><legend className="text-xs font-medium text-muted">Backtests to include (1–10)</legend>
                <div className="max-h-40 space-y-1 overflow-y-auto rounded-md border border-line p-2">
                  {bts.data!.map((b) => <label key={b.id} className="flex items-center gap-2 text-xs"><input type="checkbox" checked={sel.includes(b.id)} onChange={(e) => setSel(e.target.checked ? [...sel, b.id] : sel.filter((x) => x !== b.id))} />#{b.id} {b.name} <span className="text-muted">({b.symbol}, {pct(b.total_return)})</span></label>)}
                </div></fieldset>
              <Button type="submit" loading={create.isPending} disabled={sel.length === 0 || sel.length > 10}>Save report</Button>
            </form>
          )}
        </Card>
        <Card>
          <CardHeader title="Saved reports" />
          {reports.data!.length === 0 ? <EmptyState title="No reports yet" /> : (
            <ul className="divide-y divide-line/60">
              {reports.data!.map((r) => (
                <li key={r.id} className="flex items-center gap-2 px-4 py-3">
                  <button className="min-w-0 flex-1 text-left" onClick={() => setOpen(r.id)}><p className="truncate text-sm font-medium hover:text-gold">{r.title}</p><p className="text-xs text-muted">{r.n_backtests} backtest(s) · {dateStr(r.created_at)}</p></button>
                  <Button variant="outline" size="sm" onClick={() => dl(r.id, "csv")}><Download className="size-3.5" />CSV</Button>
                  <Button variant="outline" size="sm" onClick={() => dl(r.id, "pdf")}><Download className="size-3.5" />PDF</Button>
                  <Button variant="ghost" size="sm" aria-label={`Delete ${r.title}`} onClick={() => setToDelete(r)}><Trash2 className="size-4" /></Button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      {open !== null && (
        <Card className="mt-5">
          {detail.isLoading ? <PageSkeleton /> : detail.isError ? <ErrorState error={detail.error} /> : detail.data && (
            <>
              <CardHeader title={detail.data.title} sub={dateStr(detail.data.created_at)} />
              <div className="space-y-4 p-4 text-sm">
                {(["hypothesis", "summary", "notes"] as const).map((k) => detail.data![k] && <div key={k}><p className="text-xs font-medium uppercase text-muted">{k}</p><p className="mt-1 whitespace-pre-wrap">{detail.data![k]}</p></div>)}
                <Table head={["Backtest", "Symbol", "Mode", "Return", "CAGR", "Sharpe", "OOS Sharpe", "Max DD"]}>
                  {detail.data.backtests.map((b) => <tr key={b.id}><td>#{b.id} {b.name}</td><td>{b.symbol}</td><td className="text-xs">{b.validation_mode}</td><td className={tone(b.total_return)}>{pct(b.total_return)}</td><td>{pct(b.cagr)}</td><td>{num(b.sharpe)}</td><td>{num(b.oos_sharpe)}</td><td>{pct(b.max_drawdown)}</td></tr>)}
                </Table>
                <Notice tone="muted">Simulated historical performance. Not actual trading performance, not a forecast, not investment advice.</Notice>
              </div>
            </>
          )}
        </Card>
      )}
      <ConfirmDialog open={!!toDelete} danger title="Delete report?" text={`“${toDelete?.title}” will be removed. Its backtests are kept.`} confirmLabel="Delete" loading={remove.isPending} onConfirm={() => toDelete && remove.mutate(toDelete.id)} onCancel={() => setToDelete(null)} />
    </>
  );
}
