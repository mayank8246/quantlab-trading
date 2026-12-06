# QUANTLAB — Quantitative Trading Research & Backtesting Platform

## QUANTLAB v2: full-stack platform (`backend/` + `frontend/`)

Next.js (App Router, TypeScript, Tailwind, Recharts, React Hook Form + Zod, TanStack Query) → FastAPI (`/api/v1`, Swagger at `/api/docs`) → SQLAlchemy/Alembic (SQLite locally, PostgreSQL in Docker). Email/password accounts, httpOnly-cookie sessions, per-user data isolation.

| Screen | What it does |
|---|---|
| Overview | KPIs, market table, top movers, recent activity, all computed from stored data |
| Market Data | Search, date range, candlesticks + volume, CSV export, CSV upload, provenance badge |
| Analytics | Mean/median/variance/std, skew/kurtosis, rolling vol, distribution, correlation matrix |
| Strategy Lab | SMA / EMA / momentum / mean-reversion, parameters, rules in plain language, save + compare |
| Backtesting | Costs, slippage, next-bar execution, out-of-sample, walk-forward, train-only optimisation, trades |
| Risk Analysis | Sharpe, Sortino, drawdown, VaR/ES, Calmar, beta/alpha, monthly returns, assumptions |
| Portfolio | Paper trading (no leverage/shorting), average-cost P&L, allocation, history |
| Reports | Hypothesis + notes + backtests, comparison, CSV and PDF export |

![Dashboard](docs/screenshots/dashboard.png)
![Backtesting](docs/screenshots/backtesting.png)
![Market data](docs/screenshots/market-data.png)

### Run locally (Windows PowerShell)
```powershell
# API (port 8001)
cd backend; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8001
# Web (port 3000), in another terminal
cd frontend; npm install; npm run dev
```
Open http://localhost:3000 and register. Optional: copy `backend/.env.example` to `backend/.env`.

### Tests (all executed; results from this repo)
```powershell
cd backend;  .\.venv\Scripts\python -m pytest tests --confcutdir=.   # 30 passed (22 core + 8 Academy)
cd frontend; npm test                                      # Vitest: 28 passed (14 core + 14 Academy calculators/practice engine)
cd frontend; npm run e2e                                   # Playwright (system Chrome): 14 journeys passed (9 core + 5 Academy)
cd ..;       .\backend\.venv\Scripts\python -m pytest      # v1 engine/webapp tests: 102 passed
```

### QUANTLAB Academy ("Learn & Explore" in the sidebar)
Integrated learning module: 17 courses, 78 lessons and 81 quiz questions across stock-market fundamentals, 10 trading styles, investing, technical analysis, futures and options (education only), forex, crypto and quant finance. Every lesson follows a fixed 10-part format (what, why, how, simple words, example, visual, mistakes, risks, quiz, exercise) with Simple / Detailed / Technical depth and an English / Hinglish toggle.
* **Routes**: `/academy`, `/academy/courses`, `/academy/courses/[slug]`, `/academy/lessons/[slug]`, `/academy/trading-styles`, `/academy/technical-analysis`, `/academy/investing`, `/academy/derivatives`, `/academy/quant-finance`, `/academy/practice-lab`, `/academy/progress`, `/academy/saved-lessons`, and `/academy/admin` (content management).
* **Tools** (formulas and assumptions always shown): candlestick explorer, chart terminology guide, indicator explorer (SMA/EMA/RSI/MACD/Bollinger), chart-reading exercise, compound / SIP / CAGR / real-return calculators, risk-reward and position size, diversification, option payoff diagrams, Black-Scholes Greeks, strategy comparison.
* **Practice lab**: client-side replay of fictional prices with a virtual portfolio (no leverage, no shorting, 10 bps costs) and three challenges. It has no broker or real-money path, and every screen says it is a simulation.
* **Server-side rules**: quizzes are graded on the server (correct answers are never sent before grading). A certificate is issued when every published lesson is complete, every quiz attempted and the average best score is at least 70%. Certificates are internal, not accredited. Progress and saved lessons are per user (cross-user access returns 404).
* **Admin**: set `QL_ADMIN_EMAILS=you@example.com` (comma separated) on the API to enable content management: create/edit courses, modules, lessons, quizzes; add external links/videos (stored as URLs, never claimed as hosted); upload PNG/JPEG/GIF/WebP images (size and magic-byte checked, no SVG); publish/unpublish. Seeding (`QL_SEED_ACADEMY`, default true) only inserts missing slugs and never overwrites admin edits.
* **Content honesty**: examples use fictional numbers, labelled as such; references are real organisations and public documentation pages (open them to verify); no videos are bundled. The text is educational, not investment advice, and has not had a professional financial review: have a qualified person review it before treating it as authoritative.

