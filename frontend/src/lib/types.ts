export type User = { id: number; email: string; display_name: string; is_admin?: boolean };
export type DataSource = { id: number; name: string; kind: string; freshness: string };
export type Instrument = {
  id: number; symbol: string; name: string; exchange: string; asset_type: string; currency: string; is_global: boolean;
  last_updated: string | null; data_source: DataSource | null; first_date: string | null; last_date: string | null; n_bars: number;
};
export type Bar = { date: string; open: number; high: number; low: number; close: number; volume: number; daily_return: number | null };
export type Prices = { instrument: Instrument; bars: Bar[]; freshness_note: string };
export type ParamSpec = { label: string; type: "int" | "float"; default: number; min: number; max: number; step: number };
export type CatalogueItem = { type: string; name: string; hypothesis: string; params: Record<string, ParamSpec>; rules?: string[] };
export type Strategy = {
  id: number; name: string; type: string; description: string; allow_short: boolean; position_sizing: string; position_size: number;
  parameters: Record<string, number>; rules: string[]; created_at: string;
};
export type Metrics = Record<string, number | null>;
export type BacktestSummary = {
  id: number; name: string; created_at: string; symbol: string; strategy: string; strategy_name: string; params: Record<string, number>;
  start_date: string; end_date: string; validation_mode: string; total_return: number | null; cagr: number | null; sharpe: number | null;
  max_drawdown: number | null; oos_sharpe: number | null; n_trades: number | null; oos_clean: boolean | null; data_freshness: string | null;
};
export type Series = { dates: string[]; equity: number[]; benchmark_equity: number[]; drawdown: number[] };
export type BacktestDetail = BacktestSummary & {
  split_date: string | null; initial_capital: number; commission_bps: number; slippage_bps: number; execution: string; data_fingerprint: string;
  code_version: string; metrics: Record<string, Metrics>; series: Series; disclaimer: string;
  config_snapshot: { strategy: { rules: string[]; hypothesis: string }; param_selection: string; causality_violations: number[]; search: Record<string, number>[] | null;
    walk_forward_windows: Record<string, number | string>[] | null; limitations: string[]; benchmark: { symbol: string } };
};
export type Trade = { id: number; entry_date: string; exit_date: string; side: string; quantity: number; entry_price: number; exit_price: number; commission: number; pnl: number; return_pct: number; bars_held: number; is_open: boolean };
