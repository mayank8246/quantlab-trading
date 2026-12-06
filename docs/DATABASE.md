# QUANTLAB — Database design (Phase 1)

Normalised (3NF) relational schema, written for **PostgreSQL**, runnable on **SQLite** for local dev/tests
(types are portable SQLAlchemy types; PostgreSQL-only features are not required for correctness).

## ER diagram

```mermaid
erDiagram
    users ||--|| user_settings : has
    users ||--o{ data_sources : uploads
    users ||--o{ instruments : owns
    users ||--o{ strategies : owns
    users ||--o{ backtests : runs
    users ||--o{ portfolios : owns
    users ||--o{ research_notes : writes
    users ||--o{ research_reports : writes

    data_sources ||--o{ instruments : "latest source of"
    data_sources ||--o{ market_data : "provenance of"
    instruments  ||--o{ market_data : has
    instruments  ||--o{ backtests : "traded in"
    instruments  ||--o{ portfolio_holdings : held
    instruments  ||--o{ portfolio_transactions : traded

    strategies ||--o{ strategy_parameters : "configured by"
    strategies ||--o{ backtests : "tested by"

    backtests ||--o{ backtest_trades : produces
    backtests ||--o{ backtest_metrics : measured_by
    backtests ||--o{ backtest_equity_points : "equity curve"
    backtests ||--o{ research_notes : "annotated by"
    backtests ||--o{ report_items : "included in"

    portfolios ||--o{ portfolio_holdings : contains
    portfolios ||--o{ portfolio_transactions : records

    research_reports ||--o{ report_items : compares
```

## Tables

Legend: **PK** primary key · **FK** foreign key · **UQ** unique · **CK** check constraint · ⟶ indexed.
All tables have `created_at timestamptz NOT NULL DEFAULT now()` (UTC); mutable ones also have `updated_at`.

### Identity
| Table | Columns / constraints |
|---|---|
| `users` | `id` PK · `email` UQ (stored lower-case) · `password_hash` · `display_name` · `is_active` · `token_version int` (session revocation) |
| `user_settings` (1:1) | `user_id` PK+FK(users, CASCADE) · `theme` CK∈{dark,light,system} · `currency` CK∈{INR,USD,EUR,GBP} · `default_benchmark_instrument_id` FK(instruments, SET NULL) · `risk_free_rate numeric` CK 0..0.5 · `data_preferences` JSON |

### Market data
| Table | Columns / constraints |
|---|---|
| `data_sources` | `id` PK · `name` · `kind` CK∈{csv_upload,provider,sample} · `freshness` CK∈{live,delayed,historical,demo} · `owner_user_id` FK(users, CASCADE, nullable = global) · `detail` JSON · ⟶ `owner_user_id` |
| `instruments` | `id` PK · `symbol` · `name` · `exchange` · `asset_type` CK∈{index,equity} · `currency` · `timezone` · `owner_user_id` FK(users, CASCADE, NULL = global/shared) · `data_source_id` FK(data_sources, SET NULL) · `last_updated` · `is_active` · UQ(`symbol`,`exchange`,`owner_user_id`) · ⟶ `symbol` |
| `market_data` | `id` PK · `instrument_id` FK(instruments, CASCADE) · `data_source_id` FK(data_sources, SET NULL) · `trade_date` DATE · `open,high,low,close` NUMERIC(18,6) · `volume` BIGINT · UQ(`instrument_id`,`trade_date`) · ⟶ (`instrument_id`,`trade_date`) · CK `open,high,low,close > 0` · CK `high >= low` · CK `high >= open AND high >= close` · CK `low <= open AND low <= close` · CK `volume >= 0` |

### Strategies
| Table | Columns / constraints |
|---|---|
| `strategies` | `id` PK · `user_id` FK(users, CASCADE) · `name` · `type` CK∈{sma_crossover,ema_crossover,momentum,mean_reversion} · `description` · `allow_short` · `position_sizing` CK∈{fixed_fraction,fixed_quantity} · `position_size` NUMERIC CK>0 · UQ(`user_id`,`name`) · ⟶ `user_id` |
| `strategy_parameters` | `id` PK · `strategy_id` FK(strategies, CASCADE) · `name` · `value` DOUBLE · UQ(`strategy_id`,`name`) |

### Backtesting
| Table | Columns / constraints |
|---|---|
| `backtests` | `id` PK · `user_id` FK(users, CASCADE) · `strategy_id` FK(strategies, **SET NULL** — the run keeps its own snapshot) · `instrument_id` FK(instruments, RESTRICT) · `benchmark_instrument_id` FK(instruments, SET NULL) · `start_date,end_date` · `initial_capital` CK>0 · `commission_bps,slippage_bps` CK≥0 · `execution` CK∈{next_open,next_close} · `validation_mode` CK∈{full,out_of_sample,walk_forward} · `test_fraction` · `split_date` · `config_snapshot` JSON (strategy type + params + all assumptions) · `data_fingerprint` · `code_version` · `status` CK∈{completed,failed} · `error_message` · ⟶ (`user_id`,`created_at`) |
| `backtest_trades` | `id` PK · `backtest_id` FK(backtests, CASCADE) · `entry_date,exit_date` · `side` CK∈{long,short} · `quantity` · `entry_price,exit_price` · `commission` · `pnl` · `return_pct` · `bars_held` · `is_open` · ⟶ `backtest_id` |
| `backtest_metrics` | `id` PK · `backtest_id` FK(backtests, CASCADE) · `scope` CK∈{full,in_sample,out_of_sample,benchmark,benchmark_oos,walk_forward} · `name` · `value` DOUBLE NULL · UQ(`backtest_id`,`scope`,`name`) |
| `backtest_equity_points` | `backtest_id` FK(backtests, CASCADE) · `trade_date` · `equity` · `benchmark_equity` · `cash` · `position_qty` · `drawdown` · PK(`backtest_id`,`trade_date`) |

