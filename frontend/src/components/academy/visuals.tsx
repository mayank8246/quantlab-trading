"use client";
import * as React from "react";
import { BarsSvg, C, CandleSvg, Frame, LineSvg } from "./svg";
import { PATTERNS, blackScholes, bollinger, compound, diversification, fictionalBars, macd, payoffCurve, rng, rsi, runStrategy, sma, maxDrawdown } from "@/lib/calculators";

const bars = (n = 60, seed = 7, drift = 0.0008) => fictionalBars(n, seed, 100, drift, 0.014);
const closes = (b: { c: number }[]) => b.map((x) => x.c);

function Candles() {
  const b = bars(36, 3);
  return <Frame title="Anatomy of candlesticks" caption="Each candle = one period: body from open to close (green = close above open), thin wicks to the high and low."><CandleSvg bars={b} label="Fictional candlestick chart" /></Frame>;
}
function CandlePatterns() {
  return (
    <Frame title="Common single and two-candle shapes" caption="Teaching sketches only. Patterns are not reliable signals on their own: always ask about context, trend and costs.">
      <div className="grid gap-3 sm:grid-cols-3">{PATTERNS.map((p) => (
        <div key={p.name} className="rounded-md border border-line p-2"><CandleSvg bars={p.bars.map(([o, h, l, c]) => ({ o, h, l, c }))} height={90} label={p.name} /><p className="text-xs font-medium">{p.name}</p><p className="text-[11px] text-muted">{p.bias}</p></div>
      ))}</div>
    </Frame>
  );
}
function Sma() {
  const c = closes(bars(120, 11));
  return <Frame title="Price and moving averages" legend={[{ label: "Price", color: C.muted }, { label: "SMA 10", color: C.up }, { label: "SMA 30", color: C.amber }]} caption="Moving averages lag price by design: they smooth noise but react late."><LineSvg label="Price with moving averages" series={[{ values: c, color: C.muted, width: 1 }, { values: sma(c, 10), color: C.up }, { values: sma(c, 30), color: C.amber }]} /></Frame>;
}
function Trend() {
  const b = bars(80, 21, 0.004), c = closes(b);
  const n = c.length, mx = (n - 1) / 2, my = c.reduce((a, v) => a + v, 0) / n;
  const slope = c.reduce((a, v, i) => a + (i - mx) * (v - my), 0) / c.reduce((a, _, i) => a + (i - mx) ** 2, 0);
  return <Frame title="An uptrend and its fitted trend line" legend={[{ label: "Price", color: C.muted }, { label: "Linear trend", color: C.up }]} caption="A trend is a tendency, not a promise: it can end at any time."><LineSvg label="Uptrend with trend line" series={[{ values: c, color: C.muted, width: 1.2 }, { values: c.map((_, i) => my + slope * (i - mx)), color: C.up, dash: true }]} /></Frame>;
}
function Boll() {
  const c = closes(bars(120, 5)), bb = bollinger(c, 20, 2);
  return <Frame title="Bollinger Bands (20, 2)" legend={[{ label: "Price", color: C.muted }, { label: "Middle (SMA 20)", color: C.info }, { label: "Bands ±2σ", color: C.violet }]} caption="Bands widen when volatility rises. Touching a band is not by itself a buy or sell signal."><LineSvg label="Bollinger bands" series={[{ values: c, color: C.muted, width: 1 }, { values: bb.mid, color: C.info }, { values: bb.upper, color: C.violet, dash: true }, { values: bb.lower, color: C.violet, dash: true }]} /></Frame>;
}
function Rsi() {
  const c = closes(bars(120, 9)), r = rsi(c, 14);
  return <Frame title="Price and RSI(14)" caption="RSI measures the balance of recent gains and losses on a 0–100 scale. 70/30 are conventions, not guarantees: strong trends can stay 'overbought' for long."><LineSvg height={110} label="Price" series={[{ values: c, color: C.muted }]} /><LineSvg height={90} label="RSI" series={[{ values: r, color: C.amber }]} hlines={[{ v: 70, color: C.down, label: "70" }, { v: 30, color: C.up, label: "30" }]} /></Frame>;
}
function Macd() {
  const c = closes(bars(140, 13)), m = macd(c);
  return <Frame title="MACD (12, 26, 9)" legend={[{ label: "MACD line", color: C.info }, { label: "Signal", color: C.amber }]} caption="MACD = EMA(12) − EMA(26); signal = EMA(9) of MACD; bars show the gap between them."><LineSvg height={110} label="MACD and signal" series={[{ values: m.line, color: C.info }, { values: m.signal, color: C.amber }]} /><BarsSvg label="MACD histogram" values={m.hist.map((v) => v ?? 0)} color={C.up} /></Frame>;
}
function SupRes() {
  const b = bars(70, 17, 0), hi = Math.max(...b.map((x) => x.h)), lo = Math.min(...b.map((x) => x.l));
  return <Frame title="Support and resistance zones" caption="Levels where price paused or reversed before. They are areas, not exact lines, and they can fail."><CandleSvg bars={b} hlines={[{ v: hi, color: C.down, label: "resistance" }, { v: lo, color: C.up, label: "support" }]} label="Support and resistance" /></Frame>;
}
function Volume() {
  const b = bars(50, 4);
  return <Frame title="Price with volume" caption="Volume = how many shares changed hands. Big moves on higher volume are generally considered more significant."><CandleSvg height={150} bars={b} label="Price" /><BarsSvg label="Volume" values={b.map((x) => x.v)} /></Frame>;
}
function Equity() {
  const c = closes(bars(300, 31, 0.0005)), a = runStrategy("buy_hold", c).equity, s = runStrategy("sma_cross", c).equity;
  return <Frame title="Equity curves (growth of 1)" legend={[{ label: "Buy & hold", color: C.muted }, { label: "20/50 SMA rule, with costs", color: C.up }]} caption="A backtest equity curve is a simulation on past data; it is not a forecast and ignores many real-world frictions."><LineSvg label="Equity curves" series={[{ values: a, color: C.muted }, { values: s, color: C.up }]} /></Frame>;
}
function Drawdown() {
  const e = runStrategy("buy_hold", closes(bars(260, 8, 0.0003))).equity;
  const dd = e.map((v, i) => v / Math.max(...e.slice(0, i + 1)) - 1);
  return <Frame title="Equity and drawdown" caption={`Drawdown = fall from the previous peak. Maximum drawdown in this fictional path: ${(maxDrawdown(e) * 100).toFixed(1)}%. A 50% loss needs a 100% gain to recover.`}><LineSvg height={120} label="Equity" series={[{ values: e, color: C.up }]} /><LineSvg height={80} label="Drawdown" series={[{ values: dd, color: C.down }]} /></Frame>;
}
function Compound() {
  const a = compound(100000, 0.06, 30).value.path, b = compound(100000, 0.10, 30).value.path;
  return <Frame title="Compounding: ₹1,00,000 for 30 years (fictional rates)" legend={[{ label: "6% a year", color: C.info }, { label: "10% a year", color: C.up }]} caption="Growth is exponential: time matters more than it feels. Real returns are uneven and never guaranteed."><LineSvg label="Compound growth" series={[{ values: a.map((p) => p.value), color: C.info }, { values: b.map((p) => p.value), color: C.up }]} /></Frame>;
}
function Diversif() {
  const ns = [1, 2, 3, 5, 8, 12, 20, 30];
  const high = ns.map((n) => diversification(n, 0.25, 0.5).value.equalWeightVol * 100), low = ns.map((n) => diversification(n, 0.25, 0.1).value.equalWeightVol * 100);
  return <Frame title="Portfolio volatility vs number of assets (each asset 25% vol)" legend={[{ label: "correlation 0.5", color: C.amber }, { label: "correlation 0.1", color: C.up }]} caption="Adding assets lowers risk, with diminishing returns. The floor depends on correlation, and correlations rise in crises."><LineSvg label="Volatility falls with more assets" series={[{ values: high, color: C.amber }, { values: low, color: C.up }]} /></Frame>;
}
function Correlation() {
  const r = rng(5), a: number[] = [], hi: number[] = [], lo: number[] = [];
  let x = 100, y = 100, z = 100;
  for (let i = 0; i < 80; i++) { const s = (r() - 0.5) * 3, e1 = (r() - 0.5), e2 = (r() - 0.5) * 3; x += s; y += s + e1 * 0.6; z += e2; a.push(x); hi.push(y); lo.push(z); }
  return <Frame title="Correlated vs uncorrelated assets" legend={[{ label: "Asset A", color: C.muted }, { label: "Moves with A (high correlation)", color: C.up }, { label: "Independent (low correlation)", color: C.amber }]} caption="Correlation measures how similarly two series move (−1 to +1). It describes the past and is not stable."><LineSvg label="Correlation" series={[{ values: a, color: C.muted }, { values: hi, color: C.up }, { values: lo, color: C.amber }]} /></Frame>;
}
function NormalDist() {
  const pts = Array.from({ length: 121 }, (_, i) => { const z = -4 + (8 * i) / 120; return Math.exp((-z * z) / 2); });
  const cut = Math.round(((-1.645 + 4) / 8) * 120);
  return (
    <Frame title="Return distribution and 95% Value-at-Risk" caption="VaR(95%) is the loss level that, under the model, is exceeded on about 1 day in 20. It says nothing about HOW bad the worst days can be (see Expected Shortfall); real returns have fatter tails than this bell curve.">
      <LineSvg label="Normal distribution" series={[{ values: pts, color: C.info }, { values: pts.map((v, i) => (i <= cut ? v : null)), color: C.down, width: 3 }]} hlines={[]} />
    </Frame>
  );
}
function PayoffCall() {
  const legs = [{ kind: "call" as const, side: 1 as const, strike: 100, premium: 5, qty: 1 }], d = payoffCurve(legs, 80, 130);
  return <Frame title="Long call at expiry (strike 100, premium 5, per unit)" caption="Maximum loss is the premium paid; profit starts above strike + premium (break-even 105). Options can expire worthless: that is the main risk of buying them." ><LineSvg label="Call option payoff" series={[{ values: d.map((p) => p.pnl), color: C.up }]} hlines={[{ v: 0, color: C.muted, label: "0" }]} /></Frame>;
}
function PayoffFuture() {
  const d = Array.from({ length: 51 }, (_, i) => 80 + i - 100);
  return <Frame title="Long futures position (entry 100, per unit)" caption="Futures gain or lose linearly with price, in both directions, and are marked to market daily. Leverage magnifies both gains and losses beyond the margin posted." ><LineSvg label="Futures payoff" series={[{ values: d, color: C.up }]} hlines={[{ v: 0, color: C.muted, label: "0" }]} /></Frame>;
}
function Greeks() {
  const s = Array.from({ length: 51 }, (_, i) => 70 + i), d = s.map((x) => blackScholes("call", x, 100, 0.25, 0.06, 0.2));
  return <Frame title="Call delta and gamma vs spot (strike 100, 3 months, vol 20%, r 6%)" legend={[{ label: "Delta (0 to 1)", color: C.up }, { label: "Gamma ×10", color: C.amber }]} caption="Delta ≈ sensitivity of option price to the underlying; gamma ≈ how fast delta changes. Black-Scholes assumes constant volatility and no jumps."><LineSvg label="Delta and gamma" series={[{ values: d.map((v) => v.delta), color: C.up }, { values: d.map((v) => v.gamma * 10), color: C.amber }]} /></Frame>;
}
function OrderBook() {
  const bids = [[99.9, 400], [99.85, 650], [99.8, 900], [99.75, 1300], [99.7, 800]], asks = [[100.0, 350], [100.05, 500], [100.1, 780], [100.15, 1100], [100.2, 650]];
  const row = (p: number, q: number, c: string) => <tr key={p}><td className={`num ${c}`}>{p.toFixed(2)}</td><td className="num text-right">{q}</td></tr>;
  return (
    <Frame title="A (fictional) order book" caption="Bids are buyers' limit orders, asks are sellers'. The gap between best bid and best ask is the spread: a cost you pay when you trade.">
      <div className="grid grid-cols-2 gap-4 text-xs"><table aria-label="Bids"><thead><tr className="text-muted"><th className="text-left">Bid</th><th className="text-right">Qty</th></tr></thead><tbody>{bids.map(([p, q]) => row(p, q, "text-up"))}</tbody></table>
        <table aria-label="Asks"><thead><tr className="text-muted"><th className="text-left">Ask</th><th className="text-right">Qty</th></tr></thead><tbody>{asks.map(([p, q]) => row(p, q, "text-down"))}</tbody></table></div>
      <p className="mt-2 text-xs">Spread: <b>0.10</b> (best ask 100.00 − best bid 99.90)</p>
    </Frame>
  );
}
function WalkForward() {
  const blocks = [["Train", 0, 40], ["Test", 40, 55], ["Train", 15, 55], ["Test", 55, 70], ["Train", 30, 70], ["Test", 70, 85], ["Train", 45, 85], ["Test", 85, 100]] as const;
  return (
    <Frame title="Walk-forward validation" caption="Fit on a training window, evaluate on the NEXT unseen window, then roll forward. Only the test windows estimate out-of-sample behaviour.">
      <svg viewBox="0 0 640 150" role="img" aria-label="Walk-forward windows" className="h-auto w-full">{blocks.map(([k, a, b], i) => <rect key={i} x={20 + a * 6} y={8 + Math.floor(i / 2) * 34} width={(b - a) * 6} height="24" rx="3" fill={k === "Train" ? C.info : C.up} opacity="0.85" />)}
        {blocks.map(([k, a, b], i) => <text key={`t${i}`} x={20 + a * 6 + 6} y={24 + Math.floor(i / 2) * 34} fontSize="11" fill="#04140c">{k}</text>)}</svg>
    </Frame>
  );
}


const MAP: Record<string, React.ComponentType> = {
  candles: Candles, candle_patterns: CandlePatterns, sma: Sma, trend: Trend, bollinger: Boll, rsi: Rsi, macd: Macd, support_resistance: SupRes, volume: Volume,
  equity_curve: Equity, drawdown: Drawdown, compound: Compound, diversification: Diversif, correlation: Correlation, normal_dist: NormalDist,
  payoff_call: PayoffCall, payoff_future: PayoffFuture, greeks: Greeks, orderbook: OrderBook, walk_forward: WalkForward,
};

export function LessonVisual({ name }: { name: string | null }) {
  const V = name ? MAP[name] : undefined;
  if (!V) return null;
  return <V />;
}
