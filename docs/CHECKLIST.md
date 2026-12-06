# QUANTLAB — Development checklist

Legend: ✅ done **and verified by running it** · 🟡 written but not verified here · ⬜ not started.
Nothing is marked ✅ unless the command/test was actually executed.

## Phase 1 — Requirements, architecture, database design
- ✅ Architecture document (`docs/ARCHITECTURE.md`)
- ✅ Database design + ER diagram (`docs/DATABASE.md`)
- ✅ Environment audit: Node 24 / npm 11 / Python 3.12 / Git present; **Docker and PostgreSQL absent**

## Phase 2 — Frontend
- ✅ Next.js 16 + TS + Tailwind 4 + Recharts + RHF/Zod + TanStack Query; shadcn-style primitives hand-written (shadcn CLI not used)
- ✅ Dark navy/charcoal + gold design system, shell (sidebar, topbar, breadcrumbs, mobile drawer), skeleton/empty/error states, toasts, confirm dialogs
- ✅ All 11 routes wired to the real API (`next build`, `tsc`, `eslint` clean); verified in browser

## Phase 3 — Backend foundation, DB, auth
- ✅ FastAPI app + `/api/v1` routers (auth, dashboard, market data, analytics, strategies, backtests, risk, portfolio, reports); Swagger at `/api/docs`
- ✅ 17 SQLAlchemy models; Alembic `0001` upgrade → downgrade → upgrade run on SQLite, `alembic check` clean
- ✅ Auth: bcrypt, httpOnly SameSite=Lax cookie JWT, logout revokes tokens, uniform login errors (pytest)
- 🟡 PostgreSQL / `Dockerfile` written, not run (no Postgres/Docker on this machine)

## Phase 4–8 — Market data, analytics, strategies, backtesting, risk, portfolio, reports (backend)
- ✅ Sample provider (labelled `demo`), CSV upload validation, analytics, 4 strategies, backtester (costs, slippage, next-bar execution, OOS, walk-forward), risk metrics, paper portfolio, CSV/PDF export — covered by `backend/tests` (22 passed)
- ✅ Frontend screens for all of the above, driven through the real API

## Phase 9 — Integration · Phase 10 — Tests/security
⬜ every button wired · ✅ backend pytest (30 passed) · ✅ Vitest (28) · ✅ Playwright, 14 journeys on system Chrome · ⬜ formal security review (basics tested: isolation, cookies, validation)

## Phase 11 — Docker/deploy · Phase 12 — README/screenshots
🟡 docker-compose + Dockerfiles written, NOT run (no Docker/PostgreSQL here) · ✅ README + screenshots

## Academy module (Learn & Explore)
- ✅ 11 tables + Alembic `0002_academy` (up/down/up on SQLite, `alembic check` clean); seed content: 17 courses / 78 lessons / 81 quiz questions
- ✅ API `/api/v1/academy/*` (catalogue, enrol, lessons, progress/resume, server-graded quizzes, saved, certificates, history, daily goal, admin CRUD, image upload) with 8 pytest tests (idempotent seed, hidden answers, grading, certificate rule, isolation, admin-only 403, unpublished hidden, upload and URL validation)
- ✅ 12 requested routes + admin; tools and practice lab; calculators and practice engine unit-tested (14 Vitest tests); 5 Playwright journeys
- 🟡 Lesson text is original educational writing and has had a self-review for factual slips (two were fixed), not a professional financial review
- 🟡 No video/image assets are bundled: admins add their own
