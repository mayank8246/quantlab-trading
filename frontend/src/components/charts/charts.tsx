"use client";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Bar as PriceBar } from "@/lib/types";

export const PALETTE = ["#22c07a", "#4c8dff", "#a07bf5", "#e5a935", "#ef4f5e", "#2dd4bf"];
const axis = { stroke: "#8a95a8", fontSize: 11, tickLine: false, axisLine: { stroke: "#1b2a47" } } as const;
const tip = { contentStyle: { background: "#131e36", border: "1px solid #1b2a47", borderRadius: 6, fontSize: 12 }, labelStyle: { color: "#8a95a8" }, itemStyle: { color: "#e6e9ef" } };

export function downsample<T>(rows: T[], max = 400): T[] {
  if (rows.length <= max) return rows;
  const step = Math.ceil(rows.length / max);
  return rows.filter((_, i) => i % step === 0 || i === rows.length - 1);
}

type Row = Record<string, number | string | null>;
export function Lines({ data, x = "date", series, height = 280, fmt = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 }), refY }:
  { data: Row[]; x?: string; series: { key: string; label: string; color?: string; dash?: boolean }[]; height?: number; fmt?: (v: number) => string; refY?: number }) {
  const rows = downsample(data);
  return (
    <div role="img" aria-label={`Line chart: ${series.map((s) => s.label).join(", ")}`}>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke="#1b2a47" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey={x} {...axis} minTickGap={48} />
          <YAxis {...axis} width={64} tickFormatter={fmt} domain={["auto", "auto"]} />
          <Tooltip {...tip} formatter={(v) => fmt(Number(v))} />
          {refY !== undefined && <ReferenceLine y={refY} stroke="#8a95a8" strokeDasharray="4 4" />}
          {series.map((s, i) => <Line key={s.key} dataKey={s.key} name={s.label} dot={false} strokeWidth={1.6} stroke={s.color ?? PALETTE[i % PALETTE.length]} strokeDasharray={s.dash ? "5 4" : undefined} isAnimationActive={false} connectNulls />)}
        </LineChart>
      </ResponsiveContainer>
      <Legend items={series.map((s, i) => ({ label: s.label, color: s.color ?? PALETTE[i % PALETTE.length] }))} />
    </div>
  );
}

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  if (items.length < 2) return null;
  return <div className="mt-1 flex flex-wrap gap-3 text-[11px] text-muted">{items.map((i) => <span key={i.label} className="flex items-center gap-1.5"><i className="inline-block h-0.5 w-3" style={{ background: i.color }} />{i.label}</span>)}</div>;
}

