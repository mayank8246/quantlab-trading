import { expect, test, type Page } from "@playwright/test";

const email = `e2e${Date.now()}@example.com`;
const password = "E2e-passw0rd-ok";

// Fresh browser context per test: authenticate through the API so the session cookie lands in this context.
async function authed(page: Page) {
  const r = await page.request.post("/api/v1/auth/login", { data: { email, password } });
  expect(r.ok()).toBeTruthy();
}

test.describe.serial("QUANTLAB user journeys", () => {
  test("1. unauthenticated users are sent to login", async ({ page }) => {
    await page.goto("/portfolio");
    await expect(page).toHaveURL(/login\?next=%2Fportfolio/);
  });

  test("2. register shows validation, then creates the account", async ({ page }) => {
    await page.goto("/register");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill("short");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByText("At least 10 characters")).toBeVisible();
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/dashboard/);
    await expect(page.getByText(/simulated demo data/i)).toBeVisible();
  });

  test("3. market data: instruments, candlestick chart, provenance label", async ({ page }) => {
    await authed(page);
    await page.goto("/market-data");
    await expect(page.getByRole("img", { name: /candlestick/i })).toBeVisible();
    await expect(page.getByText(/not market quotes|simulated/i).first()).toBeVisible();
  });

  test("4. analytics shows statistics and correlation matrix", async ({ page }) => {
    await authed(page);
    await page.goto("/analytics");
    await expect(page.getByText("Annualised volatility").first()).toBeVisible();
    await expect(page.getByRole("table", { name: /correlation/i })).toBeVisible();
  });

  test("5. strategy lab: create a strategy", async ({ page }) => {
    await authed(page);
    await page.goto("/strategy-lab");
    await page.getByRole("button", { name: "Save strategy" }).click();
    await expect(page.getByText(/Saved “/)).toBeVisible();
  });

  test("6. backtesting: run and see results incl. out-of-sample", async ({ page }) => {
    await authed(page);
    await page.goto("/backtesting");
    await page.getByRole("button", { name: "Run backtest" }).click();
    await expect(page.getByText(/Backtest #\d+ completed/)).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "Out-of-sample" })).toBeVisible();
  });

  test("7. risk analysis renders metrics for the backtest", async ({ page }) => {
    await authed(page);
    await page.goto("/risk-analysis");
    await expect(page.getByText("Max drawdown").first()).toBeVisible();
    await expect(page.getByText(/not actual trading performance/i).first()).toBeVisible();
  });

  test("8. paper portfolio: confirm dialog then simulated buy", async ({ page }) => {
    await authed(page);
    await page.goto("/portfolio");
    await page.getByRole("button", { name: "Review order" }).click();
    await page.getByRole("button", { name: "Place simulated order" }).click();
    await expect(page.getByText("Simulated buy recorded")).toBeVisible();
  });

  test("9. report saved and exported, then sign out", async ({ page }) => {
    await authed(page);
    await page.goto("/reports");
    await page.getByLabel("Title").fill("E2E report");
    await page.getByRole("checkbox").first().check();
    await page.getByRole("button", { name: "Save report" }).click();
    await expect(page.getByText("Report saved")).toBeVisible();
    const [dl] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "PDF" }).first().click()]);
    expect(dl.suggestedFilename()).toMatch(/\.pdf$/);
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/login/);
  });
});

// ---------------------------------------------------------------------------------------------- Academy
const learner = `learner${Date.now()}@example.com`;
const adminEmail = "admin-e2e@example.com";

async function register(page: Page, e: string) {
  const r = await page.request.post("/api/v1/auth/register", { data: { email: e, password, display_name: "E2E" } });
  if (!r.ok()) { const l = await page.request.post("/api/v1/auth/login", { data: { email: e, password } }); expect(l.ok()).toBeTruthy(); }
}

