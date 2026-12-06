import { describe, expect, it } from "vitest";
import { blackScholes, bollinger, breakevens, cagr, compound, diversification, fictionalBars, macd, payoffAt, portfolioVol, realReturn, riskReward, rsi, runStrategy, sip, sma, stats } from "@/lib/calculators";
import { ASSETS, CHALLENGES, START_CASH, benchmarkCurve, newPortfolio, scenarioPrices, SCENARIOS, trade, value } from "@/lib/practice";

describe("calculators", () => {
  it("compound growth matches closed form with and without contributions", () => {
    expect(compound(1000, 0.1, 2).value.final).toBeCloseTo(1210, 6);
    expect(compound(0, 0.1, 2, 100).value.final).toBeCloseTo(100 * 1.1 + 100, 6); // FV of end-of-year contributions
    expect(compound(1000, 0.1, 2).formula).toContain("FV");
    expect(compound(1000, 0.1, 2).assumptions.length).toBeGreaterThan(0);
  });
  it("sip, cagr and real return", () => {
    expect(sip(100, 0, 1).value.final).toBe(1200);
    expect(cagr(100, 200, 1).value).toBeCloseTo(1, 9);
    expect(cagr(0, 200, 1).value).toBeNull();
    expect(realReturn(0.1, 0.1).value).toBeCloseTo(0, 12);
  });
  it("risk/reward: ratio, break-even win rate, size, expectancy", () => {
    const r = riskReward(100, 95, 115, 100000, 0.01, 0.5).value;
    expect(r.ratio).toBe(3);
    expect(r.breakevenWinRate).toBeCloseTo(0.25, 9);
    expect(r.capitalAtRisk).toBe(1000);
    expect(r.positionSize).toBe(200);
    expect(r.expectancyPerTrade).toBeCloseTo(0.5 * 3 - 0.5, 9);
    expect(riskReward(100, 100, 110, 1000, 0.01).value.ratio).toBeNull(); // zero risk is undefined, not Infinity
  });
  it("diversification follows the closed form and never exceeds single-asset vol", () => {
    const d = diversification(4, 0.2, 0.25).value.equalWeightVol;
    expect(d).toBeCloseTo(0.2 * Math.sqrt(1 / 4 + (3 / 4) * 0.25), 9);
    expect(portfolioVol([1], [0.2], 0.5)).toBeCloseTo(0.2, 12);
    expect(diversification(10, 0.2, 1).value.equalWeightVol).toBeCloseTo(0.2, 9); // perfect correlation: no benefit
  });
  it("option payoffs and break-evens", () => {
    const call = [{ kind: "call" as const, side: 1 as const, strike: 100, premium: 5, qty: 1 }];
    expect(payoffAt(call, 90)).toBe(-5);
    expect(payoffAt(call, 120)).toBe(15);
    expect(breakevens(call, 60, 140)[0]).toBeCloseTo(105, 1);
    const short = [{ ...call[0], side: -1 as const }];
    expect(payoffAt(short, 200)).toBe(-95); // loss grows without bound
  });
  it("Black-Scholes satisfies put-call parity and sane deltas", () => {
    const c = blackScholes("call", 100, 100, 0.5, 0.05, 0.2), p = blackScholes("put", 100, 100, 0.5, 0.05, 0.2);
    expect(c.price - p.price).toBeCloseTo(100 - 100 * Math.exp(-0.05 * 0.5), 3);
    expect(c.delta).toBeGreaterThan(0.5); expect(p.delta).toBeLessThan(0);
    expect(c.delta - p.delta).toBeCloseTo(1, 6);
  });
  it("indicators: SMA window, RSI bounds, MACD histogram, Bollinger ordering", () => {
    expect(sma([1, 2, 3, 4], 2)).toEqual([null, 1.5, 2.5, 3.5]);
    const c = fictionalBars(150, 5).map((b) => b.c);
    expect(rsi(c).filter((v) => v != null).every((v) => v! >= 0 && v! <= 100)).toBe(true);
    expect(rsi(Array.from({ length: 30 }, (_, i) => i))[29]).toBe(100); // only gains
    const m = macd(c); expect(m.line.length).toBe(c.length);
    const b = bollinger(c, 20, 2); const i = 100;
    expect(b.upper[i]! > b.mid[i]! && b.mid[i]! > b.lower[i]!).toBe(true);
  });
  it("fictional data is deterministic and OHLC-valid", () => {
    const a = fictionalBars(50, 9), b = fictionalBars(50, 9);
    expect(a).toEqual(b);
    expect(a.every((x) => x.h >= Math.max(x.o, x.c) && x.l <= Math.min(x.o, x.c))).toBe(true);
  });
  it("strategy runner: no look-ahead (first bar flat) and costs reduce results", () => {
    const c = fictionalBars(300, 31).map((b) => b.c);
    const free = runStrategy("sma_cross", c, 0), costly = runStrategy("sma_cross", c, 50);
    expect(free.equity[0]).toBe(1);
    expect(costly.equity[299]).toBeLessThanOrEqual(free.equity[299]);
    const bh = runStrategy("buy_hold", c, 0).equity;
    expect(free.equity[1]).toBe(1); // SMA(50) is undefined on bar 0, so no position can be held into bar 1 (signals use the previous bar)
    expect(stats(bh).maxDD).toBeLessThanOrEqual(0);
  });
});

describe("practice lab engine", () => {
  const px = { ALPHA: 100, BETA: 50, GAMMA: 10 };
  it("starts with fictional cash only", () => { expect(value(newPortfolio(), px)).toBe(START_CASH); });
  it("buy charges cost; value drops by exactly the fee", () => {
    const r = trade(newPortfolio(), "ALPHA", "buy", 100, 100);
    expect(r.ok).toBe(true);
    if (r.ok) { expect(r.p.fees).toBeCloseTo(10, 9); expect(value(r.p, px)).toBeCloseTo(START_CASH - 10, 6); }
  });
  it("rejects leverage, shorting and bad quantities", () => {
    expect(trade(newPortfolio(), "ALPHA", "buy", 100000, 100).ok).toBe(false);
    expect(trade(newPortfolio(), "ALPHA", "sell", 1, 100).ok).toBe(false);
    expect(trade(newPortfolio(), "ALPHA", "buy", 1.5, 100).ok).toBe(false);
    expect(trade(newPortfolio(), "ALPHA", "buy", 0, 100).ok).toBe(false);
  });
  it("scenarios are deterministic with positive prices; benchmark starts near start cash", () => {
    for (const s of SCENARIOS) {
      const a = scenarioPrices(s), b = scenarioPrices(s);
      expect(a).toEqual(b);
      for (const k of ASSETS) expect(a[k].every((v) => v > 0)).toBe(true);
      expect(benchmarkCurve(a)[0]).toBeLessThan(START_CASH);
    }
  });
  it("challenges evaluate", () => {
    const flat = Array(10).fill(START_CASH);
    const r = CHALLENGES.find((c) => c.id === "dd")!.check({ equity: flat, benchmark: flat, trades: 0 });
    expect(r.pass).toBe(true);
    expect(CHALLENGES.find((c) => c.id === "beat")!.check({ equity: flat, benchmark: flat, trades: 0 }).pass).toBe(false);
  });
});