export function DrawdownArea({ data, height = 180 }: { data: Row[]; height?: number }) {
  return (
    <div role="img" aria-label="Drawdown chart">
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={downsample(data)} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke="#1b2a47" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="date" {...axis} minTickGap={48} />
          <YAxis {...axis} width={64} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} />
          <Tooltip {...tip} formatter={(v) => `${(Number(v) * 100).toFixed(2)}%`} />
          <Area dataKey="drawdown" name="Drawdown" stroke="#ef4f5e" fill="#ef4f5e" fillOpacity={0.18} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Bars({ data, x, y, height = 220, signed = false, fmt = (v: number) => String(v) }: { data: Row[]; x: string; y: string; height?: number; signed?: boolean; fmt?: (v: number) => string }) {
  return (
    <div role="img" aria-label={`Bar chart of ${y}`}>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke="#1b2a47" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey={x} {...axis} minTickGap={24} />
          <YAxis {...axis} width={56} tickFormatter={fmt} />
          <Tooltip {...tip} formatter={(v) => fmt(Number(v))} />
          <Bar dataKey={y} isAnimationActive={false} fill="#4c8dff">
            {signed && data.map((d, i) => <Cell key={i} fill={Number(d[y]) >= 0 ? "#22c07a" : "#ef4f5e"} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Candlesticks: a [low, high] range bar for the wick plus a custom body drawn from open/close. */
type CandleShapeProps = { x?: number; y?: number; width?: number; height?: number; payload?: PriceBar & { range: [number, number] } };
function Candle({ x = 0, y = 0, width = 0, height = 0, payload }: CandleShapeProps) {
  if (!payload) return null;
  const { open, close, high, low } = payload;
  const up = close >= open;
  const color = up ? "#22c07a" : "#ef4f5e";
  const k = high > low ? height / (high - low) : 0;
  const top = y + (high - Math.max(open, close)) * k;
  const bodyH = Math.max(Math.abs(close - open) * k, 1);
  const cx = x + width / 2;
  return (
    <g>
      <line x1={cx} x2={cx} y1={y} y2={y + height} stroke={color} strokeWidth={1} />
      <rect x={x + width * 0.15} y={top} width={Math.max(width * 0.7, 1)} height={bodyH} fill={color} />
    </g>
  );
}
export function Candles({ bars, height = 340 }: { bars: PriceBar[]; height?: number }) {
  const data = bars.map((b) => ({ ...b, range: [b.low, b.high] as [number, number] }));
  return (
    <div role="img" aria-label="Candlestick chart with volume">
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke="#1b2a47" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="date" {...axis} minTickGap={48} />
          <YAxis {...axis} width={64} domain={["dataMin", "dataMax"]} tickFormatter={(v) => Number(v).toFixed(0)} />
          <Tooltip {...tip} content={({ active, payload }) => {
            const p = active ? (payload?.[0]?.payload as PriceBar | undefined) : undefined;
            if (!p) return null;
            return (
              <div className="rounded-md border border-line bg-panel2 px-3 py-2 text-xs num">
                <p className="mb-1 text-muted">{p.date}</p>
                <p>O {p.open.toFixed(2)} · H {p.high.toFixed(2)}</p><p>L {p.low.toFixed(2)} · C {p.close.toFixed(2)}</p>
                <p className="text-muted">Vol {p.volume.toLocaleString("en-IN")}</p>
              </div>
            );
          }} />
          <Bar dataKey="range" shape={(p: unknown) => <Candle {...(p as CandleShapeProps)} />} isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
      <ResponsiveContainer width="100%" height={70}>
        <BarChart data={bars} margin={{ top: 0, right: 12, bottom: 0, left: 0 }}>
          <XAxis dataKey="date" hide />
          <YAxis {...axis} width={64} tickFormatter={(v) => `${(Number(v) / 1e6).toFixed(1)}M`} />
          <Bar dataKey="volume" fill="#4c8dff" fillOpacity={0.5} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Correlation heatmap as an accessible table. */
export function Heatmap({ labels, matrix }: { labels: string[]; matrix: number[][] }) {
  const bg = (v: number) => (v >= 0 ? `rgba(34,192,122,${Math.abs(v) * 0.75})` : `rgba(76,141,255,${Math.abs(v) * 0.75})`);
  return (
    <div className="overflow-x-auto">
      <table className="text-xs num" aria-label="Correlation matrix">
        <thead><tr><th />{labels.map((l) => <th key={l} className="px-2 py-1 font-medium text-muted">{l}</th>)}</tr></thead>
        <tbody>{matrix.map((row, i) => (
          <tr key={labels[i]}><th className="pr-2 text-right font-medium text-muted">{labels[i]}</th>{row.map((v, j) => <td key={j} className="h-9 w-16 text-center" style={{ background: bg(v) }}>{v.toFixed(2)}</td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}

/** Tiny area sparkline for KPI cards (decorative; the number beside it is the source of truth). */
export function Sparkline({ values, color = "#22c07a", height = 52 }: { values: number[]; color?: string; height?: number }) {
  if (values.length < 2) return null;
  const data = downsample(values.map((v, i) => ({ i, v })), 80);
  const id = `sp${color.slice(1)}`;
  return (
    <div aria-hidden className="w-full">
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={data} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
          <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={0.35} /><stop offset="100%" stopColor={color} stopOpacity={0} /></linearGradient></defs>
          <YAxis hide domain={["dataMin", "dataMax"]} />
          <Area dataKey="v" stroke={color} strokeWidth={1.6} fill={`url(#${id})`} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
