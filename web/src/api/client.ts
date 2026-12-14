import type {
  AlignedCurve,
  ArtifactFetchResult,
  CompareResponse,
  CurveArtifact,
  JobListResponse,
  JobLiveSnapshot,
  JobRecord,
  JobSpec,
  JobWithRun,
  OverviewResponse,
  PaperCreateRequest,
  PaperPortfolio,
  PaperQuotesResponse,
  PaperUpdateRequest,
  PositionsArtifact,
  ReferenceSeriesResponse,
  SignalsArtifact,
  StrategiesResponse,
  SweepCreateRequest,
  SweepCreateResponse,
  TodayMarketResponse,
  TransactionsArtifact,
} from '../types';
import v219Raw from '../mock/v219Data.json';

interface V219Fixture {
  curve: CurveArtifact;
  positions: PositionsArtifact;
  signals: SignalsArtifact;
  transactions: TransactionsArtifact;
  sample_logs: string;
}

const FIXTURE = v219Raw as unknown as V219Fixture;

const EXPLICIT_DEMO_MODE: boolean =
  typeof window !== 'undefined' &&
  new URLSearchParams(window.location.search).get('demo') === '1';

export function isDemoMode(): boolean {
  return EXPLICIT_DEMO_MODE;
}

// ---------- In-memory interactive demo store (ONLY active when URL explicitly requests ?demo=1) ----------
const demoJobs: JobWithRun[] = [
  {
    job: {
      job_id: '2026-12-06_002_confirm_fix_live',
      source: 'gui',
      author: 'User',
      strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
      start_date: '2023-01-03',
      end_date: '2026-08-14',
      initial_cash: 100000,
      benchmark: '000852.XSHG',
      price_mode: 'open',
      params_override: { defend_confirm_mode: 'any_lower', growth_min_score: 0.01 },
      reconcile_against: 'track1_live/backtests/v2.19',
      notes: '演示运行中任务：实时模拟 2s 净值生长与日志流',
      status: 'running',
      cancel_requested: false,
      created_at: new Date(Date.now() - 45_000).toISOString(),
      updated_at: new Date().toISOString(),
    },
    run: {
      job_id: '2026-12-06_002_confirm_fix_live',
      status: 'running',
      host: 'chenyuejians-Mac-mini',
      code_sha: '86a4a1d',
      started_at: new Date(Date.now() - 40_000).toISOString(),
    },
  },
  {
    job: {
      job_id: '2026-12-02_001_v219_reconcile',
      source: 'github',
      author: 'Gemini-Mac',
      strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
      start_date: '2023-01-03',
      end_date: '2026-08-14',
      initial_cash: 100000,
      benchmark: '000852.XSHG',
      price_mode: 'open',
      params_override: {},
      reconcile_against: 'track1_live/backtests/v2.19',
      notes: 'V2.19 全样本基线本地对账（真实 V2.19 数据样例）',
      status: 'done',
      cancel_requested: false,
      github_path: 'jobs/2026-12-02_001_v219_reconcile/spec.json',
      created_at: '2026-12-02T08:20:00Z',
      updated_at: '2026-12-06T14:30:00Z',
    },
    run: {
      job_id: '2026-12-02_001_v219_reconcile',
      status: 'done',
      host: 'chenyuejians-Mac-mini',
      code_sha: '50899b9',
      started_at: '2026-12-06T14:28:10Z',
      finished_at: '2026-12-06T14:29:52Z',
      elapsed_seconds: 102.4,
      total_return_pct: 85.74,
      benchmark_return_pct: 23.69,
      excess_return_pct: 50.17,
      annualized_return_pct: 18.82,
      max_drawdown_pct: -15.7,
      max_drawdown_date: '2024-09-13',
      sharpe_rf0: 1.04,
      sharpe_rf04: 0.831,
      final_value: 185740,
      trading_days: 876,
      annual: {
        '2023': { strategy_pct: 2.4, benchmark_pct: -6.3, excess_pct: 8.7, max_dd_pct: -9.5 },
        '2024': { strategy_pct: 10.5, benchmark_pct: 1.2, excess_pct: 9.3, max_dd_pct: -13.0 },
        '2025': { strategy_pct: 44.1, benchmark_pct: 27.5, excess_pct: 16.6, max_dd_pct: -13.2 },
        '2026': { strategy_pct: 13.8, benchmark_pct: 2.3, excess_pct: 11.5, max_dd_pct: -11.7 },
      },
      segments: {
        bear_2023_2024: { start: '2023-01-03', end: '2024-09-12', strategy_pct: -5.4, benchmark_pct: -30.4, max_dd_pct: -15.7 },
        bull_2024_2026: { start: '2024-09-13', end: '2026-08-14', strategy_pct: 97.8, benchmark_pct: 76.0, max_dd_pct: -13.2 },
      },
      trades: {
        count: 519,
        total_fee: 1949,
        realized_pnl: 85368,
        buy_count: 265,
        sell_count: 254,
        error_count: 32,
        warn_count: 14,
      },
      reconcile: {
        ref_prefix: 'track1_live/backtests/v2.19',
        signals: {
          common_rebalance_days: 176,
          raw_pos_match: '176/176',
          conf_pos_match: '176/176',
          raw_sc_match: '176/176',
          conf_sc_match: '176/176',
          raw_act_match: '176/176',
          conf_act_match: '176/176',
        },
        transactions: {
          ref_tx_count: 519,
          local_tx_count: 519,
          unique_ref_orders: 519,
          unique_local_orders: 519,
          matched_orders: 519,
          recall_pct: 100,
          precision_pct: 100,
          mean_price_diff_pct: 0.0,
          median_price_diff_pct: 0.0,
        },
        curve: {
          common_days: 876,
          local_total_return_pct: 85.74,
          ref_total_return_pct: 85.74,
          return_diff_pp: 0.0,
          daily_return_corr: 1.0,
          annualized_tracking_error_pct: 0.0,
        },
      },
      artifact_files: ['curve.json', 'positions.json', 'signals.json', 'transactions.json', 'log.txt'],
    },
  },
  {
    job: {
      job_id: '2026-12-06_001_v219_ab_confirm_fix',
      source: 'github',
      author: 'GPT',
      strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
      start_date: '2023-01-03',
      end_date: '2026-08-14',
      initial_cash: 100000,
      benchmark: '000852.XSHG',
      price_mode: 'open',
      params_override: { defend_confirm_mode: 'any_lower', sell_first_across_legs: true },
      reconcile_against: null,
      notes: '演示对照变体：用于展示 A/B 对比页面差异高亮与相对超额曲线',
      status: 'done',
      cancel_requested: false,
      created_at: '2026-12-06T12:00:00Z',
      updated_at: '2026-12-06T12:02:00Z',
    },
    run: {
      job_id: '2026-12-06_001_v219_ab_confirm_fix',
      status: 'done',
      host: 'chenyuejians-Mac-mini',
      code_sha: '86a4a1d',
      elapsed_seconds: 98.1,
      total_return_pct: 91.42,
      benchmark_return_pct: 23.69,
      excess_return_pct: 54.76,
      annualized_return_pct: 19.85,
      max_drawdown_pct: -12.94,
      max_drawdown_date: '2024-09-13',
      sharpe_rf0: 1.18,
      sharpe_rf04: 0.96,
      final_value: 191420,
      trading_days: 876,
      annual: {
        '2023': { strategy_pct: 4.1, benchmark_pct: -6.3, excess_pct: 10.4, max_dd_pct: -8.2 },
        '2024': { strategy_pct: 12.6, benchmark_pct: 1.2, excess_pct: 11.4, max_dd_pct: -11.4 },
        '2025': { strategy_pct: 44.8, benchmark_pct: 27.5, excess_pct: 17.3, max_dd_pct: -11.1 },
        '2026': { strategy_pct: 14.3, benchmark_pct: 2.3, excess_pct: 12.0, max_dd_pct: -9.8 },
      },
      segments: {
        bear_2023_2024: { start: '2023-01-03', end: '2024-09-12', strategy_pct: -1.9, benchmark_pct: -30.4, max_dd_pct: -12.94 },
        bull_2024_2026: { start: '2024-09-13', end: '2026-08-14', strategy_pct: 95.1, benchmark_pct: 76.0, max_dd_pct: -11.1 },
      },
      trades: {
        count: 542,
        total_fee: 2018,
        realized_pnl: 91210,
        buy_count: 274,
        sell_count: 268,
        error_count: 0,
        warn_count: 6,
      },
      reconcile: null,
      artifact_files: ['curve.json', 'positions.json', 'signals.json', 'transactions.json', 'log.txt'],
    },
  },
];

