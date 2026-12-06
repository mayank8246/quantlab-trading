"use client";
import * as React from "react";
import { useMemo, useState } from "react";
import { Card, CardHeader, Field, Input, Notice, Select } from "@/components/ui/primitives";
import { Button } from "@/components/ui/primitives";
import { C, CandleSvg, LineSvg, BarsSvg } from "./svg";
import {
  PATTERNS, STRATEGIES, blackScholes, bollinger, breakevens, cagr, compound, diversification, ema, fictionalBars, macd, payoffAt, payoffCurve,
  realReturn, riskReward, rsi, runStrategy, sip, sma, stats, type Leg, type StrategyKey,
} from "@/lib/calculators";
import { money, num, pct } from "@/lib/utils";

export function Num({ label, value, onChange, step = 1, min, max, hint }: { label: string; value: number; onChange: (v: number) => void; step?: number; min?: number; max?: number; hint?: string }) {
  return <Field label={label} hint={hint}><Input type="number" inputMode="decimal" value={Number.isFinite(value) ? value : ""} step={step} min={min} max={max} onChange={(e) => onChange(e.target.value === "" ? NaN : Number(e.target.value))} /></Field>;
}
export function FormulaBox({ formula, assumptions }: { formula: string; assumptions: string[] }) {
  return (
    <div className="mt-3 rounded-lg border border-line bg-bg p-3 text-xs">
      <p className="font-medium">Formula</p><p className="mt-1 font-mono text-[11px] text-fg/90">{formula}</p>
      <p className="mt-2 font-medium">Assumptions and limits</p><ul className="mt-1 list-disc space-y-0.5 pl-4 text-muted">{assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
    </div>
  );
}
const Out = ({ label, value, tone }: { label: string; value: React.ReactNode; tone?: string }) => <div className="rounded-lg border border-line bg-bg p-3"><p className="text-[11px] text-muted">{label}</p><p className={`num mt-0.5 text-base font-semibold ${tone ?? ""}`}>{value}</p></div>;
const Tool = ({ title, sub, children }: { title: string; sub?: string; children: React.ReactNode }) => <Card><CardHeader title={title} sub={sub} /><div className="p-4">{children}</div></Card>;

// ------------------------------------------------------------------------------------------------ technical analysis
export function CandlestickExplorer() {
  const [o, setO] = useState(100), [h, setH] = useState(106), [l, setL] = useState(96), [c, setC] = useState(104);
  const hi = Math.max(h, o, c), lo = Math.min(l, o, c);
  const range = hi - lo || 1, body = Math.abs(c - o), upper = hi - Math.max(o, c), lower = Math.min(o, c) - lo;
  const read = [
    c > o ? "Close above open: a bullish (green) candle." : c < o ? "Close below open: a bearish (red) candle." : "Open equals close: a doji (indecision).",
    body / range < 0.1 ? "Very small body: neither side won the period." : body / range > 0.7 ? "Large body: one side dominated the period." : "Medium body.",
    lower / range > 0.5 ? "Long lower wick: price was pushed down but rejected." : upper / range > 0.5 ? "Long upper wick: price was pushed up but rejected." : "Wicks are modest.",
  ];
  return (
    <Tool title="Candlestick explorer" sub="Move the four numbers and see how one candle is built. Values are made up.">
      <div className="grid gap-4 md:grid-cols-2"><div className="grid grid-cols-2 gap-3"><Num label="Open" value={o} onChange={setO} step={0.5} /><Num label="High" value={h} onChange={setH} step={0.5} /><Num label="Low" value={l} onChange={setL} step={0.5} /><Num label="Close" value={c} onChange={setC} step={0.5} />
        {(h < Math.max(o, c) || l > Math.min(o, c)) && <p className="col-span-2 text-xs text-amber">High must be at least the open and close; low at most. The chart widens the range to stay valid.</p>}</div>
        <div><CandleSvg bars={[{ o, h: hi, l: lo, c }]} height={160} label="Your candle" /><ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-muted">{read.map((r) => <li key={r}>{r}</li>)}</ul></div></div>
      <h3 className="mb-2 mt-5 text-sm font-semibold">Pattern library</h3>
      <div className="grid gap-3 sm:grid-cols-3">{PATTERNS.map((p) => <button key={p.name} onClick={() => { setO(p.bars[p.bars.length - 1][0]); setH(p.bars[p.bars.length - 1][1]); setL(p.bars[p.bars.length - 1][2]); setC(p.bars[p.bars.length - 1][3]); }} className="rounded-md border border-line p-2 text-left hover:border-gold/60"><CandleSvg bars={p.bars.map(([a, b, d, e]) => ({ o: a, h: b, l: d, c: e }))} height={80} label={p.name} /><p className="text-xs font-medium">{p.name}</p><p className="text-[11px] text-muted">{p.text}</p></button>)}</div>
      <p className="mt-3 text-[11px] text-muted">Click a pattern to load its last candle. Patterns describe what happened inside a period; on their own they are weak predictors.</p>
    </Tool>
  );
}

const TERMS: [string, string][] = [
  ["Open / High / Low / Close", "The first, highest, lowest and last traded prices in a period (a candle)."], ["Volume", "Number of shares or contracts traded in a period."],
  ["Bid / Ask", "Best price a buyer will pay / a seller will accept. The gap is the spread."], ["Spread", "Ask minus bid: an implicit cost of trading."],
  ["Support", "A price area where falling prices have paused or reversed before."], ["Resistance", "A price area where rising prices have paused or reversed before."],
  ["Trend", "A persistent direction: higher highs and higher lows (up) or lower highs and lower lows (down)."], ["Moving average", "The average of recent prices; smooths noise but lags."],
  ["Breakout", "Price moving beyond a prior support or resistance area. Many breakouts fail."], ["Gap", "A jump between one period's close and the next period's open."],
  ["Volatility", "How much returns fluctuate, often the standard deviation of returns."], ["Drawdown", "Fall from a previous peak in value."],
  ["Liquidity", "How easily something can be traded without moving the price."], ["Slippage", "Difference between the expected and the actual fill price."],
  ["Stop-loss", "A pre-set order to exit a position at a loss limit. In fast markets it can fill worse than the stop price."], ["Leverage", "Using borrowed exposure; it magnifies both gains and losses."],
  ["Overbought / Oversold", "Labels from indicators like RSI. They do not mean a reversal is due."], ["Candlestick body / wick", "Body = open to close. Wicks (shadows) = range beyond the body."],
  ["Timeframe", "The period each bar covers (1 minute, 1 day, 1 week…). Patterns differ by timeframe."], ["Backtest", "Applying rules to past data to see how they would have performed: a simulation, not a promise."],
];
export function TerminologyGuide() {
  const [q, setQ] = useState("");
  const rows = TERMS.filter(([t, d]) => (t + d).toLowerCase().includes(q.toLowerCase()));
  return (
    <Tool title="Chart terminology guide" sub="Plain-language definitions of terms you will meet on charts.">
      <Input aria-label="Search terms" placeholder="Search terms" value={q} onChange={(e) => setQ(e.target.value)} className="mb-3 max-w-sm" />
      <dl className="grid gap-x-6 gap-y-2 md:grid-cols-2">{rows.map(([t, d]) => <div key={t}><dt className="text-sm font-medium">{t}</dt><dd className="text-xs text-muted">{d}</dd></div>)}</dl>
      {rows.length === 0 && <p className="text-sm text-muted">No term matches.</p>}
    </Tool>
  );
}

type Ind = "sma" | "ema" | "rsi" | "macd" | "bollinger";
export function IndicatorExplorer() {
  const [ind, setInd] = useState<Ind>("sma"), [n, setN] = useState(20), [seed, setSeed] = useState(7);
  const bars = useMemo(() => fictionalBars(120, seed, 100, 0.0006, 0.014), [seed]);
  const cl = bars.map((b) => b.c);
  const info: Record<Ind, { f: string; a: string }> = {
    sma: { f: "SMA(n) = (P₁ + … + Pₙ) / n", a: "Equal weight on the last n closes; lags by roughly (n−1)/2 bars." },
    ema: { f: "EMA = P·k + EMA_prev·(1−k),  k = 2/(n+1)", a: "More weight on recent prices; reacts faster than SMA but still lags." },
    rsi: { f: "RSI = 100 − 100 / (1 + avgGain/avgLoss)  (Wilder smoothing over n bars)", a: "Bounded 0–100. The 70/30 levels are conventions; trends can keep RSI extreme for long." },
    macd: { f: "MACD = EMA(12) − EMA(26);  signal = EMA(9) of MACD", a: "Momentum/trend tool; crossovers are frequent and often late or false in ranges." },
    bollinger: { f: "Bands = SMA(n) ± 2·σ(n)", a: "Bands widen with volatility. A touch is not by itself a signal." },
  };
  const mac = macd(cl), bb = bollinger(cl, n, 2);
  return (
    <Tool title="Indicator explorer" sub="Apply an indicator to a fictional price path and change its length.">
      <div className="mb-3 grid gap-3 sm:grid-cols-3"><Field label="Indicator"><Select value={ind} onChange={(e) => setInd(e.target.value as Ind)}><option value="sma">Simple moving average</option><option value="ema">Exponential moving average</option><option value="rsi">RSI</option><option value="macd">MACD</option><option value="bollinger">Bollinger Bands</option></Select></Field>
        {ind !== "macd" && <Num label="Length n" value={n} onChange={(v) => setN(Math.max(2, Math.min(60, Math.round(v) || 2)))} min={2} max={60} />}
        <Field label="Fictional price path"><Select value={seed} onChange={(e) => setSeed(Number(e.target.value))}>{[7, 11, 21, 33, 42].map((s) => <option key={s} value={s}>Path {s}</option>)}</Select></Field></div>
      {ind === "rsi" ? <><LineSvg height={130} label="Price" series={[{ values: cl, color: C.muted }]} /><LineSvg height={100} label="RSI" series={[{ values: rsi(cl, n), color: C.amber }]} hlines={[{ v: 70, color: C.down, label: "70" }, { v: 30, color: C.up, label: "30" }]} /></>
        : ind === "macd" ? <><LineSvg height={130} label="Price" series={[{ values: cl, color: C.muted }]} /><LineSvg height={100} label="MACD" series={[{ values: mac.line, color: C.info }, { values: mac.signal, color: C.amber }]} /><BarsSvg label="Histogram" values={mac.hist.map((v) => v ?? 0)} color={C.up} /></>
          : <CandleSvg bars={bars} height={220} label="Price with indicator" overlays={ind === "sma" ? [{ values: sma(cl, n), color: C.amber }] : ind === "ema" ? [{ values: ema(cl, n), color: C.amber }] : [{ values: bb.mid, color: C.info }, { values: bb.upper, color: C.violet, dash: true }, { values: bb.lower, color: C.violet, dash: true }]} />}
      <FormulaBox formula={info[ind].f} assumptions={[info[ind].a, "Computed on fictional data for learning only."]} />
    </Tool>
  );
}

export function ChartExercise() {
  const [round, setRound] = useState(1), [guess, setGuess] = useState<string | null>(null), [score, setScore] = useState({ right: 0, total: 0 });
  const all = useMemo(() => fictionalBars(80, 100 + round * 13, 100, (round % 3 - 1) * 0.0012, 0.013), [round]);
  const shown = all.slice(0, 60), future = all.slice(60), move = future[future.length - 1].c / shown[59].c - 1;
  const truth = move > 0.02 ? "up" : move < -0.02 ? "down" : "sideways";
  const answer = (g: string) => { setGuess(g); setScore((s) => ({ right: s.right + +(g === truth), total: s.total + 1 })); };
  return (
    <Tool title="Chart reading exercise" sub="Look at 60 fictional bars, then guess the next 20: up, down or sideways (±2%).">
      <CandleSvg bars={guess ? all : shown} height={220} label="Exercise chart" hlines={guess ? [{ v: shown[59].c, color: C.amber, label: "decision point" }] : []} />
      {!guess ? <div className="mt-3 flex gap-2">{["up", "sideways", "down"].map((g) => <Button key={g} variant="outline" onClick={() => answer(g)} className="capitalize">{g}</Button>)}</div> : (
        <div className="mt-3 space-y-2 text-sm" role="status"><p>You said <b>{guess}</b>; the next 20 bars moved <b className={move >= 0 ? "text-up" : "text-down"}>{pct(move, 1)}</b> ({truth}). {guess === truth ? "Matched." : "Missed."}</p>
          <p className="text-xs text-muted">Random paths are hard to predict: even skilled readers are often wrong. This is why risk control matters more than any single call.</p><Button size="sm" onClick={() => { setGuess(null); setRound((r) => r + 1); }}>Next chart</Button></div>)}
      <p className="mt-2 text-xs text-muted">Score: {score.right}/{score.total}. Compare it to the 33% you would get by pure chance.</p>
    </Tool>
  );
}

// ------------------------------------------------------------------------------------------------ investing
export function CompoundCalculator() {
  const [p, setP] = useState(100000), [r, setR] = useState(8), [t, setT] = useState(20), [c, setC] = useState(12000);
  const res = useMemo(() => compound(p || 0, (r || 0) / 100, Math.max(0, Math.round(t || 0)), c || 0), [p, r, t, c]);
  const v = res.value;
  return (
    <Tool title="Compound growth calculator" sub="Illustration with an assumed, constant rate. Real returns are uneven and not guaranteed.">
      <div className="grid gap-3 sm:grid-cols-4"><Num label="Start amount (₹)" value={p} onChange={setP} min={0} /><Num label="Annual return (%)" value={r} onChange={setR} step={0.5} /><Num label="Years" value={t} onChange={setT} min={0} max={60} /><Num label="Added each year (₹)" value={c} onChange={setC} min={0} /></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3"><Out label="Ending value" value={money(v.final)} /><Out label="Total put in" value={money(v.invested)} /><Out label="Growth" value={money(v.gain)} tone="text-up" /></div>
      <div className="mt-3"><LineSvg label="Value over time" series={[{ values: v.path.map((x) => x.value), color: C.up }, { values: v.path.map((x) => x.invested), color: C.muted, dash: true }]} /></div>
      <FormulaBox {...res} />
    </Tool>
  );
}
export function SipCalculator() {
  const [m, setM] = useState(10000), [r, setR] = useState(10), [y, setY] = useState(15);
  const res = sip(m || 0, (r || 0) / 100, y || 0);
  return (
    <Tool title="SIP (monthly investing) calculator" sub="What a fixed monthly amount could become at an ASSUMED return. Not a forecast.">
      <div className="grid gap-3 sm:grid-cols-3"><Num label="Monthly amount (₹)" value={m} onChange={setM} min={0} /><Num label="Assumed annual return (%)" value={r} onChange={setR} step={0.5} /><Num label="Years" value={y} onChange={setY} min={1} max={50} /></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3"><Out label="Invested" value={money(res.value.invested)} /><Out label="Future value" value={money(res.value.final)} /><Out label="Gain" value={money(res.value.final - res.value.invested)} tone="text-up" /></div>
      <FormulaBox {...res} />
    </Tool>
  );
}
export function ReturnsCalculator() {
  const [s, setS] = useState(100000), [e, setE] = useState(180000), [y, setY] = useState(6), [nom, setNom] = useState(9), [inf, setInf] = useState(5);
  const cg = cagr(s, e, y), rr = realReturn(nom / 100, inf / 100);
  return (
    <Tool title="CAGR and real return">
      <div className="grid gap-3 sm:grid-cols-3"><Num label="Start value" value={s} onChange={setS} min={0} /><Num label="End value" value={e} onChange={setE} min={0} /><Num label="Years" value={y} onChange={setY} min={0.1} step={0.5} /></div>
      <div className="mt-3"><Out label="CAGR" value={cg.value == null ? "n/a (needs positive values)" : pct(cg.value)} /></div><FormulaBox {...cg} />
      <div className="mt-5 grid gap-3 sm:grid-cols-2"><Num label="Nominal return (%)" value={nom} onChange={setNom} step={0.5} /><Num label="Inflation (%)" value={inf} onChange={setInf} step={0.5} /></div>
      <div className="mt-3"><Out label="Real return (after inflation)" value={pct(rr.value)} /></div><FormulaBox {...rr} />
    </Tool>
  );
}
export function DiversificationTool() {
  const [n, setN] = useState(10), [vol, setVol] = useState(25), [rho, setRho] = useState(0.4);
  const res = diversification(Math.max(1, Math.round(n || 1)), (vol || 0) / 100, Math.min(1, Math.max(-0.1, rho || 0)));
  const curve = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32].map((k) => diversification(k, (vol || 0) / 100, rho || 0).value.equalWeightVol * 100);
  return (
    <Tool title="Diversification tool" sub="How combining assets changes portfolio risk (equal weights).">
      <div className="grid gap-3 sm:grid-cols-3"><Num label="Number of assets" value={n} onChange={setN} min={1} max={100} /><Num label="Each asset's volatility (%)" value={vol} onChange={setVol} /><Num label="Average pairwise correlation" value={rho} onChange={setRho} step={0.1} min={-0.1} max={1} hint="0 = independent, 1 = move together" /></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-2"><Out label="Portfolio volatility" value={pct(res.value.equalWeightVol, 1)} /><Out label="Risk reduction vs one asset" value={pct(res.value.reduction, 1)} tone="text-up" /></div>
      <div className="mt-3"><LineSvg label="Volatility as assets are added" series={[{ values: curve, color: C.up }]} /><p className="text-[11px] text-muted">x-axis: 1, 2, 3, 4, 6, 8, 12, 16, 24, 32 assets. The curve flattens: the floor is set by correlation.</p></div>
      <FormulaBox {...res} />
    </Tool>
  );
}
export function RiskRewardCalculator() {
  const [entry, setEntry] = useState(100), [stop, setStop] = useState(96), [target, setTarget] = useState(110), [cap, setCap] = useState(500000), [rp, setRp] = useState(1), [wr, setWr] = useState(45);
  const res = riskReward(entry, stop, target, cap, rp / 100, wr / 100), v = res.value;
  return (
    <Tool title="Risk / reward and position size calculator" sub="A thought experiment with virtual numbers. Not a trade recommendation.">
      <div className="grid gap-3 sm:grid-cols-3"><Num label="Entry price" value={entry} onChange={setEntry} step={0.5} /><Num label="Stop price" value={stop} onChange={setStop} step={0.5} /><Num label="Target price" value={target} onChange={setTarget} step={0.5} />
        <Num label="Virtual capital (₹)" value={cap} onChange={setCap} /><Num label="Risk per idea (% of capital)" value={rp} onChange={setRp} step={0.25} /><Num label="Assumed win rate (%)" value={wr} onChange={setWr} /></div>
      {entry === stop && <p className="mt-2 text-xs text-amber">Entry and stop are equal: risk per unit is zero, so the ratio and size are undefined.</p>}
      <div className="mt-3 grid gap-3 sm:grid-cols-3"><Out label="Risk : reward" value={v.ratio == null ? "n/a" : `1 : ${num(v.ratio, 2)}`} /><Out label="Break-even win rate" value={v.breakevenWinRate == null ? "n/a" : pct(v.breakevenWinRate, 1)} /><Out label="Expectancy (in R, at your win rate)" value={v.expectancyPerTrade == null ? "n/a" : num(v.expectancyPerTrade, 2)} tone={v.expectancyPerTrade != null && v.expectancyPerTrade < 0 ? "text-down" : "text-up"} />
        <Out label="Capital at risk" value={money(v.capitalAtRisk)} /><Out label="Position size (units)" value={v.positionSize == null ? "n/a" : num(v.positionSize, 0)} /><Out label="Risk per unit" value={num(v.risk, 2)} /></div>
      <FormulaBox {...res} />
    </Tool>
  );
}

