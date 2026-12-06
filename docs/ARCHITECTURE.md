# QUANTLAB — Architecture (Phase 1)

> Educational research & **simulated** paper-trading platform. No real-money trading, no broker integration,
> no financial advice. Historical (backtested) performance is never presented as actual trading performance.

## 1. Repository layout (monorepo)

```
QUANTLAB/
├── backend/                 FastAPI service (the product backend)   ← new
│   ├── app/{api,models,schemas,services,engines,providers,utils}
│   ├── migrations/          Alembic
│   └── tests/
├── frontend/                Next.js (App Router) + TypeScript + Tailwind + shadcn/ui   ← new
├── docs/                    architecture, database, checklist, deployment
├── docker-compose.yml       postgres + backend + frontend
├── engine/ app/ webapp/ …   v1 prototype (Streamlit + vanilla-JS UI). Kept untouched, still tested.
└── data/                    sample CSVs (simulated)
```

The v1 prototype proved the quantitative core. The new backend **re-implements** it behind the layering below
(the spec needs cash/position tracking, position sizing, EMA strategy, DB persistence) and is the canonical code
from now on. v1 is not modified.

## 2. Layering (strict, one-directional)

```
HTTP request
   │
   ▼
api/          routers: parse + validate (Pydantic), auth dependency, map errors → HTTP codes. NO business logic.
   │
   ▼
services/     orchestration + persistence: load data, call engines, write rows, enforce ownership.
   │          (the only layer that touches the DB session)
   ├──────────────► models/      SQLAlchemy ORM (tables)
   ▼
engines/      PURE quantitative code on pandas/numpy. No DB, no HTTP, no globals. Deterministic.
              data_engine · statistics_engine · strategy_engine · backtesting_engine · risk_engine
providers/    market-data provider layer (CSV upload, sample/demo, configurable HTTP provider).
utils/        validation + calculation helpers.
```

Why: engines are unit-testable without a database; routers stay thin; swapping SQLite ↔ PostgreSQL touches only
`database.py` configuration.

## 3. Key design decisions

| Topic | Decision | Reason |
|---|---|---|
| Auth | Email+password. Passwords hashed with **bcrypt** (cost 12). Session = signed JWT in an **httpOnly, SameSite=Lax, Secure(in prod)** cookie. Logout clears the cookie and bumps `users.token_version`, invalidating every previously issued token. | JS cannot read the token (XSS-resistant); server-side revocation. |
| CSRF | Cookie is SameSite=Lax; frontend calls the API **same-origin** through a Next.js rewrite (`/api/v1/*` → backend); state-changing routes require `Content-Type: application/json` (or multipart for upload) and CORS is an explicit allow-list. | No third-party site can make a credentialed cross-site JSON request. |
| Authorisation | Every user-owned row carries `user_id`; every query in `services/` filters by the current user. Cross-user access returns **404** (not 403) to avoid leaking existence. | Data isolation. |
| Look-ahead bias | Strategy engine emits a *target position at the close of bar d* using only rows ≤ d. Backtester executes at **bar d+1** (open by default). A causality check (truncate-the-future test) runs with every backtest and in CI. | The core correctness guarantee. |
| Out-of-sample | Parameters chosen on the training window only; reported on a held-out window. Walk-forward = rolling re-optimisation, stitched OOS returns only. | Overfitting control. |
| Reproducibility | Each backtest stores the full config snapshot, dataset fingerprint (SHA-256), date range, split date, code version. | “Same inputs → same results”, auditable. |
| Money/time | Prices `NUMERIC(18,6)` in DB, `float64` in engines (documented tolerance). Dates are exchange-local trading dates (`DATE`); timestamps are UTC (`timestamptz`). Instrument carries its IANA timezone (e.g. `Asia/Kolkata`). | Avoid timezone ambiguity for daily bars. |
| Data honesty | Every instrument has a data source with a **freshness label**: `live`, `delayed`, `historical`, `demo`. Shipped sample data is *simulated*, labelled `demo`, and never shown as market data. No real-time NSE claims without a configured licensed provider. | Required by the spec. |
| Rate limiting | In-process sliding-window limiter on auth + upload + backtest routes (replaceable by Redis in production). | Abuse protection. |
| Errors | Uniform JSON `{"error": {"code","message","details?"}}`; no stack traces or SQL in responses; logs redact passwords/tokens. | Safe error messages. |

