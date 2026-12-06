/**
 * Pure educational calculators and demo-data generators for QUANTLAB Academy.
 * Every function documents its formula; the UI shows the same formula and assumptions next to the result.
 * All generated prices are FICTIONAL (seeded random walks), never real market data.
 */

export type Calc<T> = { value: T; formula: string; assumptions: string[] };

/** Deterministic PRNG (mulberry32) so demos are reproducible. */
export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gauss(r: () => number) {
  const u = Math.max(r(), 1e-12), v = r();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

export type Bar = { i: number; o: number; h: number; l: number; c: number; v: number };

/** Fictional OHLCV bars from a geometric random walk. drift and vol are per-bar. */
export function fictionalBars(n: number, seed = 1, start = 100, drift = 0.0004, vol = 0.012): Bar[] {
  const r = rng(seed);
  const out: Bar[] = [];
  let p = start;
  for (let i = 0; i < n; i++) {
    const o = p;
    const c = o * Math.exp(drift - 0.5 * vol * vol + vol * gauss(r));
    const h = Math.max(o, c) * (1 + Math.abs(gauss(r)) * vol * 0.4);
    const l = Math.min(o, c) * (1 - Math.abs(gauss(r)) * vol * 0.4);
    out.push({ i, o, h, l, c, v: Math.round(1e5 * (0.6 + r() + Math.abs(c / o - 1) * 30)) });
    p = c;
  }
  return out;
}

// ---------------------------------------------------------------------------------------------------- indicators
export function sma(x: number[], n: number): (number | null)[] {
  return x.map((_, i) => (i + 1 < n ? null : x.slice(i + 1 - n, i + 1).reduce((a, b) => a + b, 0) / n));
}
export function ema(x: number[], n: number): (number | null)[] {
  const k = 2 / (n + 1);
  const out: (number | null)[] = [];
  let prev: number | null = null;
  x.forEach((v, i) => {
    if (i + 1 < n) { out.push(null); return; }
    prev = prev === null ? x.slice(0, n).reduce((a, b) => a + b, 0) / n : v * k + prev * (1 - k);
    out.push(prev);
  });
  return out;
}
/** Wilder RSI = 100 - 100 / (1 + avgGain / avgLoss), smoothed with Wilder's method. */
export function rsi(x: number[], n = 14): (number | null)[] {
  const out: (number | null)[] = x.map(() => null);
  if (x.length <= n) return out;
  let g = 0, l = 0;
  for (let i = 1; i <= n; i++) { const d = x[i] - x[i - 1]; g += Math.max(d, 0); l += Math.max(-d, 0); }
  g /= n; l /= n;
  out[n] = l === 0 ? 100 : 100 - 100 / (1 + g / l);
  for (let i = n + 1; i < x.length; i++) {
    const d = x[i] - x[i - 1];
    g = (g * (n - 1) + Math.max(d, 0)) / n;
    l = (l * (n - 1) + Math.max(-d, 0)) / n;
    out[i] = l === 0 ? 100 : 100 - 100 / (1 + g / l);
  }
  return out;
}
export function macd(x: number[], fast = 12, slow = 26, sig = 9) {
  const f = ema(x, fast), s = ema(x, slow);
  const line = x.map((_, i) => (f[i] != null && s[i] != null ? (f[i] as number) - (s[i] as number) : null));
  const valid = line.filter((v): v is number => v != null);
  const sg = ema(valid, sig);
  let k = 0;
  const signal = line.map((v) => (v == null ? null : sg[k++]));
  const hist = line.map((v, i) => (v != null && signal[i] != null ? v - (signal[i] as number) : null));
  return { line, signal, hist };
}
/** Bollinger bands: SMA(n) ± k · population standard deviation. */
export function bollinger(x: number[], n = 20, k = 2) {
  const mid = sma(x, n);
  const sd = x.map((_, i) => {
    if (i + 1 < n) return null;
    const w = x.slice(i + 1 - n, i + 1), m = mid[i] as number;
    return Math.sqrt(w.reduce((a, b) => a + (b - m) ** 2, 0) / n);
  });
  return { mid, upper: mid.map((m, i) => (m == null ? null : m + k * (sd[i] as number))), lower: mid.map((m, i) => (m == null ? null : m - k * (sd[i] as number))) };
}

// ---------------------------------------------------------------------------------------------------- calculators
/** Compound growth with optional regular contributions at the end of each year. FV = P(1+r)^t + C·((1+r)^t − 1)/r */
export function compound(principal: number, annualRate: number, years: number, yearlyContribution = 0): Calc<{ final: number; invested: number; gain: number; path: { year: number; value: number; invested: number }[] }> {
  const path = [];
  let v = principal;
  for (let y = 0; y <= years; y++) {
    if (y > 0) v = v * (1 + annualRate) + yearlyContribution;
    path.push({ year: y, value: v, invested: principal + yearlyContribution * y });
  }
  const invested = principal + yearlyContribution * years;
  return {
    value: { final: v, invested, gain: v - invested, path },
    formula: "FV = P·(1+r)^t + C·((1+r)^t − 1) / r   (P = start amount, r = annual rate, t = years, C = yearly contribution)",
    assumptions: ["The rate is constant every year; real returns vary and can be negative.", "Contributions are added at the end of each year.", "No taxes, fees or inflation are deducted."],
  };
}
/** Monthly SIP future value (annuity due): FV = P · [((1+i)^n − 1)/i] · (1+i), i = monthly rate. */
export function sip(monthly: number, annualRate: number, years: number): Calc<{ final: number; invested: number }> {
  const i = annualRate / 12, n = years * 12;
  const final = i === 0 ? monthly * n : monthly * (((1 + i) ** n - 1) / i) * (1 + i);
  return { value: { final, invested: monthly * n }, formula: "FV = P · [((1+i)^n − 1) / i] · (1+i),  i = r/12, n = months", assumptions: ["Constant annual return, compounded monthly.", "Instalments are made at the start of each month.", "Illustration only; not a forecast."] };
}
export function cagr(start: number, end: number, years: number): Calc<number | null> {
  return { value: start > 0 && years > 0 && end > 0 ? (end / start) ** (1 / years) - 1 : null, formula: "CAGR = (End / Start)^(1 / years) − 1", assumptions: ["Smooths a bumpy path into one constant yearly rate; it hides the volatility along the way."] };
}
/** Real return: (1 + nominal) / (1 + inflation) − 1 */
export function realReturn(nominal: number, inflation: number): Calc<number> {
  return { value: (1 + nominal) / (1 + inflation) - 1, formula: "Real return = (1 + nominal) / (1 + inflation) − 1", assumptions: ["Inflation is assumed constant over the period."] };
}
export type RR = { risk: number; reward: number; ratio: number | null; breakevenWinRate: number | null; positionSize: number | null; capitalAtRisk: number; expectancyPerTrade: number | null };
/** Risk/reward for a hypothetical long or short idea. Position size = capital·risk% / |entry − stop|. */
export function riskReward(entry: number, stop: number, target: number, capital: number, riskPct: number, winRate?: number): Calc<RR> {
  const risk = Math.abs(entry - stop), reward = Math.abs(target - entry);
  const atRisk = capital * riskPct;
  const ratio = risk > 0 ? reward / risk : null;
  const be = ratio === null ? null : 1 / (1 + ratio);
  const exp = ratio !== null && winRate !== undefined ? winRate * ratio - (1 - winRate) : null;
  return {
    value: { risk, reward, ratio, breakevenWinRate: be, positionSize: risk > 0 ? atRisk / risk : null, capitalAtRisk: atRisk, expectancyPerTrade: exp },
    formula: "R:R = |target − entry| / |entry − stop|;  break-even win rate = 1 / (1 + R:R);  size = capital × risk% / |entry − stop|;  expectancy (in R) = p·R:R − (1 − p)",
    assumptions: ["A hypothetical, simulated idea: not a recommendation.", "Assumes the stop fills exactly at the stop price; real gaps and slippage can make losses larger.", "Fees and taxes are ignored.", "The win rate is an assumption you supply, not a prediction."],
  };
}
export function maxDrawdown(x: number[]): number {
  let peak = -Infinity, dd = 0;
  for (const v of x) { peak = Math.max(peak, v); dd = Math.min(dd, v / peak - 1); }
  return dd;
}

// ---------------------------------------------------------------------------------------------------- diversification
/** Portfolio volatility σp = sqrt(wᵀ Σ w) with Σ built from individual vols and ONE common pairwise correlation ρ. */
export function portfolioVol(weights: number[], vols: number[], rho: number): number {
  let v = 0;
  for (let i = 0; i < weights.length; i++) for (let j = 0; j < weights.length; j++) v += weights[i] * weights[j] * vols[i] * vols[j] * (i === j ? 1 : rho);
  return Math.sqrt(Math.max(v, 0));
}
export function diversification(n: number, vol: number, rho: number): Calc<{ equalWeightVol: number; reduction: number }> {
  const w = Array(n).fill(1 / n), p = portfolioVol(w, Array(n).fill(vol), rho);
  return { value: { equalWeightVol: p, reduction: 1 - p / vol }, formula: "σp = √(Σi Σj wi·wj·σi·σj·ρij);  equal weights, same σ, common ρ:  σp = σ·√(1/n + (1 − 1/n)·ρ)", assumptions: ["All assets have the same volatility and the same pairwise correlation (a simplification).", "Correlations are not stable: they tend to rise in market stress.", "Diversification reduces but never removes risk (the ρ·σ² floor remains)."] };
}

// ---------------------------------------------------------------------------------------------------- derivatives (education only)
export type Leg = { kind: "call" | "put" | "stock"; side: 1 | -1; strike: number; premium: number; qty: number };
/** Expiry payoff of a set of option legs (per unit). Long call: max(S−K,0) − premium. */
export function payoffAt(legs: Leg[], s: number): number {
  return legs.reduce((tot, l) => {
    const intrinsic = l.kind === "call" ? Math.max(s - l.strike, 0) : l.kind === "put" ? Math.max(l.strike - s, 0) : s - l.strike;
    const prem = l.kind === "stock" ? 0 : l.premium;
    return tot + l.side * l.qty * (intrinsic - prem);
  }, 0);
}
export function payoffCurve(legs: Leg[], lo: number, hi: number, steps = 60) {
  return Array.from({ length: steps + 1 }, (_, i) => { const s = lo + ((hi - lo) * i) / steps; return { s, pnl: payoffAt(legs, s) }; });
}
export function breakevens(legs: Leg[], lo: number, hi: number): number[] {
  const c = payoffCurve(legs, lo, hi, 2000), out: number[] = [];
  for (let i = 1; i < c.length; i++) if ((c[i - 1].pnl < 0 && c[i].pnl >= 0) || (c[i - 1].pnl > 0 && c[i].pnl <= 0)) out.push(c[i].s);
  return out;
}
const N = (x: number) => { // Abramowitz-Stegun normal CDF
  const t = 1 / (1 + 0.2316419 * Math.abs(x)), d = 0.3989423 * Math.exp((-x * x) / 2);
  const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
  return x > 0 ? 1 - p : p;
};
const pdf = (x: number) => Math.exp((-x * x) / 2) / Math.sqrt(2 * Math.PI);
/** Black-Scholes price and Greeks for a European option (no dividends). */
export function blackScholes(kind: "call" | "put", s: number, k: number, t: number, r: number, sigma: number) {
  if (t <= 0 || sigma <= 0) { const iv = kind === "call" ? Math.max(s - k, 0) : Math.max(k - s, 0); return { price: iv, delta: kind === "call" ? +(s > k) : -(s < k), gamma: 0, vega: 0, theta: 0 }; }
  const d1 = (Math.log(s / k) + (r + 0.5 * sigma * sigma) * t) / (sigma * Math.sqrt(t)), d2 = d1 - sigma * Math.sqrt(t);
  const price = kind === "call" ? s * N(d1) - k * Math.exp(-r * t) * N(d2) : k * Math.exp(-r * t) * N(-d2) - s * N(-d1);
  const theta = (-(s * pdf(d1) * sigma) / (2 * Math.sqrt(t)) - (kind === "call" ? 1 : -1) * r * k * Math.exp(-r * t) * N(kind === "call" ? d2 : -d2)) / 365;
  return { price, delta: kind === "call" ? N(d1) : N(d1) - 1, gamma: pdf(d1) / (s * sigma * Math.sqrt(t)), vega: (s * pdf(d1) * Math.sqrt(t)) / 100, theta };
}

// ---------------------------------------------------------------------------------------------------- strategy comparison (fictional data)
export type StrategyKey = "buy_hold" | "sma_cross" | "mean_reversion" | "momentum";
export const STRATEGIES: Record<StrategyKey, { label: string; text: string }> = {
  buy_hold: { label: "Buy & hold", text: "Own the asset for the whole period." },
  sma_cross: { label: "Trend: 20/50 SMA cross", text: "Long while the 20-bar average is above the 50-bar average, otherwise cash." },
  mean_reversion: { label: "Mean reversion: RSI(14)", text: "Buy when RSI < 30, exit when RSI > 55, otherwise hold the position." },
  momentum: { label: "Momentum: 60-bar return", text: "Long while the trailing 60-bar return is positive, otherwise cash." },
};
/** Run a rule on close prices. The signal at bar i-1 is applied to bar i's return (no look-ahead). costBps per position change. */
export function runStrategy(key: StrategyKey, closes: number[], costBps = 10): { equity: number[]; trades: number } {
  const n = closes.length;
  const pos: number[] = Array(n).fill(0);
  if (key === "buy_hold") pos.fill(1);
  if (key === "sma_cross") { const a = sma(closes, 20), b = sma(closes, 50); for (let i = 0; i < n; i++) pos[i] = a[i] != null && b[i] != null && (a[i] as number) > (b[i] as number) ? 1 : 0; }
  if (key === "momentum") for (let i = 60; i < n; i++) pos[i] = closes[i] > closes[i - 60] ? 1 : 0;
  if (key === "mean_reversion") { const r = rsi(closes, 14); let cur = 0; for (let i = 0; i < n; i++) { const v = r[i]; if (v != null) { if (v < 30) cur = 1; else if (v > 55) cur = 0; } pos[i] = cur; } }
  const equity = [1];
  let trades = 0;
  for (let i = 1; i < n; i++) {
    const ret = closes[i] / closes[i - 1] - 1, held = pos[i - 1], prev = i > 1 ? pos[i - 2] : 0;
    const changed = held !== prev;
    if (changed) trades++;
    equity.push(equity[i - 1] * (1 + held * ret - (changed ? costBps / 1e4 : 0)));
  }
  return { equity, trades };
}
export function stats(equity: number[], periodsPerYear = 252) {
  const r = equity.slice(1).map((v, i) => v / equity[i] - 1);
  const m = r.reduce((a, b) => a + b, 0) / (r.length || 1);
  const sd = Math.sqrt(r.reduce((a, b) => a + (b - m) ** 2, 0) / Math.max(r.length - 1, 1));
  return { total: equity[equity.length - 1] / equity[0] - 1, vol: sd * Math.sqrt(periodsPerYear), sharpe: sd > 0 ? (m / sd) * Math.sqrt(periodsPerYear) : null, maxDD: maxDrawdown(equity) };
}

// ---------------------------------------------------------------------------------------------------- candle patterns
export type Pattern = { name: string; bias: string; text: string; bars: [number, number, number, number][] };
/** Hand-drawn teaching examples [open, high, low, close]. Fictional shapes: patterns are NOT reliable signals by themselves. */
export const PATTERNS: Pattern[] = [
  { name: "Doji", bias: "Indecision", text: "Open and close are almost equal: buyers and sellers balanced for that bar. On its own it predicts nothing.", bars: [[100, 104, 96, 100.2]] },
  { name: "Hammer", bias: "Possible rejection of lower prices", text: "Small body at the top and a long lower wick: sellers pushed down but buyers recovered. Context (a prior decline, volume) matters.", bars: [[100, 101, 92, 100.8]] },
  { name: "Shooting star", bias: "Possible rejection of higher prices", text: "Small body at the bottom with a long upper wick: buyers pushed up but sellers took control.", bars: [[100, 108, 99.5, 100.6]] },
  { name: "Bullish engulfing", bias: "Possible shift to buyers", text: "A large green body that covers the previous red body.", bars: [[102, 102.5, 99.5, 100], [99.5, 104.5, 99, 104]] },
  { name: "Bearish engulfing", bias: "Possible shift to sellers", text: "A large red body that covers the previous green body.", bars: [[100, 102.5, 99.5, 102], [102.5, 103, 98, 98.5]] },
  { name: "Marubozu", bias: "Strong one-sided bar", text: "A body with almost no wicks: one side dominated the whole bar.", bars: [[100, 105.2, 99.9, 105]] },
];