// ------------------------------------------------------------------------------------------------ derivatives (education)
const PRESETS: Record<string, { label: string; text: string; legs: (k: number, p: number) => Leg[] }> = {
  long_call: { label: "Long call", text: "Pay a premium for the right (not obligation) to buy at the strike. Max loss = premium.", legs: (k, p) => [{ kind: "call", side: 1, strike: k, premium: p, qty: 1 }] },
  long_put: { label: "Long put", text: "Pay a premium for the right to sell at the strike. Max loss = premium.", legs: (k, p) => [{ kind: "put", side: 1, strike: k, premium: p, qty: 1 }] },
  short_call: { label: "Short (naked) call", text: "Receive a premium and accept the obligation to sell at the strike. Loss is theoretically unlimited. Shown only to illustrate why this is dangerous.", legs: (k, p) => [{ kind: "call", side: -1, strike: k, premium: p, qty: 1 }] },
  covered_call: { label: "Covered call", text: "Own the underlying and sell a call. Caps upside in exchange for premium; downside of the stock remains.", legs: (k, p) => [{ kind: "stock", side: 1, strike: k, premium: 0, qty: 1 }, { kind: "call", side: -1, strike: k, premium: p, qty: 1 }] },
  bull_call_spread: { label: "Bull call spread", text: "Buy a call, sell a higher-strike call. Limits both cost and maximum profit.", legs: (k, p) => [{ kind: "call", side: 1, strike: k, premium: p, qty: 1 }, { kind: "call", side: -1, strike: k + 10, premium: p * 0.45, qty: 1 }] },
  straddle: { label: "Long straddle", text: "Buy a call and a put at the same strike. Profits from a large move either way; loses the premiums if price stays near the strike.", legs: (k, p) => [{ kind: "call", side: 1, strike: k, premium: p, qty: 1 }, { kind: "put", side: 1, strike: k, premium: p, qty: 1 }] },
};
export function PayoffTool() {
  const [key, setKey] = useState("long_call"), [k, setK] = useState(100), [p, setP] = useState(5);
  const pr = PRESETS[key], legs = pr.legs(k, p);
  const lo = k * 0.6, hi = k * 1.4, curve = payoffCurve(legs, lo, hi), vals = curve.map((x) => x.pnl);
  const bes = breakevens(legs, lo, hi);
  const edge = (s: number) => payoffAt(legs, s);
  const unlimitedLoss = key === "short_call", cappedProfit = key === "covered_call" || key === "bull_call_spread";
  return (
    <Tool title="Option payoff diagram" sub="Profit and loss AT EXPIRY per unit of a hypothetical position. Education only: no live prices, no orders, no recommendations.">
      <div className="grid gap-3 sm:grid-cols-3"><Field label="Strategy"><Select value={key} onChange={(e) => setKey(e.target.value)}>{Object.entries(PRESETS).map(([id, x]) => <option key={id} value={id}>{x.label}</option>)}</Select></Field><Num label="Strike" value={k} onChange={setK} min={1} /><Num label="Premium paid/received per option" value={p} onChange={setP} step={0.5} min={0} /></div>
      <p className="mt-2 text-xs text-muted">{pr.text}</p>
      <div className="mt-2"><LineSvg label="Payoff at expiry" series={[{ values: vals, color: C.up }]} hlines={[{ v: 0, color: C.muted, label: "0" }]} /><p className="text-[11px] text-muted">x-axis: underlying price at expiry from {num(lo, 0)} to {num(hi, 0)}</p></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3"><Out label="Break-even(s)" value={bes.length ? bes.map((b) => num(b, 1)).join(" and ") : "none in range"} /><Out label="Worst result in range" value={unlimitedLoss ? `${num(Math.min(...vals), 1)}+ (unlimited in theory)` : num(Math.min(...vals), 1)} tone="text-down" /><Out label="Best result in range" value={cappedProfit ? `${num(Math.max(...vals), 1)} (capped)` : num(Math.max(...vals), 1)} tone="text-up" /></div>
      <p className="mt-2 text-[11px] text-muted">At expiry price {num(k * 1.1, 0)}: {num(edge(k * 1.1), 2)} · at {num(k * 0.9, 0)}: {num(edge(k * 0.9), 2)} (per unit).</p>
      <FormulaBox formula="Long call: max(S − K, 0) − premium;  long put: max(K − S, 0) − premium;  short = negative of long;  stock: S − K" assumptions={["Payoff at expiry only: before expiry the value also depends on time and volatility.", "Ignores fees, taxes, margin, early exercise and dividends.", "Premiums here are made-up numbers, not quotes."]} />
    </Tool>
  );
}
export function GreeksTool() {
  const [kind, setKind] = useState<"call" | "put">("call"), [s, setS] = useState(100), [k, setK] = useState(100), [t, setT] = useState(30), [r, setR] = useState(6), [v, setV] = useState(20);
  const g = blackScholes(kind, s || 1, k || 1, Math.max(t, 0) / 365, r / 100, v / 100);
  return (
    <Tool title="Option price and Greeks (Black-Scholes)" sub="Theoretical values for a European option on a made-up underlying.">
      <div className="grid gap-3 sm:grid-cols-3"><Field label="Type"><Select value={kind} onChange={(e) => setKind(e.target.value as "call" | "put")}><option value="call">Call</option><option value="put">Put</option></Select></Field><Num label="Spot" value={s} onChange={setS} min={1} /><Num label="Strike" value={k} onChange={setK} min={1} /><Num label="Days to expiry" value={t} onChange={setT} min={0} /><Num label="Interest rate (%)" value={r} onChange={setR} step={0.25} /><Num label="Volatility (%)" value={v} onChange={setV} min={1} /></div>
      <div className="mt-3 grid gap-3 sm:grid-cols-5"><Out label="Theoretical price" value={num(g.price, 2)} /><Out label="Delta" value={num(g.delta, 3)} /><Out label="Gamma" value={num(g.gamma, 4)} /><Out label="Vega (per 1% vol)" value={num(g.vega, 3)} /><Out label="Theta (per day)" value={num(g.theta, 3)} /></div>
      <FormulaBox formula="C = S·N(d₁) − K·e^(−rT)·N(d₂);  d₁ = [ln(S/K) + (r + σ²/2)T] / (σ√T);  d₂ = d₁ − σ√T;  delta = N(d₁) (call)" assumptions={["European exercise, no dividends, constant volatility and rate, no jumps.", "Real option prices differ (volatility smile, liquidity, spreads).", "Theta is shown per calendar day (annual theta / 365)."]} />
    </Tool>
  );
}

