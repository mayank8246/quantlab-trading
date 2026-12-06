"use client";
import * as React from "react";
import type { Bar } from "@/lib/calculators";

export const C = { up: "#22c07a", down: "#ef4f5e", info: "#4c8dff", amber: "#e5a935", violet: "#a07bf5", muted: "#8a95a8", line: "#1b2a47" };
const W = 640;

export type Series = { values: (number | null)[]; color: string; dash?: boolean; label?: string; width?: number };

function scale(all: (number | null)[], h: number, pad = 8) {
  const v = all.filter((x): x is number => x != null);
  const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  return (x: number) => pad + (h - 2 * pad) * (1 - (x - lo) / span);
}
const path = (vals: (number | null)[], n: number, y: (v: number) => number, xf?: (i: number) => number) => {
  let d = "", pen = false;
  vals.forEach((v, i) => {
    if (v == null) { pen = false; return; }
    d += `${pen ? "L" : "M"}${(xf ? xf(i) : (i / Math.max(n - 1, 1)) * (W - 16) + 8).toFixed(1)},${y(v).toFixed(1)} `;
    pen = true;
  });
  return d;
};

export function Frame({ title, caption, children, legend }: { title: string; caption?: string; children: React.ReactNode; legend?: { label: string; color: string }[] }) {
  return (
    <figure className="rounded-lg border border-line bg-bg p-3">
      <figcaption className="mb-1 flex flex-wrap items-center justify-between gap-2 text-xs"><span className="font-medium">{title}</span><span className="rounded bg-amber/15 px-1.5 py-0.5 text-[10px] text-amber">Illustration · fictional data</span></figcaption>
      {children}
      {legend && <div className="mt-1 flex flex-wrap gap-3 text-[11px] text-muted">{legend.map((l) => <span key={l.label} className="flex items-center gap-1.5"><i className="inline-block h-0.5 w-3" style={{ background: l.color }} />{l.label}</span>)}</div>}
      {caption && <p className="mt-1.5 text-[11px] text-muted">{caption}</p>}
    </figure>
  );
}

export function LineSvg({ series, height = 180, hlines = [], label }: { series: Series[]; height?: number; hlines?: { v: number; color: string; label?: string }[]; label: string }) {
  const y = scale([...series.flatMap((s) => s.values), ...hlines.map((h) => h.v)], height);
  const n = Math.max(...series.map((s) => s.values.length));
  return (
    <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label} className="h-auto w-full">
      {hlines.map((h, i) => (<g key={i}><line x1="8" x2={W - 8} y1={y(h.v)} y2={y(h.v)} stroke={h.color} strokeDasharray="5 4" /><text x={W - 10} y={y(h.v) - 3} fill={h.color} fontSize="10" textAnchor="end">{h.label}</text></g>))}
      {series.map((s, i) => <path key={i} d={path(s.values, n, y)} fill="none" stroke={s.color} strokeWidth={s.width ?? 1.6} strokeDasharray={s.dash ? "5 4" : undefined} />)}
    </svg>
  );
}

export function CandleSvg({ bars, height = 200, overlays = [], hlines = [], label = "Candlestick chart" }: { bars: Pick<Bar, "o" | "h" | "l" | "c">[]; height?: number; overlays?: Series[]; hlines?: { v: number; color: string; label?: string }[]; label?: string }) {
  const y = scale([...bars.flatMap((b) => [b.h, b.l]), ...overlays.flatMap((s) => s.values), ...hlines.map((h) => h.v)], height);
  const step = (W - 16) / bars.length, bw = Math.max(Math.min(step * 0.6, 28), 2);
  return (
    <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label} className="h-auto w-full">
      {hlines.map((h, i) => (<g key={i}><line x1="8" x2={W - 8} y1={y(h.v)} y2={y(h.v)} stroke={h.color} strokeDasharray="5 4" /><text x={W - 10} y={y(h.v) - 3} fill={h.color} fontSize="10" textAnchor="end">{h.label}</text></g>))}
      {bars.map((b, i) => {
        const x = 8 + step * i + step / 2, col = b.c >= b.o ? C.up : C.down;
        return (<g key={i}><line x1={x} x2={x} y1={y(b.h)} y2={y(b.l)} stroke={col} /><rect x={x - bw / 2} width={bw} y={Math.min(y(b.o), y(b.c))} height={Math.max(Math.abs(y(b.o) - y(b.c)), 1.2)} fill={col} /></g>);
      })}
      {overlays.map((s, i) => <path key={i} d={path(s.values, bars.length, y, (k) => 8 + step * k + step / 2)} fill="none" stroke={s.color} strokeWidth={1.5} strokeDasharray={s.dash ? "5 4" : undefined} />)}
    </svg>
  );
}

export function BarsSvg({ values, height = 60, color = C.info, label }: { values: number[]; height?: number; color?: string; label: string }) {
  const hi = Math.max(...values.map(Math.abs)) || 1, step = (W - 16) / values.length;
  return (
    <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label} className="h-auto w-full">
      {values.map((v, i) => { const h = (Math.abs(v) / hi) * (height - 6); return <rect key={i} x={8 + step * i + 1} width={Math.max(step - 2, 1)} y={v >= 0 ? height - 2 - h : height / 2} height={v >= 0 ? h : h / 2} fill={v >= 0 ? color : C.down} opacity="0.85" />; })}
    </svg>
  );
}
