// Captures README screenshots from the running stack: node e2e/screenshots.mjs
import { chromium } from "@playwright/test";
const email = `shots${Date.now()}@example.com`, password = "Shots-passw0rd-1";
const b = await chromium.launch({ channel: "chrome" });
const ctx = await b.newContext({ viewport: { width: 1360, height: 860 }, baseURL: "http://localhost:3000" });
const page = await ctx.newPage();
await ctx.request.post("/api/v1/auth/register", { data: { email, password, display_name: "Demo" } });
const api = (p, d) => ctx.request.post("/api/v1" + p, { data: d });
const ins = await (await ctx.request.get("/api/v1/instruments")).json();
await api("/strategies", { name: "SMA 20/50", type: "sma_crossover", parameters: { short_window: 20, long_window: 50 } });
const bt = await (await api("/backtests", { strategy_type: "sma_crossover", parameters: { short_window: 20, long_window: 50 }, instrument_id: ins[1].id, validation_mode: "out_of_sample" })).json();
await api("/portfolio/transactions", { instrument_id: ins[1].id, side: "buy", quantity: 20 });
await api("/portfolio/transactions", { instrument_id: ins[2].id, side: "buy", quantity: 50, executed_on: "2025-12-31" });
await api("/reports", { title: "SMA crossover study", hypothesis: "Trend persistence", backtest_ids: [bt.id] });
for (const [path, name, full] of [["/login", "login", false], ["/dashboard", "dashboard", true], ["/market-data", "market-data", true], ["/analytics", "analytics", true], ["/backtesting", "backtesting", true], ["/risk-analysis", "risk", true], ["/portfolio", "portfolio", true]]) {
  if (path === "/login") { await (await b.newContext({ viewport: { width: 1360, height: 860 } })).newPage().then(async (p) => { await p.goto("http://localhost:3000/login"); await p.screenshot({ path: `../docs/screenshots/${name}.png` }); }); continue; }
  await page.goto(path);
  if (path === "/backtesting") await page.getByRole("button", { name: bt.name }).first().click().catch(() => {});
  await page.waitForTimeout(1800);
  await page.screenshot({ path: `../docs/screenshots/${name}.png`, fullPage: full });
}
await b.close();