let demoLiveCursor = 90;
let demoSeq = 18;

const DEFAULT_STRATEGIES: StrategiesResponse = {
  strategies: [
    { path: 'track1_live/strategy/adaptive_satellite_v2.19.py', label: 'Adaptive Satellite V2.19 (Frozen Baseline)', version: 'v2.19' },
  ],
  presets: [
    {
      id: 'v219_full',
      name: 'V2.19 全样本对账',
      description: '2023-01-03 ~ 2026-08-14 · 开启聚宽官方逐笔对账',
      spec: {
        strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
        start_date: '2023-01-03',
        end_date: '2026-08-14',
        initial_cash: 100000,
        benchmark: '000852.XSHG',
        price_mode: 'open',
        reconcile_against: 'track1_live/backtests/v2.19',
        params_override: {},
      },
    },
    {
      id: 'bear_stress',
      name: '熊市下跌压力测试',
      description: '2023-01-03 ~ 2024-09-12 · 检验防守与最大回撤',
      spec: {
        strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
        start_date: '2023-01-03',
        end_date: '2024-09-12',
        initial_cash: 100000,
        benchmark: '000852.XSHG',
        price_mode: 'open',
        reconcile_against: null,
        params_override: {},
      },
    },
    {
      id: 'sim_period',
      name: '2026 模拟盘同期区间',
      description: '2026-01-05 ~ 2026-08-14 · 高频排查近期信号',
      spec: {
        strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
        start_date: '2026-01-05',
        end_date: '2026-08-14',
        initial_cash: 100000,
        benchmark: '000852.XSHG',
        price_mode: 'open',
        reconcile_against: null,
        params_override: {},
      },
    },
  ],
};

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (res.status === 204) {
    return null as T;
  }
  const ct = res.headers.get('content-type') || '';
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    if (ct.includes('application/json')) {
      const body = (await res.json()) as { error?: { message?: string } };
      if (body?.error?.message) msg = body.error.message;
    }
    throw new Error(msg);
  }
  if (!ct.includes('application/json')) {
    throw new Error('接口未返回 JSON（若已启用 Cloudflare Access，请刷新页面重新完成身份登录）');
  }
  return (await res.json()) as T;
}

