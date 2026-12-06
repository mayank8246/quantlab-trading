/** Practice-lab engine: a fully client-side, fictional-money simulation. Never connected to a broker or any real market. */
import { fictionalBars, maxDrawdown, stats } from "./calculators";

export const START_CASH = 1_000_000; // fictional rupees
export const COST_BPS = 10; // charged on every simulated fill

export type Scenario = { id: string; label: string; text: string; seed: number; drift: number; vol: number; bars: number };
export const SCENARIOS: Scenario[] = [
  { id: "steady", label: "Steady climb", text: "A calm, gently rising market. Tempting to over-trade.", seed: 11, drift: 0.0009, vol: 0.008, bars: 160 },
  { id: "crash", label: "Sharp fall then rebound", text: "Prices drop hard, then recover part-way. Tests risk control.", seed: 23, drift: -0.0012, vol: 0.02, bars: 160 },
  { id: "range", label: "Choppy range", text: "No clear direction. Trend-chasing tends to bleed in costs.", seed: 37, drift: 0, vol: 0.011, bars: 160 },
  { id: "bull_bear", label: "Boom and bust", text: "A strong run-up that later reverses.", seed: 52, drift: 0.0002, vol: 0.016, bars: 160 },
];
export const ASSETS = ["ALPHA", "BETA", "GAMMA"] as const;
export type Asset = (typeof ASSETS)[number];

/** Three fictional assets per scenario; BETA is a calmer asset, GAMMA a more volatile one. */
export function scenarioPrices(s: Scenario): Record<Asset, number[]> {
  const make = (k: number, vm: number, dm: number) => {
    const b = fictionalBars(s.bars, s.seed * 10 + k, 100, s.drift * dm, s.vol * vm).map((x) => x.c);
    if (s.id === "crash") { // impose a regime: first 60% falling, rest recovering (scaled), keeps the same random texture
      return b.map((v, i) => v * (i < 0.6 * s.bars ? 1 - 0.0016 * i : 1 - 0.0016 * 0.6 * s.bars + 0.0011 * (i - 0.6 * s.bars)));
    }
    if (s.id === "bull_bear") return b.map((v, i) => v * (i < 0.55 * s.bars ? 1 + 0.003 * i : 1 + 0.003 * 0.55 * s.bars - 0.0045 * (i - 0.55 * s.bars)));
    return b;
  };
  return { ALPHA: make(1, 1, 1), BETA: make(2, 0.6, 0.7), GAMMA: make(3, 1.5, 1.2) };
}

export type Portfolio = { cash: number; qty: Record<Asset, number>; trades: number; fees: number };
export const newPortfolio = (): Portfolio => ({ cash: START_CASH, qty: { ALPHA: 0, BETA: 0, GAMMA: 0 }, trades: 0, fees: 0 });
export const value = (p: Portfolio, px: Record<Asset, number>) => p.cash + ASSETS.reduce((t, a) => t + p.qty[a] * px[a], 0);

export type TradeResult = { ok: true; p: Portfolio } | { ok: false; error: string };
/** Buy or sell whole units at the current close plus a cost. No leverage (cash cannot go negative) and no short selling. */
export function trade(p: Portfolio, asset: Asset, side: "buy" | "sell", units: number, price: number): TradeResult {
  if (!Number.isInteger(units) || units <= 0) return { ok: false, error: "Enter a whole number of units greater than zero." };
  const gross = units * price, fee = (gross * COST_BPS) / 1e4;
  if (side === "buy") {
    if (gross + fee > p.cash + 1e-9) return { ok: false, error: "Not enough virtual cash (no leverage in the lab)." };
    return { ok: true, p: { ...p, cash: p.cash - gross - fee, qty: { ...p.qty, [asset]: p.qty[asset] + units }, trades: p.trades + 1, fees: p.fees + fee } };
  }
  if (units > p.qty[asset]) return { ok: false, error: "You cannot sell more than you hold (no short selling in the lab)." };
  return { ok: true, p: { ...p, cash: p.cash + gross - fee, qty: { ...p.qty, [asset]: p.qty[asset] - units }, trades: p.trades + 1, fees: p.fees + fee } };
}

export type Challenge = { id: string; title: string; text: string; check: (c: { equity: number[]; benchmark: number[]; trades: number }) => { pass: boolean; detail: string } };
export const CHALLENGES: Challenge[] = [
  { id: "beat", title: "Beat equal-weight buy & hold", text: "Finish with a higher value than putting equal amounts into all three assets on day one and doing nothing (the benchmark pays the same cost).",
    check: ({ equity, benchmark }) => { const a = equity[equity.length - 1], b = benchmark[benchmark.length - 1]; return { pass: a > b, detail: `You: ${(a / START_CASH - 1) * 100 >= 0 ? "+" : ""}${((a / START_CASH - 1) * 100).toFixed(1)}%, benchmark: ${((b / START_CASH - 1) * 100).toFixed(1)}%` }; } },
  { id: "dd", title: "Keep the maximum drawdown under 10%", text: "At no point may your value fall more than 10% below its previous peak.",
    check: ({ equity }) => { const d = maxDrawdown(equity); return { pass: d > -0.1, detail: `Max drawdown ${(d * 100).toFixed(1)}%` }; } },
  { id: "calm", title: "Finish positive with at most 8 trades", text: "Fewer trades means fewer costs and fewer chances for emotion to take over.",
    check: ({ equity, trades }) => { const r = equity[equity.length - 1] / START_CASH - 1; return { pass: r > 0 && trades <= 8, detail: `Return ${(r * 100).toFixed(1)}% with ${trades} trades` }; } },
];

export function benchmarkCurve(prices: Record<Asset, number[]>): number[] {
  const n = prices.ALPHA.length, per = START_CASH / ASSETS.length;
  const units = ASSETS.map((a) => (per * (1 - COST_BPS / 1e4)) / prices[a][0]);
  return Array.from({ length: n }, (_, i) => ASSETS.reduce((t, a, k) => t + units[k] * prices[a][i], 0));
}
export { stats };
