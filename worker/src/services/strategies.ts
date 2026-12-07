import type { Env } from '../env';
import { GitHubClient } from './github';

export interface StrategyInfo {
  path: string;
  label: string;
  version?: string;
}

export interface StrategyPreset {
  id: string;
  name: string;
  description: string;
  spec: {
    strategy: string;
    start_date: string;
    end_date: string;
    initial_cash: number;
    benchmark: string;
    price_mode: 'open' | 'mid';
    reconcile_against: string | null;
    params_override: Record<string, unknown>;
  };
}

export interface StrategiesResponse {
  strategies: StrategyInfo[];
  presets: StrategyPreset[];
}

/** 与前端新建任务抽屉一致的推荐模板。 */
const PRESETS: StrategyPreset[] = [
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
];

const TTL_MS = 5 * 60 * 1000;

let cache: { expires: number; body: StrategiesResponse } | null = null;

function isListedStrategy(path: string): boolean {
  if (path.includes('..')) return false;
  if (/^track1_live\/strategy\/[^/]+\.py$/.test(path)) return true;
  return /^track2_research\/(?:.+\/)?strategy[^/]*\.py$/.test(path);
}

function labelFor(path: string): { label: string; version?: string } {
  if (path === 'track1_live/strategy/adaptive_satellite_v2.19.py') {
    return { label: 'Adaptive Satellite V2.19 (Frozen Baseline)', version: 'v2.19' };
  }
  const file = path.split('/').pop()?.replace(/\.py$/, '') ?? path;
  const version = file.match(/v\d+(?:\.\d+)+/i)?.[0];
  const label = file.replace(/_/g, ' ');
  return version ? { label, version } : { label };
}

async function loadStrategies(env: Env): Promise<StrategiesResponse> {
  const gh = GitHubClient.fromEnv(env);
  const tree = await gh.getTree('main');
  const strategies = (tree?.entries ?? [])
    .map((entry) => entry.path)
    .filter(isListedStrategy)
    .sort()
    .map((path) => ({ path, ...labelFor(path) }));
  return { strategies, presets: PRESETS };
}

export async function getStrategies(env: Env): Promise<StrategiesResponse> {
  const now = Date.now();
  if (cache && cache.expires > now) return cache.body;
  try {
    const body = await loadStrategies(env);
    cache = { expires: now + TTL_MS, body };
    return body;
  } catch (err) {
    if (cache) return cache.body;
    throw err;
  }
}