function buildDemoLive(jobId: string): JobLiveSnapshot {
  const totalPts = FIXTURE.curve.dates.length;
  const target = demoJobs.find((j) => j.job.job_id === jobId);
  if (target && target.job.status === 'running') {
    demoLiveCursor = Math.min(totalPts - 1, demoLiveCursor + 6);
    demoSeq += 1;
    if (demoLiveCursor >= totalPts - 1) {
      demoLiveCursor = 40;
    }
  }
  const n = Math.min(demoLiveCursor, totalPts);
  const live_curve: [string, number, number, number][] = [];
  for (let i = 0; i < n; i += 2) {
    live_curve.push([
      FIXTURE.curve.dates[i],
      Number((FIXTURE.curve.strategy_ret[i] * 1.04).toFixed(2)),
      FIXTURE.curve.benchmark_ret[i],
      Number((FIXTURE.curve.drawdown[i] * 0.88).toFixed(2)),
    ]);
  }
  const last = live_curve[live_curve.length - 1] || ['2023-01-03', 0, 0, 0];
  const minDd = live_curve.reduce((m, p) => Math.min(m, p[3]), 0);
  const daysDone = Math.round((n / totalPts) * 876);
  const pct = Number(((n / totalPts) * 100).toFixed(1));
  const tailLines = [
    `${last[0]} 10:30:00 - INFO  - Adaptive Satellite V2.19 调仓日 | 执行日 ${last[0]}`,
    `${last[0]} 10:30:00 - INFO  - Layer1总仓位 | raw_position 76.0% | confirmed 76.0%`,
    `${last[0]} 10:30:00 - INFO  - Layer2A小盘权重 | raw_smallcap 50.0% | confirmed_smallcap 50.0%`,
    `${last[0]} 10:30:00 - INFO  - 成长腿动量排名完成 | 前二: 515880.XSHG / 159915.XSHE`,
    `${last[0]} 15:00:00 - INFO  - 收盘估值 | 累计收益 ${last[1]}% | 基准 ${last[2]}% | 最大回撤 ${minDd.toFixed(2)}%`,
  ].join('\n');

  return {
    job_id: jobId,
    seq: demoSeq,
    current_date: last[0],
    days_done: daysDone,
    total_days: 876,
    progress_pct: pct,
    strategy_ret_pct: last[1],
    benchmark_ret_pct: last[2],
    max_dd_pct: Number(minDd.toFixed(2)),
    trade_count: Math.round((n / totalPts) * 520),
    error_count: 0,
    live_curve,
    log_tail: tailLines,
    updated_at: new Date().toISOString(),
  };
}

export async function getOverview(): Promise<OverviewResponse> {
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<OverviewResponse>('/api/overview');
  }
  const active = demoJobs.find((j) => j.job.status === 'running') || null;
  if (active) {
    active.live = buildDemoLive(active.job.job_id);
  }
  return {
    runner: {
      runner_id: 'mac-mini-main',
      hostname: 'chenyuejians-Mac-mini',
      status: active ? 'running' : 'idle',
      online: true,
      current_job_id: active?.job.job_id || null,
      code_sha: '86a4a1d',
      data_summary: { trade_days: 1626, px_codes: 5542 },
      last_seen_at: new Date().toISOString(),
    },
    stats: {
      total: demoJobs.length,
      queued: demoJobs.filter((j) => j.job.status === 'queued').length,
      running: demoJobs.filter((j) => j.job.status === 'running').length,
      done: demoJobs.filter((j) => j.job.status === 'done').length,
      failed: demoJobs.filter((j) => j.job.status === 'failed').length,
    },
    active_job: active,
    recent_jobs: [...demoJobs],
  };
}

export interface JobsQuery {
  status?: string;
  author?: string;
  track?: 'track1' | 'track2' | 'live_core' | 'factory' | 'vault';
  q?: string;
  limit?: number;
  offset?: number;
}

