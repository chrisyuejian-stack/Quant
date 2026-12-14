// Mirrors docs/web_gui/protocol_types.ts (PROTOCOL v1)

export type JobStatus = 'queued' | 'running' | 'uploading' | 'done' | 'failed' | 'cancelled';
export type JobSource = 'gui' | 'github';

export interface JobSpec {
  job_id: string;
  author: string;
  strategy: string;
  start_date: string;
  end_date: string;
  initial_cash: number;
  benchmark?: string;
  price_mode?: 'open' | 'mid' | '10:30' | 'px_1030';
  params_override?: Record<string, unknown>;
  reconcile_against?: string | null;
  notes?: string;
}

export interface JobRecord extends JobSpec {
  source: JobSource;
  status: JobStatus;
  cancel_requested: boolean;
  github_path?: string | null;
  github_commit_sha?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AnnualMetric {
  strategy_pct: number;
  benchmark_pct: number;
  excess_pct: number;
  max_dd_pct: number;
}

export interface SegmentMetric {
  start: string;
  end: string;
  strategy_pct: number;
  benchmark_pct: number;
  max_dd_pct: number;
}

export interface TradeStats {
  count: number;
  total_fee: number;
  realized_pnl: number;
  buy_count: number;
  sell_count: number;
  error_count: number;
  warn_count: number;
}

export type FactorOverlayStatus = 'full' | 'partial' | 'unity_placeholder';

export interface ReconcileReport {
  passed?: boolean;
  verdict?: 'passed' | 'failed';
  tolerances?: {
    amount?: number;
    fee?: number;
    price_pct?: number;
    return_pp?: number;
  };
  run_dir?: string;
  ref_prefix?: string;
  signals?: Record<string, unknown> & {
    coverage_pct?: number;
    passed?: boolean;
  };
  transactions?: {
    ref_tx_count: number;
    local_tx_count: number;
    unique_ref_orders: number;
    unique_local_orders: number;
    matched_orders: number;
    recall_pct: number;
    precision_pct: number;
    mean_price_diff_pct: number | null;
    median_price_diff_pct: number | null;
    qty_match_rate?: number;
    max_qty_diff?: number;
    max_amount_diff?: number;
    max_fee_diff?: number;
    order_sequence_match?: boolean;
    passed?: boolean;
  };
  curve?: {
    common_days: number;
    local_total_return_pct: number | null;
    ref_total_return_pct: number | null;
    return_diff_pp: number | null;
    daily_return_corr: number | null;
    annualized_tracking_error_pct: number | null;
    calendar_coverage_pct?: number;
    calendar_match?: boolean;
    max_return_diff_pp?: number | null;
    max_benchmark_diff_pp?: number | null;
    passed?: boolean;
  };
}

export interface RunSummary {
  job_id: string;
  status: JobStatus;
  host?: string | null;
  pid?: number | null;
  code_sha?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  elapsed_seconds?: number | null;
  total_return_pct?: number | null;
  benchmark_return_pct?: number | null;
  excess_return_pct?: number | null;
  annualized_return_pct?: number | null;
  max_drawdown_pct?: number | null;
  max_drawdown_date?: string | null;
  calmar_ratio?: number | null;
  max_underwater_days?: number | null;
  sharpe_rf0?: number | null;
  sharpe_rf04?: number | null;
  final_value?: number | null;
  trading_days?: number | null;
  factor_overlay?: FactorOverlayStatus;
  price_sources?: string[];
  annualization_days?: number;
  risk_free_rate?: number;
  asset_groups?: Record<string, string[]>;
  strategy_meta?: Record<string, unknown>;
  annual?: Record<string, AnnualMetric>;
  segments?: Record<string, SegmentMetric>;
  trades?: TradeStats;
  reconcile?: ReconcileReport | null;
  artifact_files?: string[];
  error?: string | null;
  updated_at?: string;
}

export interface JobLiveSnapshot {
  job_id: string;
  seq: number;
  current_date: string | null;
  days_done: number;
  total_days: number;
  progress_pct: number;
  strategy_ret_pct: number;
  benchmark_ret_pct: number;
  max_dd_pct: number;
  trade_count: number;
  error_count: number;
  live_curve: [string, number, number, number][];
  log_tail: string;
  updated_at: string;
}

export interface RunnerStatus {
  runner_id: string;
  hostname?: string | null;
  status: 'idle' | 'running' | 'offline';
  online: boolean;
  current_job_id?: string | null;
  code_sha?: string | null;
  data_summary?: Record<string, unknown>;
  last_seen_at: string | null;
}

export interface RollingWindowHistogramBin {
  label: string;
  count: number;
  negative: boolean;
}

export interface RollingWindowExperience {
  window_days: number;
  count: number;
  win_rate_pct: number | null;
  median_pct: number | null;
  mean_pct: number | null;
  p05_pct: number | null;
  p25_pct: number | null;
  p75_pct: number | null;
  p95_pct: number | null;
  min_pct: number | null;
  min_start: string | null;
  min_end: string | null;
  max_pct: number | null;
  max_start: string | null;
  max_end: string | null;
  histogram?: RollingWindowHistogramBin[];
}

export interface DrawdownEpisode {
  peak_date: string;
  trough_date: string;
  recovery_date: string | null;
  depth_pct: number;
  peak_to_trough_days: number;
  underwater_days: number;
  recovered: boolean;
}

export interface MarketRegime {
  kind: 'bull' | 'bear';
  start_date: string;
  end_date: string;
  trading_days: number;
  strategy_pct: number;
  benchmark_pct: number;
  excess_pct: number;
  strategy_max_dd_pct: number;
}

export interface HoldingExperience {
  rolling_1y: RollingWindowExperience;
  rolling_6m: RollingWindowExperience;
  top_drawdowns: DrawdownEpisode[];
  regimes: MarketRegime[];
}

export interface CurveArtifact {
  job_id: string;
  dates: string[];
  strategy_ret: number[];
  benchmark_ret: number[];
  excess_ret: number[];
  drawdown: number[];
  total_value: number[];
  daily_buy: number[];
  daily_sell: number[];
  ref_strategy_ret?: (number | null)[];
  monthly_returns: { year: number; month: number; ret_pct: number }[];
  experience?: HoldingExperience;
}

export type PositionGroupingMode = 'custom_groups' | 'v219_sleeves' | 'by_asset' | 'by_asset_class';

export interface SleeveRiskEntry {
  name: string;
  avg_weight_pct: number;
  max_weight_pct: number;
  active_days: number;
  return_contrib_pct: number;
  risk_contrib_pct: number;
  dd_contrib_pct: number;
  standalone_ann_vol_pct: number;
}

export interface ConditionalCorrelationMatrix {
  labels: string[];
  normal: (number | null)[][];
  crisis: (number | null)[][];
  delta: (number | null)[][];
  crisis_days: number;
  crisis_threshold_pct: number | null;
}

export interface SleeveRiskAnalytics {
  max_dd_window: {
    peak_date: string;
    trough_date: string;
    depth_pct: number;
  };
  sleeves: SleeveRiskEntry[];
  correlation: ConditionalCorrelationMatrix;
}

export interface PositionsArtifact {
  job_id: string;
  grouping_mode?: PositionGroupingMode;
  dates: string[];
  categories: string[];
  weights: Record<string, number[]>;
  latest_snapshot: {
    date: string;
    code: string;
    name: string;
    category: string;
    shares: number;
    close: number;
    market_value: number;
    avg_cost: number;
    float_pnl: number;
    weight_pct: number;
  }[];
  risk_analytics?: SleeveRiskAnalytics;
}

export type SignalArtifactMode = 'record' | 'v219_kernel' | 'empty';

export interface CustomSignalSeries {
  label: string;
  values: (number | null)[];
}

export interface SignalsArtifact {
  job_id: string;
  mode?: SignalArtifactMode;
  rebalance_dates: string[];
  custom_series?: Record<string, CustomSignalSeries>;
  series: {
    total_pos: { raw: (number | null)[]; confirmed: (number | null)[] };
    smallcap: { raw: (number | null)[]; confirmed: (number | null)[] };
    active: { raw: (number | null)[]; confirmed: (number | null)[] };
  };
  stuck_spells: {
    series: string;
    start_date: string;
    end_date: string;
    periods: number;
    confirmed_val: number;
  }[];
  breaker_events: {
    date: string;
    code: string;
    reason: string;
  }[];
}

export interface TransactionsArtifact {
  job_id: string;
  summary: {
    total_count: number;
    buy_count: number;
    sell_count: number;
    total_fee: number;
    total_realized_pnl: number;
  };
  by_symbol: {
    code: string;
    name: string;
    asset_type: string;
    sell_count: number;
    realized_pnl: number;
    win_rate: number;
    total_fee: number;
  }[];
  items: {
    date: string;
    time: string;
    asset_type: string;
    code: string;
    name: string;
    side: string;
    shares: number;
    price: number;
    amount: number;
    realized_pnl: number;
    fee: number;
  }[];
}

export interface JobWithRun {
  job: JobRecord;
  run: RunSummary | null;
  live?: JobLiveSnapshot | null;
}

export interface OverviewResponse {
  runner: RunnerStatus;
  stats: {
    total: number;
    queued: number;
    running: number;
    uploading?: number;
    done: number;
    failed: number;
    cancelled?: number;
  };
  active_job: JobWithRun | null;
  recent_jobs: JobWithRun[];
}

export interface JobListResponse {
  items: JobWithRun[];
  total: number;
}

export interface StrategyPreset {
  id: string;
  name: string;
  description: string;
  spec: Partial<JobSpec>;
}

export interface StrategyParamField {
  key: string;
  label: string;
  type?: 'int' | 'float' | 'boolean' | 'string' | 'select';
  default?: number | boolean | string;
  placeholder?: string;
  options?: { label: string; value: string | number }[];
}

export interface StrategyItem {
  path: string;
  label: string;
  version?: string;
  track?: 'track1' | 'track2' | 'live_core' | 'factory' | 'vault';
  idea_group?: string;
  category?: string;
  description?: string;
  benchmark?: string;
  price_mode?: 'open' | 'mid' | '10:30' | 'px_1030';
  reconcile_against?: string | null;
  params?: StrategyParamField[];
  presets?: StrategyPreset[];
}

export interface StrategiesResponse {
  strategies: StrategyItem[];
  presets: StrategyPreset[];
}

export interface AlignedCurve {
  job_id: string;
  dates: string[];
  strategy_ret?: (number | null)[];
  benchmark_ret?: (number | null)[];
  excess_ret?: (number | null)[];
  drawdown?: (number | null)[];
  total_value?: (number | null)[];
  daily_buy?: (number | null)[];
  daily_sell?: (number | null)[];
  ref_strategy_ret?: (number | null)[];
  monthly_returns?: { year: number; month: number; ret_pct: number }[];
}

export interface CompareDiffEntry {
  key: string;
  values: Record<string, unknown>;
}

export interface CompareResponse {
  items: JobWithRun[];
  dates: string[];
  curves: Record<string, AlignedCurve | null>;
  params_diff: CompareDiffEntry[];
  spec_diff?: CompareDiffEntry[];
}

export type ArtifactFetchResult<T> =
  | { status: 'ready'; data: T }
  | { status: 'missing' }
  | { status: 'error'; message: string };

export type ReferenceGroup = 'CN' | 'GLOBAL';

export interface ReferenceIndexMeta {
  code: string;
  name: string;
  ticker: string;
  group: ReferenceGroup;
}

export interface ReferenceSeriesResponse extends ReferenceIndexMeta {
  points: [string, number][];
}

export interface SweepAxisSpec {
  key: string;
  values: (number | string | boolean)[];
}

export interface SweepCreateRequest {
  author?: string;
  strategy: string;
  start_date: string;
  end_date: string;
  initial_cash: number;
  benchmark?: string;
  price_mode?: 'open' | 'mid' | '10:30' | 'px_1030';
  reconcile_against?: string | null;
  base_params?: Record<string, unknown>;
  notes?: string;
  sweep_name?: string;
  axis_x: SweepAxisSpec;
  axis_y?: SweepAxisSpec;
}

export interface SweepCreateResponse {
  sweep_id: string;
  count: number;
  github_commit_sha?: string;
  job_ids: string[];
}

export interface PaperHolding {
  code: string;
  name: string;
  shares: number;
  closeable_shares: number;
  avg_cost: number;
  last_price: number;
  market_value: number;
  weight_pct: number;
  pnl: number;
  pnl_pct: number;
  exempt?: boolean;
  over_cap?: boolean;
  crowding_pct?: number | null;
}

export interface PaperHoldingCrowding {
  code: string;
  name: string;
  weight_pct: number;
  crowding_pct: number;
  level: 'cool' | 'warm' | 'hot';
  vol_multiple_20d_252d?: number | null;
}

export interface PaperHealthReport {
  // Optional fields allow previously persisted reports to remain readable.
  status?: 'green' | 'yellow' | 'red';
  label?: string;
  score?: number;
  reasons?: string[];
  ops_reasons?: string[];
  advisory_notes?: string[];
  regime_level?: 'calm' | 'warm' | 'hot';
  regime_label?: '平稳' | '偏热' | '过热';
  regime_notes?: string[];
  as_of?: string;
  ref_max_dd_pct?: number;
  current_dd_pct?: number;
  current_uw_days?: number;
  dd_headroom_ratio?: number;
  rolling_60d_sharpe?: number | null;
  rolling_1y_sharpe?: number | null;
  decay_slope_per_yr?: number | null;
  cusum_downward?: number | null;
  cusum_alert?: boolean;
  cusum_available?: boolean;
  cusum_mode?: string;
  portfolio_crowding_pct?: number | null;
  crowding_level?: 'cool' | 'warm' | 'hot' | 'unknown';
  holding_crowding?: PaperHoldingCrowding[];
  mean_pairwise_corr?: number | null;
  corr_is_fallback?: boolean;
  absorption_ratio?: number | null;
  absorption_zscore?: number | null;
  n_active_assets?: number;
  diversification_ratio?: number | null;
  dr_percentile?: number | null;
  realized_60d_vol_pct?: number | null;
  ref_ann_vol_pct?: number;
  vol_ratio?: number | null;
  premium_coverage_pct?: number;
  volume_coverage_pct?: number;
  weighted_premium_pct?: number | null;
  max_premium_pct?: number | null;
  max_premium_code?: string | null;
  portfolio_vol_multiple?: number | null;
  max_vol_multiple?: number | null;
  holding_volumes?: { code: string; vol_multiple_20d_252d: number | null }[];
}

export interface PaperTrade {
  date: string;
  time?: string;
  code: string;
  name?: string;
  side: 'buy' | 'sell';
  shares: number;
  price: number;
  amount: number;
  fee: number;
}

export interface NextOpenOrder {
  side: 'buy' | 'sell';
  code: string;
  name: string;
  shares: number;
  ref_price: number;
  est_amount: number;
  cur_weight_pct: number;
  target_weight_pct: number;
  post_trade_weight_pct?: number;
  strategy_target_weight_pct?: number | null;
  risk_flags?: string[];
}

export interface NextOpenRejectedOrder {
  code: string;
  name: string;
  side: string;
  reason: string;
}

export interface NextOpenPreview {
  next_trade_date?: string;
  signal_based_on?: string;
  calendar_verified?: boolean;
  calendar_source?: string;
  reference_price_mode?: string;
  execution_disclaimer?: string;
  order_count?: number;
  rejected_order_count?: number;
  rejected_orders?: NextOpenRejectedOrder[];
  est_buy_amount?: number;
  est_sell_amount?: number;
  orders: NextOpenOrder[];
  target_weights?: Record<string, number>;
  strategy_target_weights?: Record<string, number>;
  warnings?: string[];
  signal_logs?: string[];
  error?: string;
}

export interface PaperDataIndependence {
  status?: string;
  latest_verified_date?: string | null;
  latest_nav_date?: string | null;
  oldest_nav_date?: string | null;
  latest_domestic_nav_date?: string | null;
  oldest_domestic_nav_date?: string | null;
  latest_qdii_nav_date?: string | null;
  oldest_qdii_nav_date?: string | null;
  nav_draft_stage?: 'final_t_nav' | 'preliminary_t1_nav' | 'unknown' | string;
  verified_symbol_count?: number;
  verified_nav_symbol_count?: number;
  quarantined_symbol_count?: number;
  nav_quarantined_count?: number;
  nav_unverified_count?: number;
  updated_at_utc?: string;
}

export interface PaperPortfolio {
  portfolio_id: string;
  name: string;
  strategy: string;
  strategy_version: string;
  benchmark: string;
  start_date: string;
  initial_cash: number;
  params: Record<string, unknown>;
  enabled: boolean;
  status: 'active' | 'paused';
  last_trade_date: string | null;
  total_value: number | null;
  cash: number | null;
  total_return_pct: number | null;
  benchmark_return_pct: number | null;
  excess_return_pct: number | null;
  daily_return_pct: number | null;
  max_drawdown_pct: number | null;
  sharpe_rf0: number | null;
  sharpe_rf04: number | null;
  max_single_wt_pct: number | null;
  trade_count: number;
  holdings: PaperHolding[];
  recent_trades: PaperTrade[];
  curve: [string, number, number, number, number][]; // [date, total_value, strat_ret_pct, bench_ret_pct, dd_pct]
  meta: Record<string, unknown> & {
    health?: PaperHealthReport;
    next_open_preview?: NextOpenPreview;
    data_independence?: PaperDataIndependence;
  };
  updated_at: string;
  created_at: string;
}

export interface LiveQuote {
  code: string;
  name: string;
  price: number;
  prev_close: number;
  change_pct: number;
  quote_time: string;
}

export interface PaperQuotesResponse {
  quotes: Record<string, LiveQuote>;
  fetched_at: string;
}

export interface PaperCreateRequest {
  portfolio_id?: string;
  name: string;
  strategy: string;
  benchmark?: string;
  start_date: string;
  initial_cash: number;
  params?: Record<string, unknown>;
}

export interface PaperUpdateRequest {
  name?: string;
  strategy?: string;
  benchmark?: string;
  start_date?: string;
  initial_cash?: number;
  status?: 'active' | 'paused';
  params?: Record<string, unknown>;
}

export type MarketPhase =
  | 'pre_open'
  | 'auction'
  | 'trading'
  | 'lunch'
  | 'closed'
  | 'non_trading_day';

export type HoldingIntradayStatus =
  | 'normal'
  | 'halted_or_no_trade'
  | 'stale'
  | 'missing';

export interface TodayIndexPoint {
  key: string;
  code: string;
  name: string;
  group: 'equity' | 'bond' | 'commodity' | 'qdii';
  default_visible: boolean;
  prev_close: number;
  last: number;
  chg_pct: number;
  amount_yi: number | null;
  last_minute: string | null;
  pct: Array<number | null>;
  spark: number[];
}

export interface TodayHoldingItem {
  code: string;
  name: string;
  bucket: string;
  is_qdii: boolean;
  shares_sod: number;
  prev_close: number;
  last: number;
  chg_pct: number;
  weight_pct: number;
  contrib_pp: number;
  contrib_yuan: number;
  pnl_pct: number | null;
  status: HoldingIntradayStatus;
  last_minute: string | null;
  spark: number[];
}

export interface TodayBucketContrib {
  bucket: string;
  weight_pct: number;
  contrib_pp: number;
  contrib_yuan: number;
}

export interface TodayPortfolioSeries {
  portfolio_id: string;
  name: string;
  strategy: string;
  strategy_version: string;
  benchmark: string;
  basis: {
    holdings_as_of: string | null;
    mode: 'prev_close_holdings' | 'preview_adjusted' | 'reconstructed_from_trades';
    rebalance_today: boolean;
    cash_prev: number;
    cash_now: number;
    prev_value: number;
    settled_daily_return_pct: number | null;
    eod_reconcile_diff_pp: number | null;
    weighted_premium_pct: number | null;
    next_preview_order_count: number;
    next_preview_date: string | null;
    next_preview_stage: string | null;
  };
  pct: Array<number | null>;
  pct_pre_rebalance?: Array<number | null>;
  last_pct: number;
  last_value: number;
  intraday_pnl: number;
  high_pct: number | null;
  high_minute: string | null;
  low_pct: number | null;
  low_minute: string | null;
  coverage_pct: number;
  holdings: TodayHoldingItem[];
  bucket_contribs: TodayBucketContrib[];
  rebalance_orders_today: Array<{ side: 'buy' | 'sell'; code: string; name: string; shares: number }>;
  warnings: string[];
}

export interface SectorPulseItem {
  code: string;
  name: string;
  price: number;
  prev_close: number;
  chg_pct: number;
  amount_yi: number;
  held_by: string[];
}

export interface TodayMarketResponse {
  server_time: string;
  bjt_time: string;
  session_date: string;
  phase: MarketPhase;
  source: {
    primary: 'tencent' | 'sina' | 'mixed';
    degraded: boolean;
    errors: string[];
  };
  minutes: string[];
  indices: TodayIndexPoint[];
  sectors: SectorPulseItem[];
  portfolios: TodayPortfolioSeries[];
  extra_series: Record<
    string,
    {
      code: string;
      name: string;
      prev_close: number;
      last: number;
      chg_pct: number;
      pct: Array<number | null>;
    }
  >;
  stale: boolean;
  notes: string[];
}