### Forgot password
Login has a **Forgot password?** link (`/forgot-password` → emailed link → `/reset-password`). Tokens are signed, expire in 30 minutes, work once (they are bound to the current password hash) and sign out every session. The response is identical whether or not the email exists. **There is no mail server on this machine**: unless you set `QL_SMTP_HOST`, `QL_SMTP_PORT`, `QL_SMTP_USER`, `QL_SMTP_PASSWORD`, `QL_SMTP_FROM` (and `QL_FRONTEND_URL`), the reset link is printed in the API console log (development only). Real e-mail delivery is not tested.

### Honest notes
* **Demo data**: the built-in instruments are a seeded random walk, labelled `demo · simulated` everywhere. They are not NSE prices. Upload real CSVs in Market Data.
* **Docker / PostgreSQL**: `docker-compose.yml`, the Dockerfiles and the PostgreSQL URL are written but were **not run** (Docker and PostgreSQL are not installed on the dev machine). Alembic was tested up/down on SQLite.
* Light theme is not implemented; the rate limiter is in-process (use Redis for multiple workers).
* Educational use only: simulated results, not investment advice, no real trading or broker.
* Docs: `docs/ARCHITECTURE.md`, `docs/DATABASE.md` (ER diagram), `docs/CHECKLIST.md`.

---

# v1 (Streamlit + vanilla-JS webapp, still included)


A research platform that loads historical market data, analyses returns and volatility, tests rule-based
strategies, measures risk, and presents **reproducible** results in a Streamlit dashboard.

> **Educational research and simulation project.** Backtested results do not guarantee future returns and this is
> not investment advice. The bundled data is *simulated*; do not risk real money.

## What makes it more than a toy backtester

| Concern | How QUANTLAB handles it | Where it is proven |
|---|---|---|
| **Look-ahead bias** | Signals use data up to the close of bar *d*; fills happen on bar *d+1* (`next_open` or `next_close`). | `tests/test_backtester.py` (hand-worked fills, truncation test, "tamper with the future" test), `engine.validation.check_causality` |
| **Overfitting** | Parameters are selected on a training window only; results are reported on a held-out window. Runs with hand-picked parameters are flagged as *not clean*. | `tests/test_validation.py::test_oos_parameters_do_not_depend_on_test_data` |
| **Walk-forward validation** | Rolling / anchored re-optimisation; only stitched out-of-sample returns are reported. | `tests/test_validation.py` |
| **Costs & slippage** | Commission + slippage in bps per unit of turnover; fills are worsened in the trade list. | `test_costs_are_charged_per_unit_turnover`, `test_trade_prices_include_slippage` |
| **Benchmark** | Buy-and-hold under identical costs and timing. | `test_buy_and_hold_benchmark_enters_next_open` |
| **Reproducibility** | Every saved experiment stores dataset fingerprint, parameters, assumptions, selection method, git commit (or source hash) and metrics in SQLite. | `tests/test_database_experiment.py` |
| **Data hygiene** | Raw data is read-only; cleaning follows a written policy and is logged; prices are never forward-filled. | `tests/test_data_engine.py::test_raw_file_is_never_modified` |

## Architecture