*Design note.* Metrics are stored row-per-metric (name/value) so new metrics need no migration and scopes
(in-sample / out-of-sample / benchmark) share one structure. The equity curve is its own table (1 row per bar) so
monthly returns and drawdown charts can be computed in the database or the service layer.

### Paper portfolio (simulated)
| Table | Columns / constraints |
|---|---|
| `portfolios` | `id` PK · `user_id` FK(users, CASCADE) · `name` · `currency` · `initial_cash` CK>0 · `cash_balance` CK≥0 · UQ(`user_id`,`name`) |
| `portfolio_holdings` | `id` PK · `portfolio_id` FK(portfolios, CASCADE) · `instrument_id` FK(instruments, RESTRICT) · `quantity` CK>0 · `avg_cost` CK>0 · `realised_pnl` · UQ(`portfolio_id`,`instrument_id`) |
| `portfolio_transactions` | `id` PK · `portfolio_id` FK(portfolios, CASCADE) · `instrument_id` FK(instruments, RESTRICT) · `side` CK∈{buy,sell} · `quantity` CK>0 · `price` CK>0 · `fees` CK≥0 · `executed_on` DATE · `note` · ⟶ (`portfolio_id`,`executed_on`) |

Holdings are a *materialised view of the transaction log* maintained transactionally in the service layer
(average-cost method). Portfolio history is **derived** from transactions + stored prices, never stored twice.

### Research
| Table | Columns / constraints |
|---|---|
| `research_notes` | `id` PK · `user_id` FK(users, CASCADE) · `backtest_id` FK(backtests, SET NULL) · `strategy_id` FK(strategies, SET NULL) · `title` · `hypothesis` · `body` |
| `research_reports` | `id` PK · `user_id` FK(users, CASCADE) · `title` · `hypothesis` · `summary` · `notes` · ⟶ (`user_id`,`created_at`) |
| `report_items` | `report_id` FK(research_reports, CASCADE) · `backtest_id` FK(backtests, CASCADE) · `position` int · PK(`report_id`,`backtest_id`) |

## Important relationships explained

* **User ownership & isolation.** Every user-owned table has a `user_id` (or reaches one through a parent with
  `ON DELETE CASCADE`), and every service query filters on it. Deleting a user removes all their research.
* **Global vs private instruments.** `instruments.owner_user_id IS NULL` = shared watchlist (sample data); a
  non-null owner = instrument created by that user's CSV upload. The unique key includes the owner, so two users can
  upload their own `RELIANCE`.
* **Backtest immutability.** A backtest stores `config_snapshot`, the date range, the dataset fingerprint and the
  code version. Editing or deleting the strategy later (`strategy_id` → SET NULL) cannot change what a past result means.
  `instrument_id` is `RESTRICT`: you cannot delete an instrument that has backtests.
* **Provenance.** `market_data.data_source_id` and `instruments.data_source_id` make every price traceable to
  a source with a freshness label (`live/delayed/historical/demo`).
* **Reports compare backtests** through `report_items` (many-to-many with ordering).
* **Constraints encode finance invariants** (`high ≥ low`, prices > 0, no negative cash/quantities) so bad data
  cannot enter even if application validation is bypassed.

## Indexing rationale

| Index | Serves |
|---|---|
| `market_data(instrument_id, trade_date)` (unique) | range scans for charts/backtests |
| `instruments(symbol)` | search box |
| `backtests(user_id, created_at DESC)` | “my recent backtests” |
| `backtest_trades(backtest_id)` | trade list |
| `portfolio_transactions(portfolio_id, executed_on)` | portfolio history replay |
| `strategies(user_id)`, `research_reports(user_id, created_at)` | list pages |

## Migrations

Alembic, one initial revision generated from the models and **tested up/down on SQLite**; the same revision targets
PostgreSQL (not executable on the dev machine — see `docs/CHECKLIST.md`).

## Academy tables (migration `0002_academy`)

```mermaid
erDiagram
  courses ||--o{ course_modules : has
  course_modules ||--o{ lessons : has
  lessons ||--o{ lesson_resources : has
  lessons ||--o| quizzes : has
  quizzes ||--o{ quiz_questions : has
  users ||--o{ user_enrollments : makes
  courses ||--o{ user_enrollments : receives
  users ||--o{ lesson_progress : tracks
  lessons ||--o{ lesson_progress : tracked_in
  users ||--o{ quiz_attempts : takes
  quizzes ||--o{ quiz_attempts : graded_in
  users ||--o{ saved_lessons : bookmarks
  lessons ||--o{ saved_lessons : bookmarked_in
  users ||--o{ learning_certificates : earns
  courses ||--o{ learning_certificates : awarded_for
```

* **Content** (shared, admin-managed): `courses` (slug unique, category, level, `is_published`, `references` JSON of real sources), `course_modules`, `lessons` (slug unique, `content` JSON in the 10-part format, `visual` key), `lesson_resources` (`kind` CHECK reference/link/video/image; images stored as validated blobs), `quizzes` (1 per lesson, pass mark), `quiz_questions` (`correct_index` never sent to clients before grading).
* **Per-user state**: `user_enrollments` (unique user+course), `lesson_progress` (unique user+lesson, `last_viewed_at` drives resume), `quiz_attempts` (every attempt kept; the best score per quiz counts), `saved_lessons` (composite PK), `learning_certificates` (unique user+course, public-looking code, internal only).
* All user-owned rows cascade on user delete; deleting a course cascades to modules, lessons, quizzes, progress and certificates.
* Admin is not a column: an email listed in `QL_ADMIN_EMAILS`, checked server-side on every admin endpoint.
