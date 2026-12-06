"use client";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { del, errMsg, get, post } from "@/lib/api";
import { useInstruments } from "@/lib/hooks";
import type { BacktestDetail, CatalogueItem, Strategy } from "@/lib/types";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageSkeleton, Select, Table, Textarea } from "@/components/ui/primitives";
import { ConfirmDialog, useToast } from "@/components/ui/overlay";
import { Lines } from "@/components/charts/charts";
import { fmtMetric } from "@/components/metrics";
import { tone } from "@/lib/utils";

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const cat = useQuery({ queryKey: ["catalogue"], queryFn: () => get<CatalogueItem[]>("/strategies/catalogue"), staleTime: Infinity });
  const saved = useQuery({ queryKey: ["strategies"], queryFn: () => get<Strategy[]>("/strategies") });
  const inst = useInstruments();

  const [type, setType] = useState("sma_crossover");
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [allowShort, setAllowShort] = useState(false);
  const [vals, setVals] = useState<Record<string, number>>({});
  const [toDelete, setToDelete] = useState<Strategy | null>(null);
  const spec = cat.data?.find((c) => c.type === type);
  const params = useMemo(() => Object.fromEntries(Object.entries(spec?.params ?? {}).map(([k, p]) => [k, vals[`${type}.${k}`] ?? p.default])), [spec, vals, type]);

  const create = useMutation({
    mutationFn: () => post<Strategy>("/strategies", { name: name || `${spec?.name} (${Object.values(params).join("/")})`, type, description: desc, allow_short: allowShort, parameters: params }),
    onSuccess: (s) => { toast("success", `Saved “${s.name}”`); setName(""); setDesc(""); qc.invalidateQueries({ queryKey: ["strategies"] }); },
    onError: (e) => toast("error", errMsg(e)),
  });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/strategies/${id}`),
    onSuccess: () => { toast("success", "Strategy deleted"); setToDelete(null); setCmp((c) => c.filter((x) => x !== toDelete?.id)); qc.invalidateQueries({ queryKey: ["strategies"] }); },
    onError: (e) => toast("error", errMsg(e)),
  });

  // ----- compare -----
  const [cmp, setCmp] = useState<number[]>([]);
  const [cmpInst, setCmpInst] = useState<number | null>(null);
  const compare = useMutation({
    mutationFn: async () => {
      const iid = cmpInst ?? inst.data![0].id;
      return Promise.all(cmp.map((id) => post<BacktestDetail>("/backtests", { strategy_id: id, instrument_id: iid, validation_mode: "out_of_sample", name: "Comparison run" })));
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["backtests"] }),
    onError: (e) => toast("error", errMsg(e)),
  });

  if (cat.isLoading || saved.isLoading || inst.isLoading) return <PageSkeleton />;
  if (cat.isError || saved.isError) return <ErrorState error={cat.error ?? saved.error} retry={() => { cat.refetch(); saved.refetch(); }} />;
  const res = compare.data;

  return (
    <>
      <PageHeader title="Strategy Lab" sub="Define rule-based strategies with explicit parameters. Rules are shown in plain language before anything runs; signals use only past data and execute on the next bar." />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader title="Create a strategy" />
          <form className="space-y-4 p-4" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
            <Field label="Type"><Select value={type} onChange={(e) => setType(e.target.value)}>{cat.data!.map((c) => <option key={c.type} value={c.type}>{c.name}</option>)}</Select></Field>
            {spec && <div className="rounded-md border border-line bg-bg p-3 text-xs"><p className="mb-1 font-medium text-gold">Hypothesis</p><p className="text-muted">{spec.hypothesis}</p></div>}
            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(spec?.params ?? {}).map(([k, p]) => (
                <Field key={k} label={p.label} hint={`${p.min} – ${p.max}`}>
                  <Input type="number" min={p.min} max={p.max} step={p.step} value={params[k]} onChange={(e) => setVals({ ...vals, [`${type}.${k}`]: Number(e.target.value) })} />
                </Field>
              ))}
            </div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={allowShort} onChange={(e) => setAllowShort(e.target.checked)} />Allow short positions (simulated; no borrow costs)</label>
            <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} placeholder="Auto-generated if empty" /></Field>
            <Field label="Description (optional)"><Textarea value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={2000} /></Field>
            <Button type="submit" loading={create.isPending}>Save strategy</Button>
          </form>
        </Card>
        <Card>
          <CardHeader title="Rules (default parameters)" sub="Your saved strategy shows its exact rules with your values." />
          <ol className="list-decimal space-y-2 p-4 pl-8 text-sm text-muted">{(spec?.rules ?? []).map((r) => <li key={r}>{r}</li>)}</ol>
          <div className="px-4 pb-4"><Notice tone="muted">Backtests are simulations. They do not guarantee future results.</Notice></div>
        </Card>
      </div>

      <Card className="mt-5">
        <CardHeader title="Saved strategies" sub="Tick two or more to compare them on one instrument (out-of-sample split)." />
        {saved.data!.length === 0 ? <EmptyState title="No strategies yet" text="Create your first strategy above." /> : (
          <ul className="divide-y divide-line/60">
            {saved.data!.map((s) => (
              <li key={s.id} className="flex items-start gap-3 px-4 py-3">
                <input type="checkbox" aria-label={`Compare ${s.name}`} className="mt-1" checked={cmp.includes(s.id)} onChange={(e) => setCmp(e.target.checked ? [...cmp, s.id] : cmp.filter((x) => x !== s.id))} />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium">{s.name} <span className="ml-1 text-xs text-muted">{s.type}</span></p>
                  <p className="num text-xs text-muted">{Object.entries(s.parameters).map(([k, v]) => `${k}=${v}`).join(" · ")}{s.allow_short ? " · long/short" : " · long-only"}</p>
                  <details className="mt-1 text-xs text-muted"><summary className="cursor-pointer hover:text-fg">Rules</summary><ol className="mt-1 list-decimal space-y-1 pl-5">{s.rules.map((r) => <li key={r}>{r}</li>)}</ol></details>
                </div>
                <Button variant="ghost" size="sm" aria-label={`Delete ${s.name}`} onClick={() => setToDelete(s)}><Trash2 className="size-4" /></Button>
              </li>
            ))}
          </ul>
        )}
        {cmp.length >= 2 && (
          <div className="flex flex-wrap items-end gap-3 border-t border-line p-4">
            <Field label="Compare on"><Select value={cmpInst ?? inst.data![0].id} onChange={(e) => setCmpInst(Number(e.target.value))}>{inst.data!.map((i) => <option key={i.id} value={i.id}>{i.symbol}</option>)}</Select></Field>
            <Button loading={compare.isPending} onClick={() => compare.mutate()}>Compare {cmp.length} strategies</Button>
          </div>
        )}
      </Card>

      {res && (
        <Card className="mt-5">
          <CardHeader title="Comparison" sub="Same instrument, dates, costs and split. Out-of-sample columns are the honest ones." />
          <Table head={["Strategy", "Return", "Sharpe", "Max DD", "OOS Sharpe", "Trades"]}>
            {res.map((r) => (
              <tr key={r.id}><td>{r.strategy_name}</td><td className={tone(r.total_return)}>{fmtMetric("pct", r.total_return)}</td><td>{fmtMetric("num", r.sharpe)}</td><td>{fmtMetric("pct", r.max_drawdown)}</td><td>{fmtMetric("num", r.oos_sharpe)}</td><td>{r.n_trades}</td></tr>
            ))}
          </Table>
          <div className="p-4">
            <Lines data={res[0].series.dates.map((d, i) => ({ date: d, ...Object.fromEntries(res.map((r, j) => [`s${j}`, r.series.equity[i] / r.series.equity[0]])), bench: res[0].series.benchmark_equity[i] / res[0].series.benchmark_equity[0] }))}
              series={[...res.map((r, j) => ({ key: `s${j}`, label: r.strategy_name })), { key: "bench", label: "Buy & hold", dash: true, color: "#8a95a8" }]} fmt={(v) => v.toFixed(2)} />
          </div>
        </Card>
      )}
      <ConfirmDialog open={!!toDelete} danger title="Delete strategy?" text={`“${toDelete?.name}” will be removed. Past backtests that used it are kept.`} confirmLabel="Delete" loading={remove.isPending} onConfirm={() => toDelete && remove.mutate(toDelete.id)} onCancel={() => setToDelete(null)} />
    </>
  );
}