test.describe.serial("QUANTLAB Academy journeys", () => {
  test("A1. dashboard, enrol, open a lesson, switch level and Hinglish, take quiz, complete, save", async ({ page }) => {
    await register(page, learner);
    await page.goto("/academy");
    await expect(page.getByRole("heading", { name: "QUANTLAB Academy" })).toBeVisible();
    await expect(page.getByText("Recommended next lesson")).toBeVisible();
    await page.getByRole("link", { name: "Continue" }).click();
    await expect(page).toHaveURL(/academy\/lessons\//);
    await expect(page.getByRole("heading", { name: /What is it\?/ })).toBeVisible();
    await page.getByRole("button", { name: "technical", exact: true }).click();
    await page.getByRole("button", { name: "Hinglish", exact: true }).click();
    await expect(page.getByRole("heading", { name: /Simple words \(Hinglish\)/ })).toBeVisible();
    // quiz: pick the first option everywhere, submit; server grades and reveals explanations
    const groups = page.locator("fieldset");
    const n = await groups.count();
    expect(n).toBeGreaterThan(0);
    for (let i = 0; i < n; i++) await groups.nth(i).getByRole("radio").first().check();
    await page.getByRole("button", { name: "Check answers" }).click();
    await expect(page.getByText(/Score:/)).toBeVisible();
    await page.getByRole("button", { name: "Mark complete" }).click();
    await expect(page.getByRole("button", { name: /Completed \(undo\)/ })).toBeVisible();
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await page.goto("/academy/saved-lessons");
    await expect(page.locator("ul li").first()).toBeVisible();
    await page.goto("/academy/progress");
    await expect(page.getByText("Lesson completed").first()).toBeVisible();
  });

  test("A2. course catalogue filters and course page shows progress and references", async ({ page }) => {
    await register(page, learner);
    await page.goto("/academy/courses");
    await page.getByLabel("Level").selectOption("advanced");
    await expect(page.getByText("Quantitative Finance", { exact: true }).first()).toBeVisible();
    await page.getByRole("link", { name: /Quantitative Finance/ }).first().click();
    await expect(page.getByText(/lessons complete/)).toBeVisible();
    await expect(page.getByRole("heading", { name: "References" })).toBeVisible();
  });

  test("A3. tools show formulas and assumptions; calculator updates; payoff diagram renders", async ({ page }) => {
    await register(page, learner);
    await page.goto("/academy/investing");
    await expect(page.getByText("Compound growth calculator")).toBeVisible();
    await expect(page.getByText("Assumptions and limits").first()).toBeVisible();
    await page.getByLabel("Years").first().fill("10");
    await expect(page.getByText("Ending value")).toBeVisible();
    await page.goto("/academy/derivatives");
    await expect(page.getByText(/Education only/i).first()).toBeVisible();
    await expect(page.getByRole("img", { name: "Payoff at expiry" })).toBeVisible();
    await page.goto("/academy/technical-analysis");
    await expect(page.getByText("Indicator explorer")).toBeVisible();
    await expect(page.getByText("Illustration", { exact: false }).first().or(page.getByText("fictional").first())).toBeVisible();
  });

  test("A4. practice lab: simulation label, buy, step, and refuses overselling", async ({ page }) => {
    await register(page, learner);
    await page.goto("/academy/practice-lab");
    await expect(page.getByText(/SIMULATION/)).toBeVisible();
    await page.getByRole("button", { name: "Sell" }).click();
    await expect(page.getByText(/cannot sell more than you hold/i)).toBeVisible();
    await page.getByRole("button", { name: "Buy", exact: true }).click();
    await expect(page.getByText(/Bought 100 ALPHA/)).toBeVisible();
    await page.getByRole("button", { name: "Step one bar" }).click();
    await expect(page.getByText("Bar 2 of 160")).toBeVisible();
  });

  test("A5. admin area is closed to normal learners and open to listed admins", async ({ page }) => {
    await register(page, learner);
    await page.goto("/academy/admin");
    await expect(page.getByText("Administrators only")).toBeVisible();
    const r = await page.request.post("/api/v1/academy/admin/courses", { data: { slug: "x-e2e", title: "x", category: "investing" } });
    expect(r.status()).toBe(403);
    await page.context().clearCookies();
    await register(page, adminEmail);
    await page.goto("/academy/admin");
    await expect(page.getByRole("heading", { name: "Academy content management" })).toBeVisible();
    await page.getByLabel("Title").first().fill("E2E draft course");
    await page.getByLabel("Slug").fill(`e2e-draft-${Date.now().toString(36)}`);
    await page.getByRole("button", { name: "Create draft" }).click();
    await expect(page.getByText("E2E draft course").first()).toBeVisible();
  });
});

test("F1. forgot-password: link on login, generic confirmation, bad reset link rejected", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("link", { name: "Forgot password?" }).click();
  await expect(page).toHaveURL(/forgot-password/);
  await page.getByLabel("Email").fill("nobody-here@example.com");
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.getByText("If an account exists for that email, a reset link has been sent.")).toBeVisible();
  await page.goto("/reset-password?token=not-a-real-token-value");
  await page.getByLabel("New password", { exact: true }).fill("Fresh-passw0rd-ok");
  await page.getByLabel("Confirm password").fill("Fresh-passw0rd-ok");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.getByText(/invalid or has expired/)).toBeVisible();
});