## 4. Market-data provider layer

```python
class MarketDataProvider(Protocol):
    name: str; freshness: Freshness
    def search(self, query: str) -> list[InstrumentInfo]: ...
    def fetch_history(self, symbol: str, start: date, end: date) -> pd.DataFrame: ...   # normalised OHLCV
```

* `CsvUploadProvider` – user uploads; validated/cleaned by `data_engine` (duplicates, NaN, invalid prices,
  timezone normalisation, size/type limits); freshness `historical`.
* `SampleProvider` – deterministic **simulated** Indian-watchlist data (NIFTY 50, BANK NIFTY, selected NSE tickers);
  freshness `demo`.
* `HttpCsvProvider` – configurable external provider (URL template + API key from env). Disabled unless configured.
  It respects the provider's terms; QUANTLAB never scrapes or bypasses restrictions.

## 5. API surface (`/api/v1`, OpenAPI at `/api/docs`)

auth: register · login · logout · me │ market: instruments · prices · upload │ analytics: returns · volatility · correlation
│ strategies: CRUD │ backtests: run · list · get · trades │ risk: by backtest │ portfolio: get · transactions · history
│ reports: list · create · export (CSV / PDF)

## 6. Frontend architecture

Next.js App Router, TypeScript. Route groups: `(auth)` (login, register) and `(app)` (protected shell: sidebar + topbar).
Server-validated session via `middleware.ts` (cookie presence) + `/auth/me` on load. Data fetching with a typed API
client + TanStack Query; forms with React Hook Form + Zod; charts with Recharts (candlesticks via custom shapes);
shadcn/ui primitives; Lucide icons. Skeleton / empty / error / success states are shared components.

## 7. Testing strategy

| Level | Tool | Scope |
|---|---|---|
| Engine unit | pytest | strategies, costs, slippage, portfolio accounting, returns, Sharpe, drawdown, look-ahead, bad data |
| API integration | pytest + TestClient | auth flow, ownership isolation, each endpoint, validation errors |
| Database | pytest | constraints, cascades, indexes, migrations up/down |
| Frontend component | Vitest + Testing Library | forms, tables, states |
| End-to-end | Playwright | register → login → data → upload → analytics → strategy → backtest → risk → report → export |

Only tests that were actually executed are reported as passing (see `docs/CHECKLIST.md`).

## 8. Environment constraints discovered in Phase 1

* Docker and PostgreSQL are **not installed** on the development machine. Local development and all automated
  tests run on **SQLite**; PostgreSQL support (driver, Alembic, `docker-compose.yml`) is written but **cannot be
  verified here** and is marked as such in the checklist.

## 9. Academy module
Same layering as the rest of the backend: `api/academy.py` (thin) → `services/academy_service.py` (only DB layer; seeding, catalogue, progress, grading, certificates, admin) → models. Seed content lives in `app/academy_content/` as plain Python data and is inserted by slug at start-up (`QL_SEED_ACADEMY`), never overwriting admin edits.

Frontend: pages under `src/app/(app)/academy/`, a shared sub-navigation layout, pure calculators and demo-data generators in `src/lib/calculators.ts`, the practice-lab engine in `src/lib/practice.ts` (fully client-side, fictional money), SVG lesson visuals in `src/components/academy/visuals.tsx` keyed by the lesson's `visual` field, and interactive tools in `src/components/academy/tools.tsx`. Every generated price series is labelled fictional. Lesson text is rendered as plain text (no HTML injection surface); uploaded images are served with `nosniff` and a restrictive CSP, and SVG is rejected.
