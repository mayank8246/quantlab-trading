"use client";
import { useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Upload } from "lucide-react";
import { download, errMsg, get } from "@/lib/api";
import { useInstruments } from "@/lib/hooks";
import type { Prices } from "@/lib/types";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, FreshnessBadge, Input, Notice, PageSkeleton, Select, Stat, Table } from "@/components/ui/primitives";
import { Candles, Lines } from "@/components/charts/charts";
import { useToast } from "@/components/ui/overlay";
import { num, pct, tone } from "@/lib/utils";

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const inst = useInstruments();
  const [search, setSearch] = useState(useSearchParams().get("q") ?? "");
  const [sel, setSel] = useState<number | null>(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const list = useMemo(() => (inst.data ?? []).filter((i) => (i.symbol + i.name).toLowerCase().includes(search.toLowerCase())), [inst.data, search]);
  const id = sel ?? inst.data?.[0]?.id ?? null;

  const prices = useQuery({
    queryKey: ["prices", id, start, end], enabled: id !== null,
    queryFn: () => get<Prices>(`/instruments/${id}/prices?${new URLSearchParams({ ...(start && { start }), ...(end && { end }) })}`),
  });
  const bars = prices.data?.bars ?? [];
  const shown = bars.slice(-120);

  const fileRef = useRef<HTMLInputElement>(null);
  const [upSymbol, setUpSymbol] = useState("");
  const [upName, setUpName] = useState("");
  const upload = useMutation({
    mutationFn: async () => {
      const f = fileRef.current?.files?.[0];
      if (!f) throw new Error("Choose a CSV file first");
      const fd = new FormData();
      fd.append("file", f); fd.append("symbol", upSymbol); fd.append("name", upName);
      const res = await fetch("/api/v1/market-data/upload", { method: "POST", body: fd, credentials: "same-origin" });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error?.message ?? "Upload failed");
      return body as { instrument: { id: number; symbol: string }; rows_imported: number };
    },
    onSuccess: (r) => { toast("success", `Imported ${r.rows_imported} rows into ${r.instrument.symbol}`); qc.invalidateQueries({ queryKey: ["instruments"] }); qc.invalidateQueries({ queryKey: ["prices"] }); setSel(r.instrument.id); if (fileRef.current) fileRef.current.value = ""; },
    onError: (e) => toast("error", errMsg(e)),
  });

  if (inst.isLoading) return <PageSkeleton />;
  if (inst.isError) return <ErrorState error={inst.error} retry={() => inst.refetch()} />;
  const cur = inst.data!.find((i) => i.id === id);
  const last = bars.at(-1), prev = bars.at(-2);

  return (
    <>
      <PageHeader title="Market Data" sub="Browse OHLCV history, inspect data provenance, export CSV, or upload your own series." />
      <div className="grid gap-5 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <Card className="h-fit">
          <div className="space-y-3 p-3">
            <Input placeholder="Search symbol or name" aria-label="Search instruments" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <ul className="max-h-96 divide-y divide-line/60 overflow-y-auto" aria-label="Instruments">
            {list.length === 0 && <li><EmptyState title="No matches" /></li>}
            {list.map((i) => (
              <li key={i.id}>
                <button onClick={() => setSel(i.id)} aria-pressed={i.id === id} className={`flex w-full items-center justify-between gap-2 px-4 py-2 text-left text-sm hover:bg-panel2 ${i.id === id ? "bg-panel2 shadow-[inset_3px_0_0_var(--gold)]" : ""}`}>
                  <span><span className="font-medium">{i.symbol}</span><span className="block text-[11px] text-muted">{i.name}</span></span>
                  <FreshnessBadge value={i.data_source?.freshness} />
                </button>
              </li>
            ))}
          </ul>
        </Card>

        <div className="space-y-5">
          {cur && (
            <Card>
              <CardHeader title={<>{cur.symbol} <span className="ml-1 font-normal text-muted">{cur.name}</span></>}
                sub={<>Source: {cur.data_source?.name ?? "unknown"} · {cur.n_bars} bars · {cur.first_date} → {cur.last_date}</>}
                right={<div className="flex items-center gap-2"><FreshnessBadge value={cur.data_source?.freshness} />
                  <Button variant="outline" size="sm" onClick={() => download(`/instruments/${cur.id}/export.csv?${new URLSearchParams({ ...(start && { start }), ...(end && { end }) })}`, `${cur.symbol}.csv`).catch((e) => toast("error", errMsg(e)))}><Download className="size-3.5" />CSV</Button></div>} />
              <div className="space-y-3 p-4">
                {prices.data && <Notice tone={cur.data_source?.freshness === "demo" ? "gold" : "muted"}>{prices.data.freshness_note}</Notice>}
                <div className="flex flex-wrap gap-3">
                  <Field label="From"><Input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></Field>
                  <Field label="To"><Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
                  {(start || end) && <Button variant="ghost" size="sm" className="self-end" onClick={() => { setStart(""); setEnd(""); }}>Clear</Button>}
                </div>
                {prices.isLoading ? <PageSkeleton /> : prices.isError ? <ErrorState error={prices.error} retry={() => prices.refetch()} /> : bars.length === 0 ? <EmptyState title="No data in this range" /> : (
                  <>
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                      <Stat label="Last close" value={num(last?.close)} sub={last?.date} />
                      <Stat label="1d change" value={pct(last?.daily_return)} tone={tone(last?.daily_return)} />
                      <Stat label="Day range" value={`${num(last?.low)} – ${num(last?.high)}`} />
                      <Stat label="Prev close" value={num(prev?.close)} />
                    </div>
                    <p className="text-xs text-muted">Candlesticks show the latest {shown.length} bars of the selected range.</p>
                    <Candles bars={shown} />
                    <h4 className="text-xs font-medium text-muted">Daily returns</h4>
                    <Lines data={bars.map((b) => ({ date: b.date, ret: b.daily_return }))} series={[{ key: "ret", label: "Daily return" }]} height={150} fmt={(v) => `${(v * 100).toFixed(1)}%`} refY={0} />
                  </>
                )}
              </div>
            </Card>
          )}
          {bars.length > 0 && (
            <Card>
              <CardHeader title="Recent bars" />
              <Table head={["Date", "Open", "High", "Low", "Close", "Volume", "Return"]}>
                {bars.slice(-15).reverse().map((b) => (
                  <tr key={b.date}><td>{b.date}</td><td>{num(b.open)}</td><td>{num(b.high)}</td><td>{num(b.low)}</td><td>{num(b.close)}</td><td>{b.volume.toLocaleString("en-IN")}</td><td className={tone(b.daily_return)}>{pct(b.daily_return)}</td></tr>
                ))}
              </Table>
            </Card>
          )}
          <Card>
            <CardHeader title="Upload CSV" sub="Columns: Date, Open, High, Low, Close, Volume (case-insensitive; Adj Close ignored). Re-uploading a symbol replaces its series. Max 5 MB." />
            <form className="grid gap-3 p-4 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); upload.mutate(); }}>
              <Field label="Symbol"><Input required maxLength={20} value={upSymbol} onChange={(e) => setUpSymbol(e.target.value)} placeholder="e.g. WIPRO" /></Field>
              <Field label="Name (optional)"><Input value={upName} onChange={(e) => setUpName(e.target.value)} /></Field>
              <Field label="File"><input ref={fileRef} type="file" accept=".csv,text/csv" required className="w-full text-xs text-muted file:mr-2 file:rounded file:border-0 file:bg-panel2 file:px-2 file:py-1.5 file:text-fg" /></Field>
              <Button type="submit" loading={upload.isPending} className="self-end"><Upload className="size-4" />Upload</Button>
            </form>
          </Card>
        </div>
      </div>
    </>
  );
}
