import type { MarketPhase, TodayMarketResponse, TodayPortfolioSeries } from '../types';

const REAL_STORAGE_PREFIX = 'quant_real_reconcile_v1:';

export interface SavedRealAccount {
  portfolioId: string;
  cash: number;
  holdings: Array<{ code: string; name?: string; shares: number }>;
}

export interface LocalRealSynthesis {
  portfolioId: string;
  prevValue: number;
  lastValue: number;
  intradayPnl: number;
  lastPct: number;
  pct: Array<number | null>;
  holdingCount: number;
}

/** Read local RealAccountReconciler holdings from browser localStorage (never uploaded) */
export function loadSavedRealAccount(portfolioId: string): SavedRealAccount | null {
  if (typeof window === 'undefined' || !portfolioId) return null;
  try {
    const raw = window.localStorage.getItem(`${REAL_STORAGE_PREFIX}${portfolioId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as {
      cash?: number | string;
      holdings?: Array<{ code?: string; name?: string; shares?: number | string }>;
    };
    const cash = Number(parsed?.cash ?? 0);
    const holdings = Array.isArray(parsed?.holdings)
      ? parsed.holdings
          .map((h) => ({
            code: String(h?.code || '').trim().toUpperCase(),
            name: h?.name ? String(h.name) : undefined,
            shares: Math.max(0, Math.floor(Number(h?.shares ?? 0))),
          }))
          .filter((h) => h.code && h.shares > 0)
      : [];
    if (holdings.length === 0 && cash <= 0) return null;
    return { portfolioId, cash: Number.isFinite(cash) && cash > 0 ? cash : 0, holdings };
  } catch {
    return null;
  }
}

/** Collect all unique real-account codes stored across given portfolioIds */
export function collectSavedRealCodes(portfolioIds: string[]): string[] {
  const out = new Set<string>();
  for (const pid of portfolioIds) {
    const acc = loadSavedRealAccount(pid);
    if (!acc) continue;
    for (const h of acc.holdings) out.add(h.code);
  }
  return Array.from(out).slice(0, 12);
}

/** Synthesize local real account 242-min curve client-side from extra_series + index series */
export function synthesizeLocalRealAccount(
  acc: SavedRealAccount,
  data: TodayMarketResponse,
): LocalRealSynthesis | null {
  if (!acc || (acc.holdings.length === 0 && acc.cash <= 0)) return null;
  const n = data.minutes.length;
  const seriesLookup = new Map<
    string,
    { prev_close: number; last: number; pct: Array<number | null> }
  >();
  for (const [k, v] of Object.entries(data.extra_series || {})) {
    seriesLookup.set(k.toUpperCase(), v);
  }
  for (const idx of data.indices || []) {
    if (!seriesLookup.has(idx.code.toUpperCase())) {
      seriesLookup.set(idx.code.toUpperCase(), idx);
    }
  }

  let prevValue = acc.cash;
  let lastIdx = -1;
  for (const h of acc.holdings) {
    const s = seriesLookup.get(h.code);
    if (!s || s.prev_close <= 0) continue;
    prevValue += h.shares * s.prev_close;
    for (let i = s.pct.length - 1; i >= 0; i--) {
      if (s.pct[i] !== null) {
        if (i > lastIdx) lastIdx = i;
        break;
      }
    }
  }
  if (prevValue <= 0) return null;

  const pct: Array<number | null> = new Array(n).fill(null);
  let lastValue = acc.cash;
  if (lastIdx >= 0) {
    for (let t = 0; t <= lastIdx; t++) {
      let vt = acc.cash;
      for (const h of acc.holdings) {
        const s = seriesLookup.get(h.code);
        if (!s || s.prev_close <= 0) continue;
        let pPct = 0;
        if (s.pct[t] !== null) {
          pPct = s.pct[t]!;
        } else {
          for (let k = t - 1; k >= 0; k--) {
            if (s.pct[k] !== null) {
              pPct = s.pct[k]!;
              break;
            }
          }
        }
        vt += h.shares * s.prev_close * (1 + pPct / 100);
      }
      pct[t] = Number((((vt - prevValue) / prevValue) * 100).toFixed(3));
      if (t === lastIdx) lastValue = vt;
    }
  } else {
    for (const h of acc.holdings) {
      const s = seriesLookup.get(h.code);
      if (!s || s.prev_close <= 0) continue;
      lastValue += h.shares * s.last;
    }
  }

  const intradayPnl = lastValue - prevValue;
  const lastPct = Number(((intradayPnl / prevValue) * 100).toFixed(2));
  return {
    portfolioId: acc.portfolioId,
    prevValue: Number(prevValue.toFixed(2)),
    lastValue: Number(lastValue.toFixed(2)),
    intradayPnl: Number(intradayPnl.toFixed(2)),
    lastPct,
    pct,
    holdingCount: acc.holdings.length,
  };
}

export function getPhaseMeta(phase: MarketPhase, sessionDate: string): {
  label: string;
  shortLabel: string;
  cls: 'live' | 'warn' | 'idle';
  pollMs: number;
} {
  switch (phase) {
    case 'trading':
      return { label: '盘中实时 · 20s刷新', shortLabel: '交易中', cls: 'live', pollMs: 20_000 };
    case 'auction':
      return { label: `集合竞价 · 暂看 ${sessionDate} 复盘`, shortLabel: '集合竞价', cls: 'warn', pollMs: 15_000 };
    case 'lunch':
      return { label: '午间休市 · 13:00 续盘', shortLabel: '午休', cls: 'warn', pollMs: 120_000 };
    case 'pre_open':
      return { label: `盘前 · 上一交易日 ${sessionDate} 复盘`, shortLabel: '盘前复盘', cls: 'idle', pollMs: 0 };
    case 'closed':
      return { label: `已收盘 · ${sessionDate} 完整分时`, shortLabel: '已收盘', cls: 'idle', pollMs: 0 };
    case 'non_trading_day':
    default:
      return { label: `休市日 · 最近交易日 ${sessionDate} 复盘`, shortLabel: '休市复盘', cls: 'idle', pollMs: 0 };
  }
}

export function formatMinuteLabel(hhmm: string | null | undefined): string {
  if (!hhmm || hhmm.length !== 4) return '—';
  return `${hhmm.slice(0, 2)}:${hhmm.slice(2, 4)}`;
}

/** Build concise "今日一句话" summary for the primary selected strategy */
export function buildOneLinerSummary(
  portfolio: TodayPortfolioSeries | null,
  benchIndex: { name: string; chg_pct: number } | null,
): string {
  if (!portfolio) return '等待加载模拟盘分时数据...';
  const sign = (v: number) => `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
  const parts: string[] = [];
  parts.push(`${portfolio.name.replace(/^TriLeg\s*/i, '')} ${sign(portfolio.last_pct)}`);
  if (benchIndex) {
    const excess = portfolio.last_pct - benchIndex.chg_pct;
    const verb = excess >= 0 ? '跑赢' : '落后';
    parts.push(`${verb}${benchIndex.name} ${Math.abs(excess).toFixed(2)}pp`);
  }
  const topDriver = portfolio.holdings[0];
  if (topDriver && Math.abs(topDriver.contrib_pp) >= 0.02) {
    parts.push(
      `最大影响来自 ${topDriver.name} (${topDriver.contrib_pp >= 0 ? '+' : ''}${topDriver.contrib_pp.toFixed(2)}pp)`,
    );
  }
  const halted = portfolio.holdings.filter((h) => h.status === 'halted_or_no_trade');
  if (halted.length > 0) {
    parts.push(`${halted.map((h) => h.name).slice(0, 2).join('、')} 停牌/无成交`);
  }
  if (portfolio.basis.rebalance_today) {
    parts.push(
      portfolio.basis.mode === 'reconstructed_from_trades'
        ? `今日已按实际成交校正 (${portfolio.rebalance_orders_today.length} 笔)`
        : `今日调仓日（盘中按预估指令推演 ${portfolio.rebalance_orders_today.length} 笔）`,
    );
  }
  return parts.join('；');
}

/** Build compact SVG polyline path from normalized sparkline array */
export function buildSparkSvgPath(
  values: number[],
  width = 76,
  height = 24,
): { path: string; zeroY: number; lastUp: boolean } {
  if (!values.length) return { path: '', zeroY: height / 2, lastUp: true };
  let minV = Math.min(0, ...values);
  let maxV = Math.max(0, ...values);
  if (maxV - minV < 1e-4) {
    minV -= 0.5;
    maxV += 0.5;
  }
  const pad = 2;
  const w = width - pad * 2;
  const h = height - pad * 2;
  const toY = (v: number) => pad + ((maxV - v) / (maxV - minV)) * h;
  const pts = values.map((v, i) => {
    const x = values.length === 1 ? pad + w / 2 : pad + (i / (values.length - 1)) * w;
    const y = toY(v);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return {
    path: `M ${pts.join(' L ')}`,
    zeroY: Number(toY(0).toFixed(1)),
    lastUp: values[values.length - 1] >= 0,
  };
}
