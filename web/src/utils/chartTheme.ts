import type { EChartsOption } from 'echarts';
import type { ReferenceIndexMeta } from '../types';

export const CHART_COLORS = {
  strategy: '#38bdf8',   // Electric Cyan
  benchmark: '#94a3b8',  // Cool Silver-Slate
  excess: '#34d399',     // Terminal Emerald
  reference: '#fbbf24',  // Signal Amber/Gold
  drawdown: '#fb7185',   // Coral Crimson
  jqRef: '#f59e0b',      // Amber Gold
  rawSignal: '#64748b',  // Muted Slate
  confSignal: '#38bdf8', // Electric Cyan
  compareRef: '#e2e8f0', // Ice White (for external reference on A/B overlay)
  compare: ['#38bdf8', '#34d399', '#fbbf24', '#fb7185'] as const,
  alloc: {
    '1000ETF': '#0ea5e9',
    主动小盘股: '#10b981',
    成长ETF: '#f59e0b',
    转债ETF: '#22d3ee',
    红利: '#f43f5e',
    现金: '#475569',
  } as Record<string, string>,
};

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

export function darkDataZoom(xAxisIndex: number | number[] = 0) {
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
): NonNullable<EChartsOption['tooltip']> {
  return {
    trigger: 'axis',
    backgroundColor: 'rgba(7, 11, 19, 0.96)',
    borderColor: '#293c58',
    borderWidth: 1,
    padding: [10, 12],
    textStyle: {
      color: '#e6eef8',
      fontFamily: MONO_STACK,
      fontSize: 12,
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
        fontSize: 11,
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
              ? `<span style="display:inline-block;width:14px;height:7px;background:${color}33;border-top:2px solid ${color};vertical-align:middle;margin-right:7px;"></span>`
              : `<span style="display:inline-block;width:14px;height:0;border-top:2.5px ${borderStyle} ${color};vertical-align:middle;margin-right:7px;"></span>`;
          const valStr =
            unitSuffix === '%'
              ? `${num >= 0 ? '+' : ''}${num.toFixed(2)}%`
              : `¥${num.toLocaleString()}`;
          return `<div style="display:flex;align-items:center;justify-content:space-between;gap:18px;margin-top:4px;">
            <span style="display:inline-flex;align-items:center;color:#c8d6e8;">${swatch}${sName}</span>
            <strong style="color:${color};font-variant-numeric:tabular-nums;">${valStr}</strong>
          </div>`;
        })
        .filter(Boolean)
        .join('');
      return `<div style="min-width:210px;">
        <div style="font-size:11px;color:#7388a6;border-bottom:1px solid #1b283c;padding-bottom:4px;margin-bottom:4px;">${header}</div>
        ${rows}
      </div>`;
    },
  };
}

/**
 * Align an external reference index [date, close][] onto backtest trading dates,
 * normalizing cumulative return (%) relative to the close immediately preceding targetDates[0]
 * (matching JoinQuant benchmark baseline convention) and forward-filling across cross-market holidays.
 */
export function alignReferenceToDates(
  points: [string, number][],
  targetDates: string[],
): (number | null)[] {
  if (!points.length || !targetDates.length) return [];
  const sorted = [...points].sort((a, b) => a[0].localeCompare(b[0]));
  const startDate = targetDates[0];

  // Baseline: latest close strictly before startDate; fallback to first close >= startDate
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
