import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { EChartsOption } from 'echarts';
import {
  AlertTriangle,
  ArrowRight,
  Layers,
  Pause,
  Play,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';
import { getTodayMarket } from '../api/client';
import type {
  TodayHoldingItem,
  TodayIndexPoint,
  TodayMarketResponse,
  TodayPortfolioSeries,
} from '../types';
import {
  DARK_AXIS_LABEL,
  DARK_AXIS_LINE,
  DARK_SPLIT_LINE,
  useIsMobile,
} from '../utils/chartTheme';
import {
  buildOneLinerSummary,
  buildSparkSvgPath,
  collectSavedRealCodes,
  formatMinuteLabel,
  getPhaseMeta,
  loadSavedRealAccount,
  synthesizeLocalRealAccount,
} from '../utils/todayMarket';
import { EChartBox } from './EChartBox';

interface TodayMarketViewProps {
  onGoToPaper: () => void;
  onActivePortfolioChange?: (pid: string | null) => void;
}

type SortKey = 'contrib' | 'chg' | 'weight';
type MobileSection = 'holdings' | 'contrib' | 'market';

const PORTFOLIO_COLORS = ['#38bdf8', '#fbbf24', '#c084fc', '#22d3ee'];
const INDEX_LINE_COLORS: Record<string, string> = {
  CSI300: '#94a3b8',
  CSI1000: '#f97316',
  CSI500: '#60a5fa',
  SSE: '#cbd5e1',
  CHINEXT: '#f472b6',
  STAR50: '#818cf8',
  GOLD: '#facc15',
  BOND10Y: '#2dd4bf',
  BOND30Y: '#14b8a6',
  NASDAQ: '#a78bfa',
  HSI: '#fb923c',
};

function fmtSignedPct(v: number | null | undefined, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(digits)}%`;
}

function fmtSignedPp(v: number | null | undefined, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(digits)}pp`;
}

function fmtMoney(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `¥${v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtSignedMoney(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `${v >= 0 ? '+' : '-'}¥${Math.abs(v).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function mktTone(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v) || Math.abs(v) < 1e-6) return 'text-flat';
  return v > 0 ? 'text-up' : 'text-down';
}

function compactVersionBadge(raw: string | null | undefined): string {
  const s = (raw || '').trim();
  if (!s) return 'LIVE';
  const m = s.match(/V\d+(?:\.\d+)*(?:\s*(?:Agg|Safe))?/i);
  if (m) return m[0];
  return s.length > 12 ? `${s.slice(0, 12)}…` : s;
}