export async function getJobsPage(params?: JobsQuery): Promise<JobListResponse> {
  if (!EXPLICIT_DEMO_MODE) {
    const sp = new URLSearchParams();
    if (params?.status) sp.set('status', params.status);
    if (params?.author) sp.set('author', params.author);
    if (params?.track) sp.set('track', params.track);
    if (params?.q) sp.set('q', params.q);
    if (params?.limit !== undefined) sp.set('limit', String(params.limit));
    if (params?.offset !== undefined) sp.set('offset', String(params.offset));
    const qs = sp.toString();
    return await fetchJson<JobListResponse>(qs ? `/api/jobs?${qs}` : '/api/jobs');
  }
  const matched = demoJobs.filter((item) => {
    if (params?.status && item.job.status !== params.status) return false;
    if (params?.author && item.job.author !== params.author) return false;
    if (params?.track === 'track1' && !item.job.strategy.startsWith('track1_live/')) return false;
    if (params?.track === 'track2' && !item.job.strategy.startsWith('track2_research/')) return false;
    if (params?.q) {
      const q = params.q.toLowerCase();
      const hay = `${item.job.job_id} ${item.job.strategy} ${item.job.notes || ''} ${item.job.author}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  const offset = params?.offset ?? 0;
  const limit = params?.limit ?? 50;
  return {
    items: matched.slice(offset, offset + limit),
    total: matched.length,
  };
}

export async function getJobs(params?: JobsQuery): Promise<JobWithRun[]> {
  const res = await getJobsPage(params);
  return res.items;
}

export async function getJobDetail(jobId: string): Promise<JobWithRun | null> {
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<JobWithRun>(`/api/jobs/${encodeURIComponent(jobId)}`);
  }
  const found = demoJobs.find((j) => j.job.job_id === jobId) || null;
  if (found && found.job.status === 'running') {
    found.live = buildDemoLive(jobId);
  }
  return found;
}

export async function getJobLive(jobId: string): Promise<JobLiveSnapshot | null> {
  if (!EXPLICIT_DEMO_MODE) {
    try {
      return await fetchJson<JobLiveSnapshot>(`/api/jobs/${encodeURIComponent(jobId)}/live`);
    } catch {
      return null;
    }
  }
  return buildDemoLive(jobId);
}

export function getArtifactUrl(jobId: string, name: string): string {
  return `/api/jobs/${encodeURIComponent(jobId)}/artifacts/${encodeURIComponent(name)}`;
}

export async function getArtifactState<T>(jobId: string, name: string): Promise<ArtifactFetchResult<T>> {
  if (!EXPLICIT_DEMO_MODE) {
    try {
      const res = await fetch(getArtifactUrl(jobId, name));
      if (res.status === 404) {
        return { status: 'missing' };
      }
      if (!res.ok) {
        return { status: 'error', message: `HTTP ${res.status}` };
      }
      if (name.endsWith('.json')) {
        return { status: 'ready', data: (await res.json()) as T };
      }
      return { status: 'ready', data: (await res.text()) as unknown as T };
    } catch (err) {
      return { status: 'error', message: (err as Error).message || '读取产物失败' };
    }
  }
  const demoVal = await getArtifact<T>(jobId, name);
  return demoVal !== null ? { status: 'ready', data: demoVal } : { status: 'missing' };
}

export async function getArtifact<T>(jobId: string, name: string): Promise<T | null> {
  if (!EXPLICIT_DEMO_MODE) {
    try {
      const res = await fetch(getArtifactUrl(jobId, name));
      if (!res.ok) return null;
      if (name.endsWith('.json')) return (await res.json()) as T;
      return (await res.text()) as unknown as T;
    } catch {
      return null;
    }
  }
  if (name === 'curve.json') {
    if (jobId === '2026-12-06_001_v219_ab_confirm_fix') {
      const factor = 1.066;
      const alt: CurveArtifact = {
        ...FIXTURE.curve,
        job_id: jobId,
        strategy_ret: FIXTURE.curve.strategy_ret.map((v, i) => Number((v * (1 + (factor - 1) * (i / FIXTURE.curve.dates.length)) + 1.2 * Math.sin(i / 25)).toFixed(2))),
        drawdown: FIXTURE.curve.drawdown.map((d) => Number((d * 0.82).toFixed(2))),
        ref_strategy_ret: undefined,
      };
      return alt as unknown as T;
    }
    return FIXTURE.curve as unknown as T;
  }
  if (name === 'positions.json') return FIXTURE.positions as unknown as T;
  if (name === 'signals.json') return FIXTURE.signals as unknown as T;
  if (name === 'transactions.json') return FIXTURE.transactions as unknown as T;
  if (name === 'log.txt') return FIXTURE.sample_logs as unknown as T;
  return null;
}

export async function getCompare(ids: string[]): Promise<CompareResponse> {
  const uniqueIds = Array.from(new Set(ids)).slice(0, 4);
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<CompareResponse>(
      `/api/compare?ids=${uniqueIds.map((x) => encodeURIComponent(x)).join(',')}`,
    );
  }
  const items = uniqueIds
    .map((id) => demoJobs.find((j) => j.job.job_id === id))
    .filter((x): x is JobWithRun => Boolean(x));
  const rawPairs = await Promise.all(
    uniqueIds.map(async (id) => [id, await getArtifact<CurveArtifact>(id, 'curve.json')] as const),
  );
  const dates = Array.from(new Set(rawPairs.flatMap(([, c]) => c?.dates || []))).sort();
  const curves: Record<string, AlignedCurve | null> = {};
  for (const [id, c] of rawPairs) {
    if (!c) {
      curves[id] = null;
      continue;
    }
    const idxMap = new Map(c.dates.map((d, i) => [d, i]));
    curves[id] = {
      job_id: id,
      dates,
      strategy_ret: dates.map((d) => (idxMap.has(d) ? c.strategy_ret[idxMap.get(d)!] : null)),
      benchmark_ret: dates.map((d) => (idxMap.has(d) ? c.benchmark_ret[idxMap.get(d)!] : null)),
      drawdown: dates.map((d) => (idxMap.has(d) ? c.drawdown[idxMap.get(d)!] : null)),
    };
  }
  const paramKeys = Array.from(new Set(items.flatMap((i) => Object.keys(i.job.params_override || {})))).sort();
  const params_diff = paramKeys
    .map((key) => ({
      key,
      values: Object.fromEntries(items.map((i) => [i.job.job_id, i.job.params_override?.[key] ?? null])),
    }))
    .filter((d) => new Set(Object.values(d.values).map((v) => JSON.stringify(v))).size > 1);
  return { items, dates, curves, params_diff, spec_diff: [] };
}

export async function getStrategies(): Promise<StrategiesResponse> {
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<StrategiesResponse>('/api/strategies');
  }
  return DEFAULT_STRATEGIES;
}

export async function createJob(spec: Omit<JobSpec, 'job_id'> & { job_id?: string }): Promise<{ job: JobRecord }> {
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<{ job: JobRecord }>('/api/jobs', {
      method: 'POST',
      body: JSON.stringify(spec),
    });
  }
  const now = new Date();
  const ymd = now.toISOString().slice(0, 10);
  const slug = (spec.notes || 'manual').replace(/[^a-zA-Z0-9]+/g, '_').slice(0, 18) || 'run';
  const jobId = spec.job_id?.trim() || `${ymd}_${String(demoJobs.length + 1).padStart(3, '0')}_${slug}`;
  const rec: JobRecord = {
    job_id: jobId,
    source: 'gui',
    author: spec.author || 'User',
    strategy: spec.strategy,
    start_date: spec.start_date,
    end_date: spec.end_date,
    initial_cash: spec.initial_cash,
    benchmark: spec.benchmark || '000852.XSHG',
    price_mode: spec.price_mode || 'open',
    params_override: spec.params_override || {},
    reconcile_against: spec.reconcile_against || null,
    notes: spec.notes || '',
    status: 'queued',
    cancel_requested: false,
    github_path: `jobs/${jobId}/spec.json`,
    created_at: now.toISOString(),
    updated_at: now.toISOString(),
  };
  demoJobs.unshift({ job: rec, run: null });
  return { job: rec };
}

export async function cancelJob(jobId: string): Promise<void> {
  if (!EXPLICIT_DEMO_MODE) {
    await fetchJson(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' });
    return;
  }
  const found = demoJobs.find((j) => j.job.job_id === jobId);
  if (found) {
    found.job.cancel_requested = true;
    found.job.status = 'cancelled';
    found.job.updated_at = new Date().toISOString();
  }
}

export async function createSweep(payload: SweepCreateRequest): Promise<SweepCreateResponse> {
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<SweepCreateResponse>('/api/sweeps', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }
  const sweepId = `swp_demo_${Date.now().toString(16).slice(-6)}`;
  return { sweep_id: sweepId, count: 0, job_ids: [] };
}

export async function triggerSync(): Promise<void> {
  if (!EXPLICIT_DEMO_MODE) {
    await fetchJson('/api/sync', { method: 'POST' });
  }
}

const referenceCache = new Map<string, Promise<ReferenceSeriesResponse>>();

export async function getReferenceIndex(code: string): Promise<ReferenceSeriesResponse> {
  const key = code.trim().toUpperCase();
  const cached = referenceCache.get(key);
  if (cached) return cached;

  const task = (async (): Promise<ReferenceSeriesResponse> => {
    if (!EXPLICIT_DEMO_MODE) {
      return await fetchJson<ReferenceSeriesResponse>(
        `/api/market/reference?code=${encodeURIComponent(key)}`,
      );
    }
    // Demo mode (?demo=1) synthetic reference series aligned to FIXTURE.curve.dates
    const dates = FIXTURE.curve.dates;
    const driftByCode: Record<string, [number, number]> = {
      CSI300: [0.00012, 0.85],
      CSI500: [0.00018, 0.95],
      CSI1000: [0.00024, 1.0],
      SSE50: [0.00008, 0.75],
      SPX: [0.00068, 0.65],
      NDX: [0.00092, 0.82],
      HSI: [0.00015, 0.9],
    };
    const [drift, beta] = driftByCode[key] || [0.0004, 0.75];
    let px = 1000;
    const points: [string, number][] = dates.map((d, i) => {
      const bmPrev = i > 0 ? 1 + FIXTURE.curve.benchmark_ret[i - 1] / 100 : 1;
      const bmCur = 1 + FIXTURE.curve.benchmark_ret[i] / 100;
      const r = (bmCur / bmPrev - 1) * beta * 0.45 + drift + 0.002 * Math.sin(i / 17);
      px = px * (1 + r);
      return [d, Number(px.toFixed(2))];
    });
    return {
      code: key,
      name: key,
      ticker: key,
      group: ['CSI300', 'CSI500', 'CSI1000', 'SSE50', 'SSEC', 'CHINEXT', 'STAR50'].includes(key)
        ? 'CN'
        : 'GLOBAL',
      points,
    };
  })().catch((err) => {
    referenceCache.delete(key);
    throw err;
  });

  referenceCache.set(key, task);
  return task;
}

// ---------- Shadow Paper-Trading APIs ----------
const demoPaperPortfolios: PaperPortfolio[] = [
  {
    portfolio_id: 'paper_v121_agg_100k',
    name: 'TriLeg V1.2.1 Agg 激进实盘影子 (10万)',
    strategy: 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
    strategy_version: 'TriLeg ETF V1.2.1 Agg (10/60/30 Trend-Led)',
    benchmark: '000300.XSHG',
    start_date: '2026-01-05',
    initial_cash: 100000,
    params: {
      w_core: 0.1,
      w_tsmom: 0.6,
      w_sector: 0.3,
      portfolio_max_single_etf: 0.28,
      qdii_soft_cap: 3.0,
      qdii_hard_halt: 6.0,
    },
    enabled: true,
    status: 'active',
    last_trade_date: '2026-12-09',
    total_value: 109928.2,
    cash: 4928.2,
    total_return_pct: 9.93,
    benchmark_return_pct: 4.12,
    excess_return_pct: 5.58,
    daily_return_pct: 0.41,
    max_drawdown_pct: -3.28,
    sharpe_rf0: 2.08,
    sharpe_rf04: 1.44,
    max_single_wt_pct: 25.8,
    trade_count: 24,
    holdings: [
      {
        code: '518880.XSHG',
        name: '黄金ETF',
        shares: 4700,
        closeable_shares: 4700,
        avg_cost: 5.75,
        last_price: 6.01,
        market_value: 28247,
        weight_pct: 25.7,
        pnl: 1222,
        pnl_pct: 4.52,
        exempt: false,
        over_cap: false,
        crowding_pct: 74.2,
      },
      {
        code: '511010.XSHG',
        name: '国债ETF',
        shares: 260,
        closeable_shares: 260,
        avg_cost: 114.2,
        last_price: 116.4,
        market_value: 30264,
        weight_pct: 27.53,
        pnl: 572,
        pnl_pct: 1.93,
        exempt: true,
        over_cap: false,
        crowding_pct: 41.5,
      },
      {
        code: '513100.XSHG',
        name: '纳指ETF',
        shares: 15200,
        closeable_shares: 15200,
        avg_cost: 1.54,
        last_price: 1.65,
        market_value: 25080,
        weight_pct: 22.81,
        pnl: 1672,
        pnl_pct: 7.14,
        exempt: false,
        over_cap: false,
        crowding_pct: 63.8,
      },
      {
        code: '510880.XSHG',
        name: '红利ETF',
        shares: 6600,
        closeable_shares: 6600,
        avg_cost: 3.12,
        last_price: 3.244,
        market_value: 21409,
        weight_pct: 19.48,
        pnl: 818.4,
        pnl_pct: 3.97,
        exempt: false,
        over_cap: false,
        crowding_pct: 52.0,
      },
    ],
    recent_trades: [
      {
        date: '2026-12-08',
        time: '09:30:00',
        code: '518880.XSHG',
        name: '黄金ETF',
        side: 'buy',
        shares: 500,
        price: 5.98,
        amount: 2990,
        fee: 5,
      },
      {
        date: '2026-12-01',
        time: '09:30:00',
        code: '510880.XSHG',
        name: '红利ETF',
        side: 'sell',
        shares: 600,
        price: 3.19,
        amount: 1914,
        fee: 5,
      },
    ],
    curve: [
      ['2026-01-05', 100000, 0, 0, 0],
      ['2026-03-31', 103120, 3.12, 1.4, -1.2],
      ['2026-06-30', 104960, 4.96, 2.05, -2.6],
      ['2026-09-30', 107640, 7.64, 3.3, -1.1],
      ['2026-12-09', 109928.2, 9.93, 4.12, -0.4],
    ],
    meta: {
      hard_cap_pct: 28.0,
      invested_pct: 95.52,
      cash_pct: 4.48,
      trading_days: 225,
      health: {
        status: 'green',
        label: '健康',
        score: 96,
        reasons: ['回撤余量、单票硬顶、持仓拥挤度与跨资产分散度均处于健康区间'],
        as_of: '2026-12-09',
        ref_max_dd_pct: -6.07,
        current_dd_pct: -0.4,
        current_uw_days: 2,
        dd_headroom_ratio: 0.07,
        rolling_60d_sharpe: 1.85,
        rolling_1y_sharpe: null,
        decay_slope_per_yr: null,
        cusum_downward: 0,
        cusum_alert: false,
        portfolio_crowding_pct: 58.1,
        crowding_level: 'cool',
        holding_crowding: [
          { code: '518880.XSHG', name: '黄金ETF', weight_pct: 25.7, crowding_pct: 74.2, level: 'warm' },
          { code: '513100.XSHG', name: '纳指ETF', weight_pct: 22.81, crowding_pct: 63.8, level: 'cool' },
          { code: '510880.XSHG', name: '红利ETF', weight_pct: 19.48, crowding_pct: 52.0, level: 'cool' },
          { code: '511010.XSHG', name: '国债ETF', weight_pct: 27.53, crowding_pct: 41.5, level: 'cool' },
        ],
        mean_pairwise_corr: 0.14,
        absorption_ratio: 0.41,
        absorption_zscore: 0.22,
        n_active_assets: 4,
      },
    },
    updated_at: new Date().toISOString(),
    created_at: '2026-01-05T09:00:00Z',
  },
];

export async function getPaperPortfolios(): Promise<PaperPortfolio[]> {
  if (!EXPLICIT_DEMO_MODE) {
    const res = await fetchJson<{ portfolios: PaperPortfolio[] }>('/api/paper/portfolios');
    return res.portfolios || [];
  }
  return [...demoPaperPortfolios];
}

export async function getPaperPortfolio(portfolioId: string): Promise<PaperPortfolio> {
  if (!EXPLICIT_DEMO_MODE) {
    const res = await fetchJson<{ portfolio: PaperPortfolio }>(
      `/api/paper/portfolios/${encodeURIComponent(portfolioId)}`,
    );
    return res.portfolio;
  }
  const found = demoPaperPortfolios.find((p) => p.portfolio_id === portfolioId) || demoPaperPortfolios[0];
  return found;
}

export async function createPaperPortfolio(payload: PaperCreateRequest): Promise<PaperPortfolio> {
  if (!EXPLICIT_DEMO_MODE) {
    const res = await fetchJson<{ portfolio: PaperPortfolio }>('/api/paper/portfolios', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    return res.portfolio;
  }
  const created: PaperPortfolio = {
    ...demoPaperPortfolios[0],
    portfolio_id: payload.portfolio_id || `paper_demo_${Date.now().toString(16).slice(-6)}`,
    name: payload.name,
    strategy: payload.strategy,
    benchmark: payload.benchmark || '000300.XSHG',
    start_date: payload.start_date,
    initial_cash: payload.initial_cash,
    params: payload.params || {},
    updated_at: new Date().toISOString(),
    created_at: new Date().toISOString(),
  };
  demoPaperPortfolios.unshift(created);
  return created;
}

export async function updatePaperPortfolio(
  portfolioId: string,
  patch: PaperUpdateRequest,
): Promise<PaperPortfolio> {
  if (!EXPLICIT_DEMO_MODE) {
    const res = await fetchJson<{ portfolio: PaperPortfolio }>(
      `/api/paper/portfolios/${encodeURIComponent(portfolioId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(patch),
      },
    );
    return res.portfolio;
  }
  const found = demoPaperPortfolios.find((p) => p.portfolio_id === portfolioId);
  if (found) {
    if (patch.name !== undefined) found.name = patch.name;
    if (patch.strategy !== undefined) found.strategy = patch.strategy;
    if (patch.benchmark !== undefined) found.benchmark = patch.benchmark;
    if (patch.start_date !== undefined) found.start_date = patch.start_date;
    if (patch.initial_cash !== undefined) found.initial_cash = patch.initial_cash;
    if (patch.status !== undefined) {
      found.status = patch.status;
      found.enabled = patch.status === 'active';
    }
    if (patch.params !== undefined) found.params = patch.params;
  }
  return found || demoPaperPortfolios[0];
}

export async function refreshPaperPortfolio(portfolioId: string): Promise<void> {
  if (!EXPLICIT_DEMO_MODE) {
    await fetchJson(`/api/paper/portfolios/${encodeURIComponent(portfolioId)}/refresh`, {
      method: 'POST',
    });
  }
}

export async function deletePaperPortfolio(portfolioId: string): Promise<void> {
  if (!EXPLICIT_DEMO_MODE) {
    await fetchJson(`/api/paper/portfolios/${encodeURIComponent(portfolioId)}`, {
      method: 'DELETE',
    });
    return;
  }
  const idx = demoPaperPortfolios.findIndex((p) => p.portfolio_id === portfolioId);
  if (idx >= 0) demoPaperPortfolios.splice(idx, 1);
}

export async function getLivePaperQuotes(codes: string[]): Promise<PaperQuotesResponse> {
  const uniq = Array.from(new Set(codes.map((c) => c.trim().toUpperCase()).filter(Boolean)));
  if (!uniq.length) return { quotes: {}, fetched_at: new Date().toISOString() };
  if (!EXPLICIT_DEMO_MODE) {
    return await fetchJson<PaperQuotesResponse>(
      `/api/paper/quotes?codes=${encodeURIComponent(uniq.join(','))}`,
    );
  }
  const quotes: PaperQuotesResponse['quotes'] = {};
  uniq.forEach((c, idx) => {
    const base = demoPaperPortfolios[0].holdings.find((h) => h.code === c)?.last_price ?? 1.0;
    const chg = Number((((idx % 3) - 1) * 0.45 + 0.28).toFixed(2));
    quotes[c] = {
      code: c,
      name: demoPaperPortfolios[0].holdings.find((h) => h.code === c)?.name ?? c,
      price: Number((base * (1 + chg / 100)).toFixed(4)),
      prev_close: base,
      change_pct: chg,
      quote_time: new Date().toISOString().slice(11, 19),
    };
  });
  return { quotes, fetched_at: new Date().toISOString() };
}

export async function getTodayMarket(opts?: {
  portfolios?: string[];
  extraCodes?: string[];
  date?: string;
}): Promise<TodayMarketResponse> {
  if (!EXPLICIT_DEMO_MODE) {
    const qs = new URLSearchParams();
    if (opts?.portfolios?.length) qs.set('portfolios', opts.portfolios.join(','));
    if (opts?.extraCodes?.length) qs.set('extra_codes', opts.extraCodes.join(','));
    if (opts?.date) qs.set('date', opts.date);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return await fetchJson<TodayMarketResponse>(`/api/market/today${suffix}`);
  }

  // Realistic offline demo fixture (?demo=1)
  const minutes: string[] = [];
  for (let m = 570; m <= 690; m++) {
    minutes.push(`${String(Math.floor(m / 60)).padStart(2, '0')}${String(m % 60).padStart(2, '0')}`);
  }
  for (let m = 780; m <= 900; m++) {
    minutes.push(`${String(Math.floor(m / 60)).padStart(2, '0')}${String(m % 60).padStart(2, '0')}`);
  }
  const wave = (amp: number, drift: number) =>
    minutes.map((_, i) =>
      Number((drift * (i / 241) + Math.sin(i / 18) * amp + Math.cos(i / 7) * (amp * 0.25)).toFixed(3)),
    );
  const csi300Pct = wave(0.35, -0.78);
  const csi1000Pct = wave(0.55, -1.24);
  const goldPct = wave(0.22, 1.18);
  const bondPct = wave(0.05, 0.22);
  const aggPct = wave(0.18, 0.34);
  const safePct = wave(0.11, 0.19);
  const spark = (arr: number[]) => arr.filter((_, i) => i % 8 === 0);

  return {
    server_time: new Date().toISOString(),
    bjt_time: '2026-12-14 15:00:00',
    session_date: '2026-12-14',
    phase: 'closed',
    source: { primary: 'tencent', degraded: false, errors: [] },
    minutes,
    indices: [
      { key: 'CSI300', code: '000300.XSHG', name: '沪深300', group: 'equity', default_visible: true, prev_close: 3989.75, last: 3958.63, chg_pct: -0.78, amount_yi: 2840.5, last_minute: '1500', pct: csi300Pct, spark: spark(csi300Pct) },
      { key: 'CSI1000', code: '000852.XSHG', name: '中证1000', group: 'equity', default_visible: true, prev_close: 6120.4, last: 6044.5, chg_pct: -1.24, amount_yi: 3120.2, last_minute: '1500', pct: csi1000Pct, spark: spark(csi1000Pct) },
      { key: 'GOLD', code: '518880.XSHG', name: '黄金ETF', group: 'commodity', default_visible: false, prev_close: 6.047, last: 6.118, chg_pct: 1.18, amount_yi: 18.6, last_minute: '1500', pct: goldPct, spark: spark(goldPct) },
      { key: 'BOND10Y', code: '511260.XSHG', name: '十年国债', group: 'bond', default_visible: false, prev_close: 134.5, last: 134.8, chg_pct: 0.22, amount_yi: 9.4, last_minute: '1500', pct: bondPct, spark: spark(bondPct) },
    ],
    sectors: [
      { code: '512400.XSHG', name: '有色', price: 1.18, prev_close: 1.16, chg_pct: 1.72, amount_yi: 6.2, held_by: ['V1.2.1 Agg'] },
      { code: '510880.XSHG', name: '红利', price: 3.12, prev_close: 3.10, chg_pct: 0.65, amount_yi: 5.4, held_by: [] },
      { code: '512480.XSHG', name: '半导体', price: 0.98, prev_close: 0.995, chg_pct: -1.51, amount_yi: 18.9, held_by: [] },
    ],
    portfolios: [
      {
        portfolio_id: 'paper_v121_agg_250k',
        name: 'TriLeg V1.2.1 Agg (激进)',
        strategy: 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
        strategy_version: 'v1.2.1_agg',
        benchmark: '000300.XSHG',
        basis: {
          holdings_as_of: '2026-12-11',
          mode: 'prev_close_holdings',
          rebalance_today: false,
          cash_prev: 1850,
          cash_now: 1850,
          prev_value: 106037.77,
          settled_daily_return_pct: null,
          eod_reconcile_diff_pp: null,
          weighted_premium_pct: 0.42,
          next_preview_order_count: 0,
          next_preview_date: '2026-12-15',
          next_preview_stage: 'final_t_nav',
        },
        pct: aggPct,
        last_pct: 0.34,
        last_value: 106398.3,
        intraday_pnl: 360.53,
        high_pct: 0.49,
        high_minute: '1422',
        low_pct: -0.08,
        low_minute: '0944',
        coverage_pct: 100,
        holdings: [
          { code: '518880.XSHG', name: '黄金ETF', bucket: '黄金/商品', is_qdii: false, shares_sod: 3200, prev_close: 6.047, last: 6.118, chg_pct: 1.18, weight_pct: 18.4, contrib_pp: 0.214, contrib_yuan: 227.2, pnl_pct: 14.2, status: 'normal', last_minute: '1500', spark: spark(goldPct) },
          { code: '511260.XSHG', name: '十年国债', bucket: '债券/现金', is_qdii: false, shares_sod: 220, prev_close: 134.5, last: 134.8, chg_pct: 0.22, weight_pct: 27.9, contrib_pp: 0.062, contrib_yuan: 66.0, pnl_pct: 3.1, status: 'normal', last_minute: '1500', spark: spark(bondPct) },
        ],
        bucket_contribs: [
          { bucket: '黄金/商品', weight_pct: 18.4, contrib_pp: 0.214, contrib_yuan: 227.2 },
          { bucket: '债券/现金', weight_pct: 52.1, contrib_pp: 0.082, contrib_yuan: 87.0 },
        ],
        rebalance_orders_today: [],
        warnings: [],
      },
      {
        portfolio_id: 'paper_v121_safe_250k',
        name: 'TriLeg V1.2.1 Safe (稳健)',
        strategy: 'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py',
        strategy_version: 'v1.2.1_safe',
        benchmark: '000300.XSHG',
        basis: {
          holdings_as_of: '2026-12-11',
          mode: 'prev_close_holdings',
          rebalance_today: false,
          cash_prev: 2100,
          cash_now: 2100,
          prev_value: 104251.68,
          settled_daily_return_pct: null,
          eod_reconcile_diff_pp: null,
          weighted_premium_pct: 0.28,
          next_preview_order_count: 0,
          next_preview_date: '2026-12-15',
          next_preview_stage: 'final_t_nav',
        },
        pct: safePct,
        last_pct: 0.19,
        last_value: 104449.76,
        intraday_pnl: 198.08,
        high_pct: 0.27,
        high_minute: '1418',
        low_pct: -0.03,
        low_minute: '0941',
        coverage_pct: 100,
        holdings: [
          { code: '518880.XSHG', name: '黄金ETF', bucket: '黄金/商品', is_qdii: false, shares_sod: 2100, prev_close: 6.047, last: 6.118, chg_pct: 1.18, weight_pct: 12.3, contrib_pp: 0.143, contrib_yuan: 149.1, pnl_pct: 14.2, status: 'normal', last_minute: '1500', spark: spark(goldPct) },
          { code: '511260.XSHG', name: '十年国债', bucket: '债券/现金', is_qdii: false, shares_sod: 260, prev_close: 134.5, last: 134.8, chg_pct: 0.22, weight_pct: 33.5, contrib_pp: 0.075, contrib_yuan: 78.0, pnl_pct: 3.1, status: 'normal', last_minute: '1500', spark: spark(bondPct) },
        ],
        bucket_contribs: [
          { bucket: '黄金/商品', weight_pct: 12.3, contrib_pp: 0.143, contrib_yuan: 149.1 },
          { bucket: '债券/现金', weight_pct: 64.0, contrib_pp: 0.075, contrib_yuan: 78.0 },
        ],
        rebalance_orders_today: [],
        warnings: [],
      },
    ],
    extra_series: {},
    stale: false,
    notes: ['演示模式样例数据'],
  };
}