// ------------------------------------------------------------------------------------------------ quant
export function StrategyComparison() {
  const [seed, setSeed] = useState(31), [cost, setCost] = useState(10), [drift, setDrift] = useState(5);
  const closes = useMemo(() => fictionalBars(400, seed, 100, drift / 10000, 0.013).map((b) => b.c), [seed, drift]);
  const keys = Object.keys(STRATEGIES) as StrategyKey[];
  const runs = keys.map((k) => ({ k, ...runStrategy(k, closes, cost || 0) }));
  const colors = [C.muted, C.up, C.amber, C.violet];
  return (
    <Tool title="Strategy comparison on fictional data" sub="Four simple rules on the same random price path. Signals use the previous bar (no look-ahead) and costs are charged on every position change.">
      <div className="grid gap-3 sm:grid-cols-3"><Field label="Fictional path"><Select value={seed} onChange={(e) => setSeed(Number(e.target.value))}>{[31, 5, 12, 77, 90].map((s) => <option key={s} value={s}>Path {s}</option>)}</Select></Field><Num label="Cost per position change (bps)" value={cost} onChange={setCost} min={0} /><Num label="Underlying drift (bps per bar)" value={drift} onChange={setDrift} hint="Changes the path's trend" /></div>
      <div className="mt-3"><LineSvg label="Equity curves" series={runs.map((r, i) => ({ values: r.equity, color: colors[i] }))} /></div>
      <div className="mt-1 flex flex-wrap gap-3 text-[11px] text-muted">{runs.map((r, i) => <span key={r.k} className="flex items-center gap-1.5"><i className="inline-block h-0.5 w-3" style={{ background: colors[i] }} />{STRATEGIES[r.k].label}</span>)}</div>
      <div className="mt-3 overflow-x-auto"><table className="w-full text-xs"><thead><tr className="text-left text-muted"><th className="py-1">Strategy</th><th className="text-right">Total return</th><th className="text-right">Volatility (ann.)</th><th className="text-right">Sharpe*</th><th className="text-right">Max drawdown</th><th className="text-right">Position changes</th></tr></thead>
        <tbody>{runs.map((r) => { const s = stats(r.equity); return <tr key={r.k} className="border-t border-line"><td className="py-1.5"><b>{STRATEGIES[r.k].label}</b><span className="block text-muted">{STRATEGIES[r.k].text}</span></td><td className={`num text-right ${s.total >= 0 ? "text-up" : "text-down"}`}>{pct(s.total, 1)}</td><td className="num text-right">{pct(s.vol, 1)}</td><td className="num text-right">{s.sharpe == null ? "n/a" : num(s.sharpe, 2)}</td><td className="num text-right text-down">{pct(s.maxDD, 1)}</td><td className="num text-right">{r.trades}</td></tr>; })}</tbody></table></div>
      <FormulaBox formula="Bar return = position(t−1) × (P_t/P_(t−1) − 1) − cost if the position changed.  Sharpe* = mean/stdev of bar returns × √252 (risk-free rate 0)" assumptions={["Data is a seeded random walk: any 'edge' seen here is luck, because the random path has no real pattern.", "One path proves nothing; change the path and watch the ranking change.", "No taxes, financing, slippage beyond the cost input, or position sizing.", "Past simulated results are not predictive."]} />
    </Tool>
  );
}