```
            data/raw/*.csv  (never modified)
                  │
        ┌─────────▼──────────┐   validate + clean (logged)      data/processed/
        │  engine.data_engine│ ───────────────────────────────▶ *_clean.csv
        └─────────┬──────────┘
                  │ clean OHLCV
   ┌──────────────┼───────────────────────────────┐
   ▼              ▼                               ▼
engine.statistics  engine.strategies ──signals──▶ engine.backtester ──returns──▶ engine.risk_engine
(returns, vol,     (MA cross, momentum,           (next-bar fills, costs,         (drawdown, Sharpe,
 correlation)       mean reversion, B&H)           slippage, trades)               Sortino, VaR)
                                                        │
                          engine.validation ◀───────────┤  (out-of-sample, walk-forward, causality)
                                                        ▼
                                           engine.experiment ──▶ database.database (SQLite)
                                                        │                │
                                                        ▼                ▼
                                           engine.reports (MD / PDF)  Streamlit app (8 pages)
```

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/generate_sample_data.py     # simulated OHLCV (+ one deliberately dirty file)
python -m pytest -q                        # run the test-suite
python -m uvicorn webapp.server:app --port 8000   # custom web app -> http://localhost:8000
streamlit run app/main.py                  # (optional) the Streamlit version of the dashboard
python research/run_experiments.py         # batch research -> research/results.md
```

## The web app (`webapp/`)

A custom single-page app: **FastAPI** backend (`webapp/server.py`, JSON API with interactive docs at `/api/docs`)
serving a dependency-free **HTML/CSS/JS** frontend (`webapp/static/`, hand-written SVG charts, no CDN, works offline).
The backend is stateless and calls the same `engine` package the tests cover, so the web app and the Streamlit
dashboard show identical numbers. Pages: Overview, Market Data, Analytics, Strategy Lab (backtest, risk,
parameter search, walk-forward, save), Reports (saved experiments, Markdown/CSV/PDF export, comparison), Settings.

To use real data, export OHLCV from any provider as CSV (Date, Open, High, Low, Close, Volume) and drop it in
`data/raw/`, or upload it on the **Settings** page.

## Dashboard pages

Overview · Market Data (quality checks, cleaning log) · Analytics (distribution, rolling vol, autocorrelation,
correlation) · Strategy Lab (hypothesis, parameters, train-only optimisation) · Backtesting (equity vs benchmark,
trades, assumptions, walk-forward) · Risk Analytics (drawdown, Sharpe/Sortino, VaR/CVaR, commentary) · Reports
(saved experiments, Markdown/CSV/PDF export, comparison) · Settings.

## Metric definitions (all on simple periodic returns, 252 bars/year)

- **CAGR** = (1 + total return)^(252/n) − 1
- **Volatility** = sample std (n−1) × √252
- **Sharpe** = (mean(r) − rf/252) / std(r) × √252  — assumes i.i.d. returns; optimistic for fat tails.
- **Sortino** = (mean(r) − rf/252) / downside-deviation × √252
- **Max drawdown** = min(equity / running peak − 1), measured from the initial capital
- **VaR / CVaR (95%)** = historical 5th-percentile loss / mean loss beyond it (reported as positive fractions)

## Known limitations (be ready to say these in an interview)

- Simulated sample data is a random walk by design, so strategies *should not* beat buy-and-hold there; that is a
  sanity check, not a result. Conclusions about real markets need real data and significance testing.
- Single asset at a time, fully invested, no leverage, no borrow/financing costs, no market impact, no taxes.
- Costs are proportional estimates; real execution in stressed markets is worse.
- Daily bars only; the open/close fill assumption ignores intraday liquidity.
- Free-data pitfalls (survivorship bias, split/dividend adjustment) are not solved; `use_adjusted` in
  `clean_ohlcv` handles adjusted-close CSVs only.
- Multiple-testing: the more parameter sets you try, the weaker any single result. The experiment log records how
  parameters were selected so this stays visible.

## Project layout

```
app/            Streamlit dashboard (main.py + pages/)
engine/         data_engine · statistics · strategies · backtester · risk_engine · validation · experiment · reports
database/       SQLite persistence
data/raw/       input CSVs (never modified)      data/processed/  cleaned output
research/       batch experiments, results.md, experiment-log template
scripts/        sample-data generator
tests/          pytest suite (calculations, signal timing, position changes, edge cases)
```

## Roadmap

C++ performance extension for the backtest loop · multi-asset portfolios and position sizing · significance tests
(bootstrap Sharpe, deflated Sharpe) · intraday data · real-data ingestion helpers.