function SparkSvg({ values, width = 72, height = 22 }: { values: number[]; width?: number; height?: number }) {
  if (!values || values.length < 2) {
    return <span className="text-muted mono" style={{ fontSize: 10 }}>—</span>;
  }
  const { path, zeroY, lastUp } = buildSparkSvgPath(values, width, height);
  const stroke = lastUp ? 'var(--mkt-up)' : 'var(--mkt-down)';
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="today-spark-svg" aria-hidden="true">
      <line x1={2} x2={width - 2} y1={zeroY} y2={zeroY} stroke="rgba(148,163,184,0.28)" strokeDasharray="2 2" strokeWidth={0.8} />
      <path d={path} fill="none" stroke={stroke} strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function TodayMarketView({ onGoToPaper, onActivePortfolioChange }: TodayMarketViewProps) {
  const isMobile = useIsMobile(767);
  const [data, setData] = useState<TodayMarketResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);

  const [focusedPid, setFocusedPid] = useState<string>('');
  useEffect(() => {
    if (focusedPid) onActivePortfolioChange?.(focusedPid);
  }, [focusedPid, onActivePortfolioChange]);
  const [selectedIndexKeys, setSelectedIndexKeys] = useState<string[]>(['CSI300', 'CSI1000']);
  const [overlayHoldingCode, setOverlayHoldingCode] = useState<string | null>(null);
  const [showExcessSub, setShowExcessSub] = useState<boolean>(true);
  const [showRealAccount, setShowRealAccount] = useState<boolean>(false);
  const [usePreRebalanceCurve, setUsePreRebalanceCurve] = useState<boolean>(false);
  const [sortKey, setSortKey] = useState<SortKey>('contrib');
  const [mobileSection, setMobileSection] = useState<MobileSection>('holdings');

  const inFlightRef = useRef(false);
  const knownPortfolioIdsRef = useRef<string[]>([]);
  const failStreakRef = useRef(0);

  const fetchMarket = useCallback(async (isManual = false) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    if (isManual) setRefreshing(true);
    try {
      const extraCodes = collectSavedRealCodes(knownPortfolioIdsRef.current);
      const res = await getTodayMarket({ extraCodes });
      setData(res);
      setErr(null);
      failStreakRef.current = 0;
      const pids = res.portfolios.map((p) => p.portfolio_id);
      knownPortfolioIdsRef.current = pids;
      setFocusedPid((prev) => (prev && pids.includes(prev) ? prev : pids[0] || ''));

      // If local real account exists on first load and extraCodes weren't sent yet, fetch once more to include any non-strategy ETFs
      if (extraCodes.length === 0 && pids.length > 0) {
        const discoveredExtra = collectSavedRealCodes(pids);
        if (discoveredExtra.length > 0) {
          const missing = discoveredExtra.filter((c) => !(c in (res.extra_series || {})));
          if (missing.length > 0) {
            const res2 = await getTodayMarket({ extraCodes: discoveredExtra });
            setData(res2);
          }
        }
      }
    } catch (e) {
      failStreakRef.current = Math.min(4, failStreakRef.current + 1);
      setErr((e as Error).message || '拉取今日市场分钟线失败');
    } finally {
      inFlightRef.current = false;
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void fetchMarket(false);
  }, [fetchMarket]);

  // Phase-aware non-overlapping visibility polling (20s trading, 120s lunch, 0 off-hours)
  useEffect(() => {
    if (paused || !data) return;
    const baseMs = getPhaseMeta(data.phase, data.session_date).pollMs;
    if (baseMs <= 0) return;

    let alive = true;
    let timer: number | undefined;
    const backoff = Math.min(120_000, baseMs * Math.pow(2, failStreakRef.current));

    const schedule = () => {
      if (!alive) return;
      timer = window.setTimeout(async () => {
        if (!alive) return;
        if (typeof document === 'undefined' || !document.hidden) {
          await fetchMarket(false);
        }
        schedule();
      }, backoff);
    };
    schedule();

    const onVisibility = () => {
      if (!document.hidden && alive) {
        void fetchMarket(false);
      }
    };
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      alive = false;
      if (timer) window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [paused, data?.phase, data?.session_date, fetchMarket]);

  const focusedPortfolio: TodayPortfolioSeries | null = useMemo(() => {
    if (!data?.portfolios.length) return null;
    return data.portfolios.find((p) => p.portfolio_id === focusedPid) || data.portfolios[0];
  }, [data, focusedPid]);

  const benchIndex: TodayIndexPoint | null = useMemo(() => {
    if (!data?.indices.length) return null;
    return data.indices.find((x) => x.key === 'CSI300') || data.indices[0];
  }, [data]);

  const localReal = useMemo(() => {
    if (!data || !focusedPortfolio) return null;
    const saved = loadSavedRealAccount(focusedPortfolio.portfolio_id);
    if (!saved) return null;
    return synthesizeLocalRealAccount(saved, data);
  }, [data, focusedPortfolio]);

  const phaseMeta = useMemo(
    () => (data ? getPhaseMeta(data.phase, data.session_date) : null),
    [data],
  );

  const oneLiner = useMemo(
    () => buildOneLinerSummary(focusedPortfolio, benchIndex),
    [focusedPortfolio, benchIndex],
  );

  const toggleIndexKey = (key: string) => {
    setSelectedIndexKeys((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key],
    );
  };

  const sortedHoldings: TodayHoldingItem[] = useMemo(() => {
    if (!focusedPortfolio) return [];
    const list = [...focusedPortfolio.holdings];
    if (sortKey === 'chg') list.sort((a, b) => b.chg_pct - a.chg_pct);
    else if (sortKey === 'weight') list.sort((a, b) => b.weight_pct - a.weight_pct);
    else list.sort((a, b) => Math.abs(b.contrib_pp) - Math.abs(a.contrib_pp));
    return list;
  }, [focusedPortfolio, sortKey]);

  const intradayOption = useMemo<EChartsOption>(() => {
    if (!data || !data.minutes.length) return {};
    const mins = data.minutes;
    const xLabels = mins.map((m) => `${m.slice(0, 2)}:${m.slice(2, 4)}`);

    const series: NonNullable<EChartsOption['series']> = [];

    // Portfolio curves (distinct category colors)
    data.portfolios.forEach((p, idx) => {
      const color = PORTFOLIO_COLORS[idx % PORTFOLIO_COLORS.length];
      const isFocused = p.portfolio_id === focusedPortfolio?.portfolio_id;
      const usePre = isFocused && usePreRebalanceCurve && p.pct_pre_rebalance;
      const lineData = usePre ? p.pct_pre_rebalance! : p.pct;
      const shortName = p.name.replace(/^TriLeg\s*/i, '');

      const markPoints: any[] = [];
      if (p.basis.rebalance_today && lineData[0] !== null) {
        markPoints.push({
          name: '09:30 调仓',
          coord: [0, lineData[0]],
          value: '调',
          itemStyle: { color: '#fbbf24' },
        });
      }

      series.push({
        id: `pf_${p.portfolio_id}`,
        name: usePre ? `${shortName} (调仓前)` : shortName,
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: lineData,
        showSymbol: false,
        connectNulls: false,
        z: isFocused ? 5 : 4,
        lineStyle: { width: isFocused ? 2.6 : 1.9, color },
        itemStyle: { color },
        endLabel: !isMobile
          ? {
              show: true,
              formatter: (params: any) =>
                typeof params.value === 'number'
                  ? `${params.value >= 0 ? '+' : ''}${params.value.toFixed(2)}%`
                  : '',
              color,
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: 10.5,
              fontWeight: 700,
              distance: 4,
            }
          : undefined,
        markLine:
          idx === 0
            ? {
                silent: true,
                symbol: 'none',
                animation: false,
                data: [
                  { yAxis: 0, lineStyle: { color: 'rgba(148,163,184,0.38)', type: 'dashed', width: 1 } },
                  {
                    xAxis: 120,
                    lineStyle: { color: 'rgba(148,163,184,0.22)', type: 'dotted', width: 1 },
                    label: {
                      show: true,
                      formatter: '午休',
                      color: '#64748b',
                      fontSize: 10,
                      position: 'insideEndTop',
                    },
                  },
                ],
              }
            : undefined,
        markPoint:
          markPoints.length > 0
            ? {
                symbol: 'triangle',
                symbolSize: 12,
                label: { show: false },
                data: markPoints,
              }
            : undefined,
      });
    });

    // Optional local real account overlay
    if (showRealAccount && localReal) {
      series.push({
        id: 'local_real',
        name: '我的实盘',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: localReal.pct,
        showSymbol: false,
        z: 6,
        lineStyle: { width: 2.2, color: '#e879f9', type: 'solid' },
        itemStyle: { color: '#e879f9' },
      });
    }

    // Selected index / macro anchor overlays (dashed)
    const idxToDraw = isMobile ? selectedIndexKeys.slice(0, 3) : selectedIndexKeys;
    for (const key of idxToDraw) {
      const idxObj = data.indices.find((x) => x.key === key);
      if (!idxObj) continue;
      const color = INDEX_LINE_COLORS[idxObj.key] || '#94a3b8';
      series.push({
        id: `idx_${idxObj.key}`,
        name: idxObj.name,
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: idxObj.pct,
        showSymbol: false,
        z: 2,
        lineStyle: { width: 1.5, type: 'dashed', color },
        itemStyle: { color },
      });
    }

    // Optional clicked holding overlay
    if (overlayHoldingCode && data.extra_series[overlayHoldingCode]) {
      const es = data.extra_series[overlayHoldingCode];
      const hObj = focusedPortfolio?.holdings.find((h) => h.code === overlayHoldingCode);
      series.push({
        id: `hold_${overlayHoldingCode}`,
        name: `持仓:${hObj?.name || es.name}`,
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: es.pct,
        showSymbol: false,
        z: 3,
        lineStyle: { width: 1.6, type: 'dotted', color: '#22d3ee' },
        itemStyle: { color: '#22d3ee' },
      });
    }

    // Subplot: Excess Alpha (focusedPortfolio - CSI300) with A-share red positive / green negative bars
    const hasSub = showExcessSub && Boolean(focusedPortfolio && benchIndex);
    if (hasSub && focusedPortfolio && benchIndex) {
      const pfPct =
        usePreRebalanceCurve && focusedPortfolio.pct_pre_rebalance
          ? focusedPortfolio.pct_pre_rebalance
          : focusedPortfolio.pct;
      const alphaSeries = mins.map((_, i) => {
        const a = pfPct[i];
        const b = benchIndex.pct[i];
        if (a === null || b === null) return null;
        return Number((a - b).toFixed(3));
      });
      series.push({
        id: 'excess_alpha_sub',
        name: `超额 vs ${benchIndex.name}`,
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        barMaxWidth: 3,
        data: alphaSeries.map((v) =>
          v === null
            ? null
            : {
                value: v,
                itemStyle: { color: v >= 0 ? 'rgba(255, 107, 122, 0.75)' : 'rgba(46, 189, 133, 0.75)' },
              },
        ),
      });
    }

    const tickSet = new Set(['09:30', '10:30', '11:30', '14:00', '15:00']);

    return {
      backgroundColor: 'transparent',
      animation: false,
      tooltip: {
        trigger: 'axis',
        triggerOn: isMobile ? 'click' : 'mousemove|click',
        confine: true,
        backgroundColor: 'rgba(6, 10, 16, 0.96)',
        borderColor: '#273954',
        borderWidth: 1,
        textStyle: { color: '#e6eef8', fontSize: 11.5, fontFamily: 'JetBrains Mono, monospace' },
        axisPointer: {
          type: 'line',
          lineStyle: { color: '#38bdf8', width: 1, type: 'dashed' },
        },
        formatter: (params: any) => {
          const arr = Array.isArray(params) ? params : [params];
          if (!arr.length) return '';
          const timeLabel = arr[0]?.axisValueLabel || '';
          const lines = [`<div style="font-weight:700;margin-bottom:4px;color:#94a3b8">${data.session_date} ${timeLabel}</div>`];
          for (const item of arr) {
            const rawVal = typeof item.value === 'object' && item.value !== null ? item.value.value : item.value;
            if (rawVal === null || rawVal === undefined || Number.isNaN(Number(rawVal))) continue;
            const num = Number(rawVal);
            const valColor = num > 0 ? '#ff6b7a' : num < 0 ? '#2ebd85' : '#98abc5';
            const unit = String(item.seriesName || '').startsWith('超额') ? 'pp' : '%';
            lines.push(
              `<div style="display:flex;justify-content:space-between;gap:14px;line-height:1.5">` +
                `<span><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${item.color};margin-right:6px"></span>${item.seriesName}</span>` +
                `<strong style="color:${valColor}">${num >= 0 ? '+' : ''}${num.toFixed(2)}${unit}</strong>` +
                `</div>`,
            );
          }
          return lines.join('');
        },
      },
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      legend: { show: false },
      grid: hasSub
        ? [
            { left: isMobile ? 42 : 52, right: isMobile ? 28 : 66, top: 14, height: '58%' },
            { left: isMobile ? 42 : 52, right: isMobile ? 28 : 66, top: '76%', height: '16%' },
          ]
        : [{ left: isMobile ? 42 : 52, right: isMobile ? 28 : 66, top: 14, bottom: 28 }],
      xAxis: hasSub
        ? [
            {
              type: 'category',
              data: xLabels,
              boundaryGap: false,
              axisLine: DARK_AXIS_LINE,
              axisTick: { show: false },
              axisLabel: { show: false },
            },
            {
              type: 'category',
              gridIndex: 1,
              data: xLabels,
              boundaryGap: false,
              axisLine: DARK_AXIS_LINE,
              axisTick: { show: false },
              axisLabel: {
                ...DARK_AXIS_LABEL,
                interval: 0,
                alignMinLabel: 'left',
                alignMaxLabel: 'right',
                formatter: (v: string) => (tickSet.has(v) ? (v === '11:30' ? '11:30/13:00' : v) : ''),
              },
            },
          ]
        : [
            {
              type: 'category',
              data: xLabels,
              boundaryGap: false,
              axisLine: DARK_AXIS_LINE,
              axisTick: { show: false },
              axisLabel: {
                ...DARK_AXIS_LABEL,
                interval: 0,
                alignMinLabel: 'left',
                alignMaxLabel: 'right',
                formatter: (v: string) => (tickSet.has(v) ? (v === '11:30' ? '11:30/13:00' : v) : ''),
              },
            },
          ],
      yAxis: hasSub
        ? [
            {
              type: 'value',
              scale: true,
              axisLabel: { ...DARK_AXIS_LABEL, formatter: (v: number) => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%` },
              splitLine: DARK_SPLIT_LINE,
            },
            {
              type: 'value',
              gridIndex: 1,
              splitNumber: 2,
              axisLabel: { ...DARK_AXIS_LABEL, fontSize: 10, formatter: (v: number) => `${v >= 0 ? '+' : ''}${v.toFixed(1)}` },
              splitLine: DARK_SPLIT_LINE,
            },
          ]
        : [
            {
              type: 'value',
              scale: true,
              axisLabel: { ...DARK_AXIS_LABEL, formatter: (v: number) => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%` },
              splitLine: DARK_SPLIT_LINE,
            },
          ],
      series,
    };
  }, [
    data,
    focusedPortfolio,
    benchIndex,
    selectedIndexKeys,
    overlayHoldingCode,
    showExcessSub,
    showRealAccount,
    localReal,
    usePreRebalanceCurve,
    isMobile,
  ]);

  if (loading && !data) {
    return (
      <div className="panel">
        <div className="panel-body text-muted mono" style={{ padding: 48, textAlign: 'center' }}>
          SYNCING // 正在从公网行情源拉取今日 242 分钟分时与策略实时估值...
        </div>
      </div>
    );
  }

  if (err && !data) {
    return (
      <div className="panel">
        <div className="panel-body stack-v" style={{ alignItems: 'center', padding: 36 }}>
          <div className="alert-box alert-danger" style={{ width: '100%' }}>
            <AlertTriangle size={15} />
            <span>今日市场数据加载失败：{err}</span>
          </div>
          <button type="button" className="btn btn-primary" onClick={() => void fetchMarket(true)}>
            <RefreshCw size={13} /> 重试加载
          </button>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const maxAbsContrib = Math.max(
    0.05,
    ...(focusedPortfolio?.holdings.map((h) => Math.abs(h.contrib_pp)) || [0.05]),
  );

  const equityIndices = data.indices.filter((x) => x.group === 'equity');
  const macroIndices = data.indices.filter((x) => x.group !== 'equity');

  return (
    <div className="stack-v today-view">
      {/* 0. Status Strip */}
      <div className="panel today-status-panel">
        <div className="panel-body today-status-bar">
          <div className="today-status-left">
            <span className={`today-phase-pill is-${phaseMeta?.cls || 'idle'} mono`}>
              <span className="today-phase-dot" />
              {isMobile ? phaseMeta?.shortLabel : phaseMeta?.label}
            </span>
            <span className="mono text-muted" style={{ fontSize: 11.5 }}>
              交易日 <strong style={{ color: 'var(--text-primary)' }}>{data.session_date}</strong>
              {' · '}北京时间 {data.bjt_time.slice(11)}
              {' · '}源: {data.source.primary === 'tencent' ? '腾讯' : data.source.primary === 'sina' ? '新浪' : '腾讯+新浪'}
              {focusedPortfolio?.basis.holdings_as_of && (
                <> · 持仓基准 {focusedPortfolio.basis.holdings_as_of}</>
              )}
            </span>
          </div>

          <div className="today-status-actions">
            {localReal && (
              <button
                type="button"
                className={`btn btn-sm ${showRealAccount ? 'btn-primary' : ''}`}
                onClick={() => setShowRealAccount((v) => !v)}
                title="读取本机浏览器「实盘对账器」保存的真实持仓，合成实盘当日分时（数据不出本机）"
              >
                {showRealAccount ? '✓ 我的实盘' : '+ 叠加我的实盘'}
              </button>
            )}
            {phaseMeta && phaseMeta.pollMs > 0 && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setPaused((v) => !v)}
                title={paused ? '恢复盘中自动刷新' : '暂停盘中自动刷新'}
              >
                {paused ? <Play size={12} /> : <Pause size={12} />}
                {paused ? '继续' : '暂停'}
              </button>
            )}
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => void fetchMarket(true)}
              disabled={refreshing}
            >
              <RefreshCw size={12} className={refreshing ? 'spin' : ''} />
              刷新
            </button>
          </div>
        </div>

        {/* One-liner summary */}
        <div className="today-oneliner mono">
          <TrendingUp size={13} style={{ color: 'var(--brand-bright)', flexShrink: 0 }} />
          <span>{oneLiner}</span>
        </div>
      </div>

      {/* Conditional warnings / notes */}
      {(err || data.source.degraded || (focusedPortfolio?.warnings.length ?? 0) > 0) && (
        <div className="alert-box alert-warn" style={{ fontSize: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <AlertTriangle size={14} style={{ flexShrink: 0 }} />
            <span>
              {[
                err ? `上次刷新异常：${err}` : '',
                data.source.degraded ? `部分上游行情降级（${data.source.errors.length} 项）` : '',
                ...(focusedPortfolio?.warnings || []),
              ]
                .filter(Boolean)
                .join(' · ')}
            </span>
          </div>
        </div>
      )}

      {/* 1. Strategy Live Hero Cards */}
      <div className="today-hero-grid">
        {data.portfolios.map((p, idx) => {
          const isFocused = p.portfolio_id === focusedPortfolio?.portfolio_id;
          const color = PORTFOLIO_COLORS[idx % PORTFOLIO_COLORS.length];
          const excess = benchIndex ? p.last_pct - benchIndex.chg_pct : null;
          return (
            <button
              key={p.portfolio_id}
              type="button"
              className={`today-hero-card ${isFocused ? 'is-active' : ''}`}
              onClick={() => {
                setFocusedPid(p.portfolio_id);
                setOverlayHoldingCode(null);
              }}
            >
              <div className="today-hero-head">
                <span className="today-hero-title" title={p.name}>
                  <span className="today-color-dot" style={{ background: color }} />
                  {p.name.replace(/^TriLeg\s*/i, '')}
                </span>
                <span
                  className="badge mono"
                  style={{ fontSize: 10 }}
                  title={p.strategy_version || p.strategy}
                >
                  {p.basis.rebalance_today ? '调仓日' : compactVersionBadge(p.strategy_version)}
                </span>
              </div>
              <div className="today-hero-main mono">
                <span className={`today-hero-pct ${mktTone(p.last_pct)}`}>
                  {fmtSignedPct(p.last_pct)}
                </span>
                <span className={`today-hero-pnl ${mktTone(p.intraday_pnl)}`}>
                  {fmtSignedMoney(p.intraday_pnl)}
                </span>
              </div>
              <div className="today-hero-sub mono">
                <span>
                  vs 沪深300{' '}
                  <strong className={mktTone(excess)}>{fmtSignedPp(excess)}</strong>
                </span>
                <span className="text-muted">估值 {fmtMoney(p.last_value)}</span>
              </div>
              <div className="today-hero-range mono text-muted">
                <span>
                  高 <span className={mktTone(p.high_pct)}>{fmtSignedPct(p.high_pct)}</span> (
                  {formatMinuteLabel(p.high_minute)})
                </span>
                <span>
                  低 <span className={mktTone(p.low_pct)}>{fmtSignedPct(p.low_pct)}</span> (
                  {formatMinuteLabel(p.low_minute)})
                </span>
              </div>
            </button>
          );
        })}

        {showRealAccount && localReal && (
          <div className="today-hero-card is-real">
            <div className="today-hero-head">
              <span className="today-hero-title">
                <span className="today-color-dot" style={{ background: '#e879f9' }} />
                我的实盘（本机对账器）
              </span>
              <span className="badge mono" style={{ fontSize: 10 }}>
                {localReal.holdingCount} 只持仓
              </span>
            </div>
            <div className="today-hero-main mono">
              <span className={`today-hero-pct ${mktTone(localReal.lastPct)}`}>
                {fmtSignedPct(localReal.lastPct)}
              </span>
              <span className={`today-hero-pnl ${mktTone(localReal.intradayPnl)}`}>
                {fmtSignedMoney(localReal.intradayPnl)}
              </span>
            </div>
            <div className="today-hero-sub mono">
              <span>
                vs 模拟盘{' '}
                <strong className={mktTone(focusedPortfolio ? localReal.lastPct - focusedPortfolio.last_pct : 0)}>
                  {fmtSignedPp(focusedPortfolio ? localReal.lastPct - focusedPortfolio.last_pct : null)}
                </strong>
              </span>
              <span className="text-muted">估值 {fmtMoney(localReal.lastValue)}</span>
            </div>
            <div className="today-hero-range mono text-muted">
              <span>数据仅留本机浏览器，不上传服务器</span>
            </div>
          </div>
        )}
      </div>

      {/* 2. Core Intraday Chart + Right/Below Contribution Split */}
      <div className="today-main-grid">
        <section className="panel today-chart-panel">
          <div className="panel-header" style={{ flexWrap: 'wrap', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <h2 className="panel-title">
                <span className="panel-tag">INTRADAY</span>
                策略 vs 市场指数当日分时（相对昨收 %）
              </h2>
              {focusedPortfolio?.basis.mode === 'preview_adjusted' && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => setUsePreRebalanceCurve((v) => !v)}
                  title="今日为调仓日，可切换查看按09:30预估调仓后持仓 vs 调仓前持仓"
                >
                  {usePreRebalanceCurve ? '当前: 调仓前持仓' : '当前: 预估调仓后'}
                </button>
              )}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              {overlayHoldingCode && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => setOverlayHoldingCode(null)}
                >
                  清除持仓叠加 ({overlayHoldingCode.slice(0, 6)}) ×
                </button>
              )}
              <button
                type="button"
                className={`btn btn-sm ${showExcessSub ? 'btn-primary' : ''}`}
                onClick={() => setShowExcessSub((v) => !v)}
              >
                超额副图 {showExcessSub ? '开' : '关'}
              </button>
            </div>
          </div>

          <div className="panel-body stack-v" style={{ gap: 10 }}>
            {/* Quick index overlay toggle chips */}
            <div className="today-chip-strip">
              {data.indices.map((idxObj) => {
                const active = selectedIndexKeys.includes(idxObj.key);
                const c = INDEX_LINE_COLORS[idxObj.key] || '#94a3b8';
                return (
                  <button
                    key={idxObj.key}
                    type="button"
                    className={`today-idx-chip mono ${active ? 'is-on' : ''}`}
                    style={active ? { borderColor: c } : undefined}
                    onClick={() => toggleIndexKey(idxObj.key)}
                  >
                    <span className="today-chip-swatch" style={{ background: active ? c : 'var(--text-muted)' }} />
                    <span>{idxObj.name}</span>
                    <strong className={mktTone(idxObj.chg_pct)}>{fmtSignedPct(idxObj.chg_pct)}</strong>
                  </button>
                );
              })}
            </div>

            <EChartBox
              option={intradayOption}
              height={isMobile ? (showExcessSub ? 300 : 240) : showExcessSub ? 390 : 310}
              merge
            />

            {/* Five-Bucket Intraday Contribution Bar */}
            {focusedPortfolio && focusedPortfolio.bucket_contribs.length > 0 && (
              <div className="today-bucket-strip mono">
                <span className="text-muted" style={{ fontSize: 11 }}>
                  <Layers size={11} style={{ verticalAlign: -1, marginRight: 4 }} />
                  资产桶当日贡献 ({focusedPortfolio.name.replace(/^TriLeg\s*/i, '')}):
                </span>
                {focusedPortfolio.bucket_contribs.map((b) => (
                  <span key={b.bucket} className="today-bucket-pill">
                    <span className="text-muted">{b.bucket}</span>
                    <strong className={mktTone(b.contrib_pp)}>{fmtSignedPp(b.contrib_pp)}</strong>
                    <span className="text-muted" style={{ fontSize: 10 }}>({b.weight_pct.toFixed(0)}%)</span>
                  </span>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Desktop Right Column: Holding Contribution Bar Breakdown */}
        {!isMobile && focusedPortfolio && (
          <section className="panel today-contrib-panel">
            <div className="panel-header">
              <h2 className="panel-title">当日贡献拆解 (pp)</h2>
              <span className="mono text-muted" style={{ fontSize: 11 }}>点击叠加分时</span>
            </div>
            <div className="panel-body today-contrib-list">
              {focusedPortfolio.holdings.map((h) => {
                const widthPct = Math.min(100, (Math.abs(h.contrib_pp) / maxAbsContrib) * 100);
                const isUp = h.contrib_pp >= 0;
                const isSelected = overlayHoldingCode === h.code;
                return (
                  <button
                    key={h.code}
                    type="button"
                    className={`today-contrib-row ${isSelected ? 'is-selected' : ''}`}
                    onClick={() => setOverlayHoldingCode((prev) => (prev === h.code ? null : h.code))}
                    title={`点击在左侧主图叠加 ${h.name} (${h.code}) 分时曲线`}
                  >
                    <div className="today-contrib-top">
                      <span className="today-contrib-name">
                        {h.name}
                        {h.status === 'halted_or_no_trade' && <span className="today-mini-tag">停</span>}
                      </span>
                      <span className={`mono ${mktTone(h.contrib_pp)}`} style={{ fontWeight: 700, fontSize: 12 }}>
                        {fmtSignedPp(h.contrib_pp)}
                      </span>
                    </div>
                    <div className="today-contrib-bar-track">
                      <div
                        className="today-contrib-bar-fill"
                        style={{
                          width: `${Math.max(3, widthPct)}%`,
                          background: isUp ? 'var(--mkt-up)' : 'var(--mkt-down)',
                        }}
                      />
                    </div>
                    <div className="today-contrib-meta mono text-muted">
                      <span>{h.code.slice(0, 6)} · 仓位 {h.weight_pct.toFixed(1)}%</span>
                      <span className={mktTone(h.chg_pct)}>{fmtSignedPct(h.chg_pct)}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        )}
      </div>

      {/* Mobile Segmented Switcher */}
      {isMobile && (
        <div className="sub-tabs" role="tablist">
          <button
            type="button"
            className={`sub-tab ${mobileSection === 'holdings' ? 'active' : ''}`}
            onClick={() => setMobileSection('holdings')}
          >
            持仓明细 ({focusedPortfolio?.holdings.length || 0})
          </button>
          <button
            type="button"
            className={`sub-tab ${mobileSection === 'contrib' ? 'active' : ''}`}
            onClick={() => setMobileSection('contrib')}
          >
            贡献拆解
          </button>
          <button
            type="button"
            className={`sub-tab ${mobileSection === 'market' ? 'active' : ''}`}
            onClick={() => setMobileSection('market')}
          >
            大类与行业
          </button>
        </div>
      )}

      {/* Mobile Contribution Tab */}
      {isMobile && mobileSection === 'contrib' && focusedPortfolio && (
        <section className="panel">
          <div className="panel-body today-contrib-list">
            {focusedPortfolio.holdings.map((h) => {
              const widthPct = Math.min(100, (Math.abs(h.contrib_pp) / maxAbsContrib) * 100);
              const isUp = h.contrib_pp >= 0;
              return (
                <button
                  key={h.code}
                  type="button"
                  className={`today-contrib-row ${overlayHoldingCode === h.code ? 'is-selected' : ''}`}
                  onClick={() => setOverlayHoldingCode((prev) => (prev === h.code ? null : h.code))}
                >
                  <div className="today-contrib-top">
                    <span className="today-contrib-name">{h.name}</span>
                    <span className={`mono ${mktTone(h.contrib_pp)}`} style={{ fontWeight: 700 }}>
                      {fmtSignedPp(h.contrib_pp)} ({fmtSignedMoney(h.contrib_yuan)})
                    </span>
                  </div>
                  <div className="today-contrib-bar-track">
                    <div
                      className="today-contrib-bar-fill"
                      style={{
                        width: `${Math.max(3, widthPct)}%`,
                        background: isUp ? 'var(--mkt-up)' : 'var(--mkt-down)',
                      }}
                    />
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {/* 3. Market Panorama & 10-Sector Theme Pulse */}
      {(!isMobile || mobileSection === 'market') && (
        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">
              <span className="panel-tag">PANORAMA</span>
              市场主要指数 · 大类资产温度墙 & 今日主线行业强弱
            </h2>
            <span className="mono text-muted" style={{ fontSize: 11 }}>
              点击卡片可叠加/移除上方分时主图
            </span>
          </div>
          <div className="panel-body stack-v" style={{ gap: 12 }}>
            <div className="today-pano-grid">
              {[...equityIndices, ...macroIndices].map((idxObj) => {
                const isOn = selectedIndexKeys.includes(idxObj.key);
                return (
                  <button
                    key={idxObj.key}
                    type="button"
                    className={`today-pano-card ${isOn ? 'is-on' : ''}`}
                    onClick={() => toggleIndexKey(idxObj.key)}
                  >
                    <div className="today-pano-top">
                      <span className="today-pano-name">{idxObj.name}</span>
                      <span className={`mono today-pano-pct ${mktTone(idxObj.chg_pct)}`}>
                        {fmtSignedPct(idxObj.chg_pct)}
                      </span>
                    </div>
                    <div className="today-pano-mid">
                      <div className="mono">
                        <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)' }}>
                          {idxObj.last > 100 ? idxObj.last.toFixed(1) : idxObj.last.toFixed(3)}
                        </div>
                        <div className="text-muted" style={{ fontSize: 10 }}>
                          {idxObj.amount_yi != null && idxObj.amount_yi > 0
                            ? `${idxObj.amount_yi.toFixed(1)}亿`
                            : idxObj.code.slice(0, 6)}
                        </div>
                      </div>
                      <SparkSvg values={idxObj.spark} width={66} height={22} />
                    </div>
                  </button>
                );
              })}
            </div>

            {/* 10 Mainline Sector ETFs Strength Strip (single batch snapshot, zero extra fetches) */}
            {data.sectors.length > 0 && (
              <div>
                <div className="text-muted mono" style={{ fontSize: 11, marginBottom: 6 }}>
                  今日主线行业强弱条（策略核心行业池 10 只 ETF · 按实时涨跌排序）
                </div>
                <div className="today-sector-strip">
                  {data.sectors.map((s) => (
                    <div
                      key={s.code}
                      className={`today-sector-pill mono ${
                        s.chg_pct > 0 ? 'is-up' : s.chg_pct < 0 ? 'is-down' : ''
                      }`}
                      title={`${s.name} (${s.code}) 现价 ${s.price.toFixed(3)} · 成交 ${s.amount_yi}亿${
                        s.held_by.length ? ` · 当前持有：${s.held_by.join(', ')}` : ''
                      }`}
                    >
                      <span className="today-sector-name">
                        {s.name}
                        {s.held_by.length > 0 && <em className="today-held-dot">持</em>}
                      </span>
                      <strong className={mktTone(s.chg_pct)}>{fmtSignedPct(s.chg_pct)}</strong>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* 4. Focused Portfolio Realtime Holdings Detail */}
      {(!isMobile || mobileSection === 'holdings') && focusedPortfolio && (
        <section className="panel">
          <div className="panel-header" style={{ flexWrap: 'wrap', gap: 8 }}>
            <h2 className="panel-title">
              <span className="panel-tag">HOLDINGS</span>
              {focusedPortfolio.name.replace(/^TriLeg\s*/i, '')} · 当日持仓实时明细 ({sortedHoldings.length})
            </h2>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {(
                [
                  ['contrib', '按当日贡献'],
                  ['chg', '按涨跌幅'],
                  ['weight', '按仓位'],
                ] as Array<[SortKey, string]>
              ).map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  className={`btn btn-sm ${sortKey === k ? 'btn-primary' : ''}`}
                  onClick={() => setSortKey(k)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="panel-body" style={{ padding: isMobile ? 10 : 0 }}>
            {!isMobile ? (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>标的 / 大类</th>
                      <th className="num">现价 / 昨收</th>
                      <th className="num">今日涨跌</th>
                      <th className="num">开盘股数</th>
                      <th className="num">实时权重</th>
                      <th className="num">今日贡献 (pp / ¥)</th>
                      <th>状态</th>
                      <th className="num">当日分时</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sortedHoldings.map((h) => (
                      <tr
                        key={h.code}
                        style={{ cursor: 'pointer' }}
                        onClick={() => setOverlayHoldingCode((prev) => (prev === h.code ? null : h.code))}
                        title="点击在上方分时主图叠加此持仓曲线"
                      >
                        <td>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                            <strong>{h.name}</strong>
                            <span className="badge badge-queued" style={{ fontSize: 10 }}>
                              {h.bucket}
                            </span>
                            {h.is_qdii && (
                              <span className="badge badge-cancelled" style={{ fontSize: 10 }}>
                                QDII
                              </span>
                            )}
                          </div>
                          <div className="mono text-muted" style={{ fontSize: 11 }}>{h.code}</div>
                        </td>
                        <td className="num mono">
                          <div>{h.last.toFixed(3)}</div>
                          <div className="text-muted" style={{ fontSize: 11 }}>昨 {h.prev_close.toFixed(3)}</div>
                        </td>
                        <td className={`num mono ${mktTone(h.chg_pct)}`} style={{ fontWeight: 700 }}>
                          {fmtSignedPct(h.chg_pct)}
                        </td>
                        <td className="num mono">{h.shares_sod.toLocaleString()}</td>
                        <td className="num mono">{h.weight_pct.toFixed(1)}%</td>
                        <td className="num mono">
                          <div className={mktTone(h.contrib_pp)} style={{ fontWeight: 700 }}>
                            {fmtSignedPp(h.contrib_pp)}
                          </div>
                          <div className={`text-muted ${mktTone(h.contrib_yuan)}`} style={{ fontSize: 11 }}>
                            {fmtSignedMoney(h.contrib_yuan)}
                          </div>
                        </td>
                        <td>
                          {h.status === 'halted_or_no_trade' ? (
                            <span className="badge badge-cancelled">停牌/无成交</span>
                          ) : h.status === 'stale' ? (
                            <span className="badge badge-cancelled">滞后 {formatMinuteLabel(h.last_minute)}</span>
                          ) : h.status === 'missing' ? (
                            <span className="badge badge-failed">行情缺失</span>
                          ) : (
                            <span className="badge badge-done">正常</span>
                          )}
                        </td>
                        <td className="num">
                          <SparkSvg values={h.spark} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="mobile-fin-list">
                {sortedHoldings.map((h) => (
                  <div
                    key={h.code}
                    className="mobile-fin-card"
                    onClick={() => setOverlayHoldingCode((prev) => (prev === h.code ? null : h.code))}
                  >
                    <div className="mfc-top">
                      <div>
                        <strong>{h.name}</strong>{' '}
                        <span className="mono text-muted" style={{ fontSize: 11 }}>{h.code.slice(0, 6)}</span>
                        <span className="badge badge-queued" style={{ marginLeft: 6, fontSize: 10 }}>{h.bucket}</span>
                        {h.status === 'halted_or_no_trade' && (
                          <span className="badge badge-cancelled" style={{ marginLeft: 4, fontSize: 10 }}>停牌</span>
                        )}
                      </div>
                      <strong className={`mono ${mktTone(h.chg_pct)}`}>{fmtSignedPct(h.chg_pct)}</strong>
                    </div>
                    <div className="mfc-grid mono">
                      <div>
                        <span>现价 / 仓位</span>
                        <strong>{h.last.toFixed(3)} · {h.weight_pct.toFixed(1)}%</strong>
                      </div>
                      <div>
                        <span>当日贡献</span>
                        <strong className={mktTone(h.contrib_pp)}>
                          {fmtSignedPp(h.contrib_pp)} ({fmtSignedMoney(h.contrib_yuan)})
                        </strong>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <SparkSvg values={h.spark} width={60} height={20} />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}

      {/* 5. Footer Link Summary to Paper View (no duplication) */}
      {focusedPortfolio && (
        <div className="panel">
          <div className="panel-body today-link-strip mono">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', fontSize: 12 }}>
              <span>
                下个交易日 ({focusedPortfolio.basis.next_preview_date || '待更新'}) 09:30 预估指令：
                <strong>
                  {focusedPortfolio.basis.next_preview_order_count > 0
                    ? `${focusedPortfolio.basis.next_preview_order_count} 笔`
                    : 'HOLD 无需调仓'}
                </strong>
                {focusedPortfolio.basis.next_preview_stage === 'final_t_nav' && ' (21:30 终稿)'}
              </span>
              {focusedPortfolio.basis.weighted_premium_pct != null && (
                <span className="text-muted">
                  · 昨日加权溢价 {focusedPortfolio.basis.weighted_premium_pct.toFixed(2)}%
                </span>
              )}
            </div>
            <button type="button" className="btn btn-sm btn-primary" onClick={onGoToPaper}>
              去模拟盘看指令单与实盘对账 <ArrowRight size={12} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
