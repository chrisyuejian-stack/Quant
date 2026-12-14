import { useEffect, useState } from 'react';
import type { EChartsOption } from 'echarts';
import type { CurveArtifact, ReferenceIndexMeta, RunSummary } from '../types';

export function useIsMobile(breakpoint = 768): boolean {
  const [mobile, setMobile] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth <= breakpoint : false,
  );

  useEffect(() => {
    const mq = window.matchMedia(`(max-width: ${breakpoint}px)`);
    const onChange = (e: MediaQueryListEvent) => setMobile(e.matches);
    setMobile(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, [breakpoint]);

  return mobile;
}

export function compactJobId(jobId: string): { datePart: string; slugPart: string; shortLabel: string } {
  const m = jobId.match(/^(\d{4}-\d{2}-\d{2})_(.+)$/);
  if (!m) {
    return { datePart: '', slugPart: jobId, shortLabel: jobId };
  }
  const datePart = m[1];
  const rest = m[2];
  // Condense 16-char hex UUID slugs like ff56535996d74a81_gui -> #ff5653_gui
  const hexMatch = rest.match(/^([0-9a-f]{12,})_(.+)$/i);
  if (hexMatch) {
    const slugPart = `#${hexMatch[1].slice(0, 6)}_${hexMatch[2]}`;
    return { datePart, slugPart, shortLabel: `${datePart.slice(5)} ${slugPart}` };
  }
  return { datePart, slugPart: rest, shortLabel: `${datePart.slice(5)} ${rest}` };
}

export function inferTrackInfo(strategyPath: string): {
  track: 'track1' | 'track2';
  shortBadge: string;
  ideaGroup: string | null;
} {
  if (strategyPath.startsWith('track2_research/')) {
    const parts = strategyPath.slice('track2_research/'.length).split('/');
    const grp = parts[0] === 'ideas' && parts.length >= 3 ? parts[1]! : parts.length >= 2 ? parts[0]! : 'lab';
    return { track: 'track2', shortBadge: `T2 // ${grp}`, ideaGroup: grp };
  }
  return { track: 'track1', shortBadge: 'T1 // 实盘主线', ideaGroup: null };
}

export function computeAllocationExperience(
  run?: RunSummary | null,
  curve?: Pick<CurveArtifact, 'drawdown'> | null,
): { calmar: number | null; maxUnderwaterDays: number | null } {
  let calmar: number | null =
    run?.calmar_ratio !== undefined && run?.calmar_ratio !== null ? run.calmar_ratio : null;
  if (
    calmar === null &&
    run?.annualized_return_pct != null &&
    run?.max_drawdown_pct != null &&
    Math.abs(run.max_drawdown_pct) > 1e-6
  ) {
    calmar = Number((run.annualized_return_pct / Math.abs(run.max_drawdown_pct)).toFixed(3));
  }

  let maxUw: number | null =
    run?.max_underwater_days !== undefined && run?.max_underwater_days !== null
      ? run.max_underwater_days
      : null;
  if (maxUw === null && curve?.drawdown?.length) {
    let cur = 0;
    let best = 0;
    for (const d of curve.drawdown) {
      if (d !== null && d !== undefined && d < -0.005) {
        cur += 1;
        if (cur > best) best = cur;
      } else {
        cur = 0;
      }
    }
    maxUw = best;
  }
  return { calmar, maxUnderwaterDays: maxUw };
}

export const DYNAMIC_SLEEVE_PALETTE = [
  '#38bdf8', // Electric Cyan
  '#34d399', // Terminal Emerald
  '#f59e0b', // Signal Amber
  '#a78bfa', // Quant Violet
  '#fb7185', // Coral Crimson
  '#22d3ee', // Ice Teal
  '#facc15', // Gold
  '#818cf8', // Indigo
  '#4ade80', // Mint Green
  '#f472b6', // Rose Pink
] as const;

export const CHART_COLORS = {
  strategy: '#38bdf8',   // Electric Cyan
  benchmark: '#94a3b8',  // Cool Silver-Slate
  excess: '#fbbf24',     // Signal Amber/Gold (neutral category for excess line)
  reference: '#a78bfa',  // Quant Violet
  up: '#ff6b7a',         // A-share Red Up
  down: '#2ebd85',       // A-share Green Down
  drawdown: '#2ebd85',   // A-share Green for drawdown (negative return)
  jqRef: '#f59e0b',      // Amber Gold
  rawSignal: '#64748b',  // Muted Slate
  confSignal: '#38bdf8', // Electric Cyan
  compareRef: '#e2e8f0', // Ice White (for external reference on A/B overlay)
  compare: ['#38bdf8', '#fbbf24', '#a78bfa', '#f97316'] as const,
  alloc: {
    '1000ETF': '#0ea5e9',
    主动小盘股: '#10b981',
    成长ETF: '#f59e0b',
    转债ETF: '#22d3ee',
    红利: '#f43f5e',
    'A股个股': '#10b981',
    '宽基·行业ETF': '#38bdf8',
    '红利·价值': '#f43f5e',
    '债券·转债': '#22d3ee',
    '黄金·商品': '#fbbf24',
    海外QDII: '#a78bfa',
    '货币·现金管理': '#64748b',
    其他持仓: '#818cf8',
    现金: '#475569',
  } as Record<string, string>,
};

export function getCategoryColor(cat: string, idx = 0): string {
  if (CHART_COLORS.alloc[cat]) return CHART_COLORS.alloc[cat];
  return DYNAMIC_SLEEVE_PALETTE[idx % DYNAMIC_SLEEVE_PALETTE.length];
}

export const REFERENCE_INDICES: ReferenceIndexMeta[] = [
  // 国内核心指数
  { code: 'CSI300', name: '沪深300', ticker: '000300.SH', group: 'CN' },
  { code: 'CSI500', name: '中证500', ticker: '000905.SH', group: 'CN' },
  { code: 'CSI1000', name: '中证1000', ticker: '000852.SH', group: 'CN' },
  { code: 'SSE50', name: '上证50', ticker: '000016.SH', group: 'CN' },
  { code: 'SSEC', name: '上证综指', ticker: '000001.SH', group: 'CN' },
  { code: 'CHINEXT', name: '创业板指', ticker: '399006.SZ', group: 'CN' },
  { code: 'STAR50', name: '科创50', ticker: '000688.SH', group: 'CN' },
  // 国际与港股核心指数
  { code: 'SPX', name: '标普500', ticker: 'S&P 500', group: 'GLOBAL' },
  { code: 'NDX', name: '纳斯达克100', ticker: 'NASDAQ 100', group: 'GLOBAL' },
  { code: 'IXIC', name: '纳斯达克综指', ticker: 'NASDAQ Comp', group: 'GLOBAL' },
  { code: 'DJI', name: '道琼斯工业', ticker: 'Dow Jones', group: 'GLOBAL' },
  { code: 'HSI', name: '恒生指数', ticker: 'Hang Seng', group: 'GLOBAL' },
  { code: 'N225', name: '日经225', ticker: 'Nikkei 225', group: 'GLOBAL' },
  { code: 'STOXX50E', name: '欧洲斯托克50', ticker: 'Euro Stoxx 50', group: 'GLOBAL' },
];

export type LinePattern = 'solid' | 'dashed' | 'dotted' | 'area';

export interface LegendChipItem {
  name: string;
  color: string;
  pattern: LinePattern;
  valueText?: string;
}

const MONO_STACK = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace";

export const DARK_AXIS_LABEL = {
  color: '#7388a6',
  fontFamily: MONO_STACK,
  fontSize: 11,
};

export const DARK_AXIS_LINE = {
  lineStyle: { color: '#1f2d42' },
};

export const DARK_SPLIT_LINE = {
  lineStyle: { color: 'rgba(148, 163, 184, 0.09)', type: 'dashed' as const },
};

export const DARK_LEGEND_BASE = {
  top: 2,
  icon: 'roundRect',
  itemWidth: 14,
  itemHeight: 3,
  itemGap: 16,
  textStyle: {
    color: '#a3b6cf',
    fontFamily: MONO_STACK,
    fontSize: 11,
  },
  inactiveColor: '#38485f',
  pageTextStyle: { color: '#97aac4' },
  pageIconColor: '#38bdf8',
  pageIconInactiveColor: '#38485f',
};

export function darkDataZoom(xAxisIndex: number | number[] = 0, isMobile = false) {
  if (isMobile) {
    // On mobile touch screens, disable inside single-finger pan/wheel hijack so page vertical scrolling is silky smooth,
    // and provide an enlarged 24px bottom touch slider for date-window scrubbing.
    return [
      {
        type: 'slider' as const,
        xAxisIndex,
        bottom: 2,
        height: 24,
        borderColor: '#1d2b40',
        backgroundColor: '#070c14',
        fillerColor: 'rgba(56, 189, 248, 0.16)',
        handleSize: '110%',
        handleStyle: { color: '#38bdf8', borderColor: '#0ea5e9' },
        moveHandleSize: 5,
        moveHandleStyle: { color: '#1e3a5f' },
        dataBackground: {
          lineStyle: { color: '#2b3f5c', width: 1 },
          areaStyle: { color: 'rgba(56, 189, 248, 0.06)' },
        },
        selectedDataBackground: {
          lineStyle: { color: '#38bdf8', width: 1 },
          areaStyle: { color: 'rgba(56, 189, 248, 0.18)' },
        },
        textStyle: { color: '#7388a6', fontFamily: MONO_STACK, fontSize: 10 },
      },
    ];
  }
  return [
    { type: 'inside' as const, xAxisIndex },
    {
      type: 'slider' as const,
      xAxisIndex,
      bottom: 4,
      height: 18,
      borderColor: '#1d2b40',
      backgroundColor: '#070c14',
      fillerColor: 'rgba(56, 189, 248, 0.14)',
      handleStyle: { color: '#38bdf8', borderColor: '#0ea5e9' },
      moveHandleStyle: { color: '#1e3a5f' },
      dataBackground: {
        lineStyle: { color: '#2b3f5c', width: 1 },
        areaStyle: { color: 'rgba(56, 189, 248, 0.06)' },
      },
      selectedDataBackground: {
        lineStyle: { color: '#38bdf8', width: 1 },
        areaStyle: { color: 'rgba(56, 189, 248, 0.16)' },
      },
      textStyle: { color: '#7388a6', fontFamily: MONO_STACK, fontSize: 10 },
    },
  ];
}

export function darkTooltip(
  patternBySeries?: Record<string, LinePattern>,
  unitSuffix = '%',
  isMobile = false,
): NonNullable<EChartsOption['tooltip']> {
  return {
    trigger: 'axis',
    confine: true,
    backgroundColor: 'rgba(7, 11, 19, 0.96)',
    borderColor: '#293c58',
    borderWidth: 1,
    padding: isMobile ? [8, 10] : [10, 12],
    textStyle: {
      color: '#e6eef8',
      fontFamily: MONO_STACK,
      fontSize: isMobile ? 11 : 12,
    },
    axisPointer: {
      type: 'cross',
      lineStyle: { color: 'rgba(56, 189, 248, 0.45)', width: 1, type: 'dashed' },
      crossStyle: { color: 'rgba(148, 163, 184, 0.32)', width: 1 },
      label: {
        backgroundColor: '#101a2a',
        borderColor: '#293c58',
        borderWidth: 1,
        color: '#e6eef8',
        fontFamily: MONO_STACK,
        fontSize: 10,
      },
    },
    formatter: (params: unknown) => {
      const list = Array.isArray(params) ? params : [params];
      if (!list.length) return '';
      const first = list[0] as { axisValueLabel?: string; name?: string };
      const header = first.axisValueLabel || first.name || '';
      const rows = list
        .map((raw) => {
          const p = raw as {
            seriesName?: string;
            color?: string;
            value?: number | null | [string, number];
          };
          const sName = p.seriesName || '';
          const rawVal = Array.isArray(p.value) ? p.value[1] : p.value;
          if (rawVal === null || rawVal === undefined || Number.isNaN(Number(rawVal))) {
            return '';
          }
          const num = Number(rawVal);
          const color = typeof p.color === 'string' ? p.color : '#38bdf8';
          const pat = patternBySeries?.[sName] || 'solid';
          const borderStyle = pat === 'dashed' ? 'dashed' : pat === 'dotted' ? 'dotted' : 'solid';
          const swatch =
            pat === 'area'
              ? `<span style="display:inline-block;width:12px;height:6px;background:${color}33;border-top:2px solid ${color};vertical-align:middle;margin-right:6px;"></span>`
              : `<span style="display:inline-block;width:12px;height:0;border-top:2.5px ${borderStyle} ${color};vertical-align:middle;margin-right:6px;"></span>`;
          const valStr =
            unitSuffix === '%'
              ? `${num >= 0 ? '+' : ''}${num.toFixed(2)}%`
              : unitSuffix === '¥'
                ? `¥${num.toLocaleString()}`
                : `${Number.isInteger(num) ? num.toString() : num.toFixed(4).replace(/\.?0+$/, '')}${unitSuffix}`;
          return `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:3px;">
            <span style="display:inline-flex;align-items:center;color:#c8d6e8;max-width:${isMobile ? 165 : 240}px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${swatch}${sName}</span>
            <strong style="color:${color};font-variant-numeric:tabular-nums;">${valStr}</strong>
          </div>`;
        })
        .filter(Boolean)
        .join('');
      return `<div style="min-width:${isMobile ? 168 : 210}px;">
        <div style="font-size:10.5px;color:#7388a6;border-bottom:1px solid #1b283c;padding-bottom:3px;margin-bottom:3px;">${header}</div>
        ${rows}
      </div>`;
    },
  };
}

/**
 * Align an external reference index [date, close][] onto backtest trading dates,
 * normalizing cumulative return (%) relative to the close immediately preceding targetDates[0].
 */
export function alignReferenceToDates(
  points: [string, number][],
  targetDates: string[],
): (number | null)[] {
  if (!points.length || !targetDates.length) return [];
  const sorted = [...points].sort((a, b) => a[0].localeCompare(b[0]));
  const startDate = targetDates[0];

  let baseClose: number | null = null;
  for (let i = 0; i < sorted.length; i++) {
    if (sorted[i][0] < startDate) {
      baseClose = sorted[i][1];
    } else {
      if (baseClose === null) {
        baseClose = sorted[i][1];
      }
      break;
    }
  }
  if (!baseClose || baseClose <= 0) {
    return targetDates.map(() => null);
  }

  let cursor = -1;
  return targetDates.map((d) => {
    while (cursor + 1 < sorted.length && sorted[cursor + 1][0] <= d) {
      cursor++;
    }
    if (cursor < 0) return null;
    const close = sorted[cursor][1];
    if (!Number.isFinite(close) || close <= 0) return null;
    return Number((((close / baseClose!) - 1) * 100).toFixed(2));
  });
}
