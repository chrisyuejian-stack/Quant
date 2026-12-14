import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { AlertTriangle, ArrowLeft, Clock, Copy, Download, Pause, Play, Square } from 'lucide-react';
import { getArtifactState, getArtifactUrl, getJobLive, getReferenceIndex } from '../api/client';
import type {
  CurveArtifact,
  JobLiveSnapshot,
  JobRecord,
  JobWithRun,
  PositionsArtifact,
  ReferenceSeriesResponse,
  RunnerStatus,
  SignalsArtifact,
  TransactionsArtifact,
} from '../types';
import {
  alignReferenceToDates,
  CHART_COLORS,
  compactJobId,
  computeAllocationExperience,
  DARK_AXIS_LABEL,
  DARK_AXIS_LINE,
  DARK_LEGEND_BASE,
  DARK_SPLIT_LINE,
  darkDataZoom,
  darkTooltip,
  DYNAMIC_SLEEVE_PALETTE,
  getCategoryColor,
  inferTrackInfo,
  REFERENCE_INDICES,
  useIsMobile,
  type LegendChipItem,
  type LinePattern,
} from '../utils/chartTheme';
import { evaluateFactorOverlay, evaluateReconcile } from '../utils/reconcileStatus';
import { formatLocalFull, formatLocalTimeOnly, formatRelativeAge, getEffectiveAssignIso } from '../utils/timeFormat';
import { ReferenceIndexSelect, SeriesLegendBar } from './ChartLegendBar';
import { EChartBox } from './EChartBox';
import { RiskEngineeringPanel } from './RiskEngineeringPanel';

interface JobDetailViewProps {
  item: JobWithRun | null;
  runner?: RunnerStatus | null;
  onBack: () => void;
  onClone: (job: JobRecord) => void;
  onCancel: (jobId: string) => void;
}

type DetailTab = 'overview' | 'risk' | 'positions' | 'transactions' | 'reconcile' | 'logs';
type LoadStatus = 'idle' | 'loading' | 'ready' | 'missing' | 'error';

interface ResourceBox<T> {
  status: LoadStatus;
  data: T | null;
  error?: string;
}

const STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  running: '运行中',
  uploading: '上传中',
  done: '已完成',
  failed: '失败',
  cancelled: '已取消',
};

const ALL_WHITE_ARTIFACTS = [
  'result.csv',
  'transaction.csv',
  'position.csv',
  'log.txt',
  'curve.json',
  'positions.json',
  'signals.json',
  'transactions.json',
] as const;

const SIGNAL_CHANNEL_LABELS: Record<string, string> = {
  raw_pos: 'Layer1 总仓位 (raw)',
  conf_pos: 'Layer1 总仓位 (confirmed)',
  raw_sc: 'Layer2A 小盘权重 (raw)',
  conf_sc: 'Layer2A 小盘权重 (confirmed)',
  raw_act: 'Factor Health 主动比例 (raw)',
  conf_act: 'Factor Health 主动比例 (confirmed)',
};

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

function toneClass(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'text-muted';
  return v >= 0 ? 'text-up' : 'text-down';
}

function lastFinite(arr?: (number | null)[]): number | null {
  if (!arr) return null;
  for (let i = arr.length - 1; i >= 0; i--) {
    const v = arr[i];
    if (v !== null && v !== undefined && Number.isFinite(v)) return v;
  }
  return null;
}

function heatBg(v: number): { bg: string; fg: string } {
  if (v >= 8) return { bg: 'rgba(255, 90, 110, 0.52)', fg: '#fff1f2' };
  if (v >= 3) return { bg: 'rgba(255, 90, 110, 0.28)', fg: '#fda4af' };
  if (v > 0) return { bg: 'rgba(255, 90, 110, 0.14)', fg: '#fecdd3' };
  if (v <= -8) return { bg: 'rgba(46, 189, 133, 0.52)', fg: '#ecfdf5' };
  if (v <= -3) return { bg: 'rgba(46, 189, 133, 0.28)', fg: '#6ee7b7' };
  if (v < 0) return { bg: 'rgba(46, 189, 133, 0.14)', fg: '#a7f3d0' };
  return { bg: 'rgba(148, 163, 184, 0.08)', fg: '#7388a6' };
}

function emptyRes<T>(): ResourceBox<T> {
  return { status: 'idle', data: null };
}

export function JobDetailView({ item, runner, onBack, onClone, onCancel }: JobDetailViewProps) {
  const isMobile = useIsMobile(768);
  const [tab, setTab] = useState<DetailTab>('overview');
  const [live, setLive] = useState<JobLiveSnapshot | null>(item?.live || null);
  const [livePaused, setLivePaused] = useState(false);

  const [curveRes, setCurveRes] = useState<ResourceBox<CurveArtifact>>(emptyRes);
  const [positionsRes, setPositionsRes] = useState<ResourceBox<PositionsArtifact>>(emptyRes);
  const [signalsRes, setSignalsRes] = useState<ResourceBox<SignalsArtifact>>(emptyRes);
  const [transactionsRes, setTransactionsRes] = useState<ResourceBox<TransactionsArtifact>>(emptyRes);
  const [logsRes, setLogsRes] = useState<ResourceBox<string>>(emptyRes);

  const [refCode, setRefCode] = useState<string>(() => {
    try {
      return window.localStorage.getItem('quant_ref_idx') || '';
    } catch {
      return '';
    }
  });
  const [refSeries, setRefSeries] = useState<ReferenceSeriesResponse | null>(null);
  const [refLoading, setRefLoading] = useState(false);
  const [refErr, setRefErr] = useState<string | null>(null);

  const curve = curveRes.data;
  const positions = positionsRes.data;
  const signals = signalsRes.data;
  const transactions = transactionsRes.data;
  const logs = logsRes.data || '';

  const [signalKey, setSignalKey] = useState<'total_pos' | 'smallcap' | 'active'>('total_pos');
  const [selectedRecordKeys, setSelectedRecordKeys] = useState<string[]>([]);
  const [txSearch, setTxSearch] = useState('');
  const [txSide, setTxSide] = useState('all');
  const [logLevel, setLogLevel] = useState('ALL');
  const [logSearch, setLogSearch] = useState('');
  const [logTailLimit, setLogTailLimit] = useState<number>(400);

  const jobId = item?.job.job_id;
  const status = item?.job.status;
  const benchmarkCode = item?.job.benchmark || '000852.XSHG';
  const isRunning = status === 'running' || status === 'uploading';
  const shouldLoadR2 = Boolean(jobId && status && status !== 'queued' && status !== 'running');
  const artifactFilesKey = (item?.run?.artifact_files || []).join(',');

  function handleChangeRef(code: string) {
    setRefCode(code);
    try {
      window.localStorage.setItem('quant_ref_idx', code);
    } catch {
      // ignore storage errors
    }
  }

  useEffect(() => {
    if (!refCode) {
      setRefSeries(null);
      setRefErr(null);
      setRefLoading(false);
      return;
    }
    let alive = true;
    setRefLoading(true);
    setRefErr(null);
    getReferenceIndex(refCode)
      .then((res) => {
        if (alive) setRefSeries(res);
      })
      .catch((e) => {
        if (alive) {
          setRefSeries(null);
          setRefErr((e as Error).message || '加载参考指数失败');
        }
      })
      .finally(() => {
        if (alive) setRefLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [refCode]);

  useEffect(() => {
    setLive(item?.live || null);
  }, [jobId, item?.live]);

  // Reset cached artifacts & log window when switching jobs
  useEffect(() => {
    setCurveRes(emptyRes());
    setPositionsRes(emptyRes());
    setSignalsRes(emptyRes());
    setTransactionsRes(emptyRes());
    setLogsRes(emptyRes());
    setSelectedRecordKeys([]);
    setLogTailLimit(400);
  }, [jobId]);

  useEffect(() => {
    const keys = signals?.custom_series ? Object.keys(signals.custom_series) : [];
    if (keys.length > 0) {
      setSelectedRecordKeys((prev) => {
        const valid = prev.filter((k) => keys.includes(k));
        return valid.length > 0 ? valid : keys.slice(0, 4);
      });
    } else {
      setSelectedRecordKeys([]);
    }
  }, [signals]);

  // 2s polling when running or uploading
  useEffect(() => {
    if (!jobId || !isRunning || livePaused) return;
    let active = true;
    const tick = async () => {
      const snap = await getJobLive(jobId);
      if (active && snap) setLive(snap);
    };
    tick();
    const timer = window.setInterval(tick, 2000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [jobId, isRunning, livePaused]);

  // Load R2 artifacts with explicit loading | ready | missing | error state
  useEffect(() => {
    if (!jobId || !shouldLoadR2) return;
    let active = true;

    setCurveRes((prev) => (prev.status === 'ready' ? prev : { status: 'loading', data: prev.data }));
    setPositionsRes((prev) => (prev.status === 'ready' ? prev : { status: 'loading', data: prev.data }));
    setSignalsRes((prev) => (prev.status === 'ready' ? prev : { status: 'loading', data: prev.data }));
    setTransactionsRes((prev) => (prev.status === 'ready' ? prev : { status: 'loading', data: prev.data }));
    setLogsRes((prev) => (prev.status === 'ready' ? prev : { status: 'loading', data: prev.data }));

    Promise.all([
      getArtifactState<CurveArtifact>(jobId, 'curve.json'),
      getArtifactState<PositionsArtifact>(jobId, 'positions.json'),
      getArtifactState<SignalsArtifact>(jobId, 'signals.json'),
      getArtifactState<TransactionsArtifact>(jobId, 'transactions.json'),
      getArtifactState<string>(jobId, 'log.txt'),
    ]).then(([c, p, s, t, l]) => {
      if (!active) return;
      setCurveRes(c.status === 'ready' ? { status: 'ready', data: c.data } : c.status === 'missing' ? { status: 'missing', data: null } : { status: 'error', data: null, error: c.message });
      setPositionsRes(p.status === 'ready' ? { status: 'ready', data: p.data } : p.status === 'missing' ? { status: 'missing', data: null } : { status: 'error', data: null, error: p.message });
      setSignalsRes(s.status === 'ready' ? { status: 'ready', data: s.data } : s.status === 'missing' ? { status: 'missing', data: null } : { status: 'error', data: null, error: s.message });
      setTransactionsRes(t.status === 'ready' ? { status: 'ready', data: t.data } : t.status === 'missing' ? { status: 'missing', data: null } : { status: 'error', data: null, error: t.message });
      setLogsRes(l.status === 'ready' ? { status: 'ready', data: l.data } : l.status === 'missing' ? { status: 'missing', data: null } : { status: 'error', data: null, error: l.message });
    });
    return () => {
      active = false;
    };
  }, [jobId, shouldLoadR2, status, artifactFilesKey]);

  const { liveChartOption, liveLegend } = useMemo<{
    liveChartOption: EChartsOption;
    liveLegend: LegendChipItem[];
  }>(() => {
    const pts = live?.live_curve || [];
    const stratName = '策略收益';
    const bmName = `基准 (${benchmarkCode})`;
    const patternMap: Record<string, LinePattern> = {
      [stratName]: 'solid',
      [bmName]: 'dashed',
    };
    const chips: LegendChipItem[] = [
      { name: stratName, color: CHART_COLORS.strategy, pattern: 'solid', valueText: fmtPct(live?.strategy_ret_pct) },
      { name: bmName, color: CHART_COLORS.benchmark, pattern: 'dashed', valueText: fmtPct(live?.benchmark_ret_pct) },
    ];
    return {
      liveLegend: chips,
      liveChartOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, data: [stratName, bmName] },
        grid: isMobile
          ? { left: 44, right: 10, top: 12, bottom: 28 }
          : { left: 54, right: 18, top: 34, bottom: 32 },
        xAxis: {
          type: 'category',
          data: pts.map((p) => p[0]),
          axisLine: DARK_AXIS_LINE,
          axisLabel: DARK_AXIS_LABEL,
        },
        yAxis: {
          type: 'value',
          axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
          splitLine: DARK_SPLIT_LINE,
        },
        series: [
          {
            name: stratName,
            type: 'line',
            color: CHART_COLORS.strategy,
            itemStyle: { color: CHART_COLORS.strategy },
            showSymbol: false,
            data: pts.map((p) => p[1]),
            lineStyle: { width: 2.3, color: CHART_COLORS.strategy },
          },
          {
            name: bmName,
            type: 'line',
            color: CHART_COLORS.benchmark,
            itemStyle: { color: CHART_COLORS.benchmark },
            showSymbol: false,
            data: pts.map((p) => p[2]),
            lineStyle: { width: 1.5, type: 'dashed', color: CHART_COLORS.benchmark },
          },
        ],
      },
    };
  }, [live, benchmarkCode, isMobile]);

  const alignedRef = useMemo(() => {
    if (!refCode || !refSeries || !curve?.dates.length) return null;
    const meta = REFERENCE_INDICES.find((x) => x.code === refCode);
    const values = alignReferenceToDates(refSeries.points, curve.dates);
    const label = `参考: ${meta?.name || refSeries.name} (${meta?.ticker || refSeries.ticker})`;
    return { label, values };
  }, [refCode, refSeries, curve]);

  const { equityAndDdOption, equityLegend } = useMemo<{
    equityAndDdOption: EChartsOption;
    equityLegend: LegendChipItem[];
  }>(() => {
    if (!curve) return { equityAndDdOption: {}, equityLegend: [] };
    const stratName = '策略累计收益';
    const bmName = `基准 (${benchmarkCode})`;
    const exName = '超额收益';
    const ddName = '动态回撤';

    const patternMap: Record<string, LinePattern> = {
      [stratName]: 'solid',
      [bmName]: 'solid',
      [exName]: 'dashed',
      [ddName]: 'area',
    };

    const chips: LegendChipItem[] = [
      {
        name: stratName,
        color: CHART_COLORS.strategy,
        pattern: 'solid',
        valueText: fmtPct(lastFinite(curve.strategy_ret)),
      },
      {
        name: bmName,
        color: CHART_COLORS.benchmark,
        pattern: 'solid',
        valueText: fmtPct(lastFinite(curve.benchmark_ret)),
      },
      {
        name: exName,
        color: CHART_COLORS.excess,
        pattern: 'dashed',
        valueText: fmtPct(lastFinite(curve.excess_ret)),
      },
    ];

    const series: NonNullable<EChartsOption['series']> = [
      {
        name: stratName,
        type: 'line',
        color: CHART_COLORS.strategy,
        itemStyle: { color: CHART_COLORS.strategy },
        showSymbol: false,
        data: curve.strategy_ret,
        lineStyle: { width: 2.4, color: CHART_COLORS.strategy },
      },
      {
        name: bmName,
        type: 'line',
        color: CHART_COLORS.benchmark,
        itemStyle: { color: CHART_COLORS.benchmark },
        showSymbol: false,
        data: curve.benchmark_ret,
        lineStyle: { width: 1.6, color: CHART_COLORS.benchmark },
      },
      {
        name: exName,
        type: 'line',
        color: CHART_COLORS.excess,
        itemStyle: { color: CHART_COLORS.excess },
        showSymbol: false,
        data: curve.excess_ret,
        lineStyle: { width: 1.4, type: 'dashed', color: CHART_COLORS.excess },
      },
    ];

    if (alignedRef && alignedRef.values.some((v) => v !== null)) {
      patternMap[alignedRef.label] = 'dashed';
      chips.push({
        name: alignedRef.label,
        color: CHART_COLORS.reference,
        pattern: 'dashed',
        valueText: fmtPct(lastFinite(alignedRef.values)),
      });
      series.push({
        name: alignedRef.label,
        type: 'line',
        color: CHART_COLORS.reference,
        itemStyle: { color: CHART_COLORS.reference },
        showSymbol: false,
        connectNulls: true,
        data: alignedRef.values,
        lineStyle: { width: 2.0, type: 'dashed', color: CHART_COLORS.reference },
      });
    }

    const minDd = curve.drawdown.length ? Math.min(...curve.drawdown) : 0;
    chips.push({
      name: ddName,
      color: CHART_COLORS.drawdown,
      pattern: 'area',
      valueText: `${minDd.toFixed(2)}%`,
    });

    series.push({
      name: ddName,
      type: 'line',
      color: CHART_COLORS.drawdown,
      itemStyle: { color: CHART_COLORS.drawdown },
      xAxisIndex: 1,
      yAxisIndex: 1,
      showSymbol: false,
      data: curve.drawdown,
      lineStyle: { width: 1.3, color: CHART_COLORS.drawdown },
      areaStyle: { color: 'rgba(46, 189, 133, 0.18)' },
    });

    return {
      equityLegend: chips,
      equityAndDdOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, type: 'scroll' },
        axisPointer: { link: [{ xAxisIndex: 'all' }] },
        grid: isMobile
          ? [
              { left: 44, right: 16, top: 12, height: '55%' },
              { left: 44, right: 16, top: '70%', height: '18%' },
            ]
          : [
              { left: 56, right: 20, top: 34, height: '54%' },
              { left: 56, right: 20, top: '68%', height: '20%' },
            ],
        dataZoom: darkDataZoom([0, 1], isMobile),
        xAxis: [
          {
            type: 'category',
            data: curve.dates,
            boundaryGap: false,
            axisLine: DARK_AXIS_LINE,
            axisLabel: { show: false },
          },
          {
            type: 'category',
            gridIndex: 1,
            data: curve.dates,
            boundaryGap: false,
            axisLine: DARK_AXIS_LINE,
            axisLabel: {
              ...DARK_AXIS_LABEL,
              hideOverlap: true,
              formatter: isMobile ? (v: string) => v.slice(2) : undefined,
            },
          },
        ],
        yAxis: [
          {
            type: 'value',
            axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
            splitLine: DARK_SPLIT_LINE,
          },
          {
            type: 'value',
            gridIndex: 1,
            max: 0,
            axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
            splitLine: DARK_SPLIT_LINE,
          },
        ],
        series,
      },
    };
  }, [curve, benchmarkCode, alignedRef, isMobile]);

  const { positionsOption, positionsLegend } = useMemo<{
    positionsOption: EChartsOption;
    positionsLegend: LegendChipItem[];
  }>(() => {
    if (!positions) return { positionsOption: {}, positionsLegend: [] };
    const patternMap: Record<string, LinePattern> = {};
    const chips: LegendChipItem[] = positions.categories.map((cat, idx) => {
      const color = getCategoryColor(cat, idx);
      patternMap[cat] = 'area';
      const arr = positions.weights[cat] || [];
      const latest = arr.length ? arr[arr.length - 1] : null;
      return {
        name: cat,
        color,
        pattern: 'area',
        valueText: latest !== null && latest !== undefined ? `${latest.toFixed(1)}%` : undefined,
      };
    });

    return {
      positionsLegend: chips,
      positionsOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, type: 'scroll', data: positions.categories },
        grid: isMobile
          ? { left: 42, right: 16, top: 12, bottom: 52 }
          : { left: 52, right: 18, top: 34, bottom: 48 },
        dataZoom: darkDataZoom(0, isMobile),
        xAxis: {
          type: 'category',
          boundaryGap: false,
          data: positions.dates,
          axisLine: DARK_AXIS_LINE,
          axisLabel: {
            ...DARK_AXIS_LABEL,
            hideOverlap: true,
            formatter: isMobile ? (v: string) => v.slice(2) : undefined,
          },
        },
        yAxis: {
          type: 'value',
          max: 100,
          axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
          splitLine: DARK_SPLIT_LINE,
        },
        series: positions.categories.map((cat, idx) => {
          const color = getCategoryColor(cat, idx);
          return {
            name: cat,
            type: 'line' as const,
            color,
            stack: 'alloc',
            showSymbol: false,
            areaStyle: { opacity: 0.72, color },
            lineStyle: { width: 1.0, color },
            itemStyle: { color },
            data: positions.weights[cat] || [],
          };
        }),
      },
    };
  }, [positions, isMobile]);

  const isRecordMode = Boolean(
    signals?.custom_series && Object.keys(signals.custom_series).length > 0,
  );

  const { recordSignalsOption, recordSignalsLegend } = useMemo<{
    recordSignalsOption: EChartsOption;
    recordSignalsLegend: LegendChipItem[];
  }>(() => {
    if (!signals?.custom_series) return { recordSignalsOption: {}, recordSignalsLegend: [] };
    const allKeys = Object.keys(signals.custom_series);
    const activeKeys = selectedRecordKeys.filter((k) => k in signals.custom_series!);
    const plotKeys = activeKeys.length > 0 ? activeKeys : allKeys.slice(0, 1);

    const patternMap: Record<string, LinePattern> = {};
    const chips: LegendChipItem[] = [];

    const seriesList: NonNullable<EChartsOption['series']> = plotKeys.map((key, idx) => {
      const entry = signals.custom_series![key]!;
      const allIdx = allKeys.indexOf(key);
      const color = DYNAMIC_SLEEVE_PALETTE[(allIdx >= 0 ? allIdx : idx) % DYNAMIC_SLEEVE_PALETTE.length];
      const label = entry.label || key;
      patternMap[label] = 'solid';
      const latest = lastFinite(entry.values);
      chips.push({
        name: label,
        color,
        pattern: 'solid',
        valueText:
          latest !== null
            ? Number.isInteger(latest)
              ? String(latest)
              : latest.toFixed(4).replace(/\.?0+$/, '')
            : undefined,
      });

      const breakerPoints =
        idx === 0
          ? (signals.breaker_events || [])
              .map((ev) => {
                if (!signals.rebalance_dates.length) return null;
                let dIdx = 0;
                for (let i = 0; i < signals.rebalance_dates.length; i++) {
                  if (signals.rebalance_dates[i] <= ev.date) dIdx = i;
                  else break;
                }
                const yVal = entry.values[dIdx] ?? latest ?? 0;
                return {
                  name: `${ev.date} ${ev.code}: ${ev.reason}`,
                  coord: [signals.rebalance_dates[dIdx], yVal],
                  value: '事件',
                  itemStyle: { color: '#f59e0b' },
                };
              })
              .filter(Boolean)
          : [];

      return {
        name: label,
        type: 'line' as const,
        color,
        itemStyle: { color },
        showSymbol: signals.rebalance_dates.length <= 45,
        symbolSize: 5,
        connectNulls: true,
        data: entry.values,
        lineStyle: { width: 2.2, color },
        markPoint:
          breakerPoints.length > 0
            ? {
                symbol: 'pin',
                symbolSize: isMobile ? 32 : 38,
                label: { fontSize: 8.5, color: '#080d15', fontWeight: 'bold' as const },
                tooltip: { formatter: '{b}' },
                data: breakerPoints as never,
              }
            : undefined,
      };
    });

    return {
      recordSignalsLegend: chips,
      recordSignalsOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, type: 'scroll' },
        grid: isMobile
          ? { left: 44, right: 16, top: 12, bottom: 52 }
          : { left: 54, right: 18, top: 34, bottom: 48 },
        dataZoom: darkDataZoom(0, isMobile),
        xAxis: {
          type: 'category',
          data: signals.rebalance_dates,
          axisLine: DARK_AXIS_LINE,
          axisLabel: {
            ...DARK_AXIS_LABEL,
            hideOverlap: true,
            formatter: isMobile ? (v: string) => v.slice(2) : undefined,
          },
        },
        yAxis: {
          type: 'value',
          scale: true,
          axisLabel: DARK_AXIS_LABEL,
          splitLine: DARK_SPLIT_LINE,
        },
        series: seriesList,
      },
    };
  }, [signals, selectedRecordKeys, isMobile]);

  const { signalsOption, signalsLegend } = useMemo<{
    signalsOption: EChartsOption;
    signalsLegend: LegendChipItem[];
  }>(() => {
    if (!signals) return { signalsOption: {}, signalsLegend: [] };
    const s = signals.series[signalKey];
    const stuckForSeries = signals.stuck_spells.filter((x) => x.series === signalKey);
    const markAreas = stuckForSeries.map((sp) => [
      {
        name: `卡档 ${sp.periods}期`,
        xAxis: sp.start_date,
        itemStyle: { color: 'rgba(251, 113, 133, 0.16)' },
      },
      { xAxis: sp.end_date },
    ]);

    const breakerPoints = (signals.breaker_events || [])
      .map((ev) => {
        if (!signals.rebalance_dates.length) return null;
        let idx = 0;
        for (let i = 0; i < signals.rebalance_dates.length; i++) {
          if (signals.rebalance_dates[i] <= ev.date) idx = i;
          else break;
        }
        const yVal = s.confirmed[idx] ?? 50;
        return {
          name: `${ev.date} ${ev.code}: ${ev.reason}`,
          coord: [signals.rebalance_dates[idx], yVal],
          value: '熔断',
          itemStyle: { color: '#f59e0b' },
        };
      })
      .filter(Boolean);

    const rawName = 'Raw 原始信号';
    const confName = 'Confirmed 确认档位';
    const patternMap: Record<string, LinePattern> = {
      [rawName]: 'dashed',
      [confName]: 'solid',
    };
    const chips: LegendChipItem[] = [
      { name: rawName, color: CHART_COLORS.rawSignal, pattern: 'dashed' },
      { name: confName, color: CHART_COLORS.confSignal, pattern: 'solid' },
    ];

    return {
      signalsLegend: chips,
      signalsOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, data: [rawName, confName] },
        grid: isMobile
          ? { left: 42, right: 16, top: 12, bottom: 52 }
          : { left: 52, right: 18, top: 34, bottom: 48 },
        dataZoom: darkDataZoom(0, isMobile),
        xAxis: {
          type: 'category',
          data: signals.rebalance_dates,
          axisLine: DARK_AXIS_LINE,
          axisLabel: {
            ...DARK_AXIS_LABEL,
            hideOverlap: true,
            formatter: isMobile ? (v: string) => v.slice(2) : undefined,
          },
        },
        yAxis: {
          type: 'value',
          min: 0,
          max: 105,
          axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
          splitLine: DARK_SPLIT_LINE,
        },
        series: [
          {
            name: rawName,
            type: 'line',
            color: CHART_COLORS.rawSignal,
            itemStyle: { color: CHART_COLORS.rawSignal },
            step: 'end',
            showSymbol: false,
            data: s.raw,
            lineStyle: { width: 1.5, type: 'dashed', color: CHART_COLORS.rawSignal },
          },
          {
            name: confName,
            type: 'line',
            color: CHART_COLORS.confSignal,
            itemStyle: { color: CHART_COLORS.confSignal },
            step: 'end',
            showSymbol: false,
            data: s.confirmed,
            lineStyle: { width: 2.3, color: CHART_COLORS.confSignal },
            markArea:
              markAreas.length > 0
                ? { data: markAreas as never, label: { color: '#fda4af', fontSize: 10 } }
                : undefined,
            markPoint:
              breakerPoints.length > 0
                ? {
                    symbol: 'pin',
                    symbolSize: isMobile ? 32 : 38,
                    label: { fontSize: 8.5, color: '#080d15', fontWeight: 'bold' },
                    tooltip: {
                      formatter: '{b}',
                    },
                    data: breakerPoints as never,
                  }
                : undefined,
          },
        ],
      },
    };
  }, [signals, signalKey, isMobile]);

  const symbolPnlOption = useMemo<EChartsOption>(() => {
    if (!transactions) return {};
    const sorted = [...transactions.by_symbol];
    const topPos = sorted.slice(0, 8);
    const botNeg = sorted.length > 8 ? sorted.slice(-6) : [];
    const mergedMap = new Map<string, (typeof sorted)[number]>();
    [...topPos, ...botNeg].forEach((x) => mergedMap.set(x.code, x));
    const display = Array.from(mergedMap.values()).sort((a, b) => a.realized_pnl - b.realized_pnl);

    return {
      backgroundColor: 'transparent',
      tooltip: {
        ...darkTooltip({}, '¥', isMobile),
        axisPointer: { type: 'shadow' },
      },
      grid: isMobile
        ? { left: 96, right: 16, top: 10, bottom: 26 }
        : { left: 118, right: 28, top: 12, bottom: 28 },
      xAxis: {
        type: 'value',
        splitNumber: isMobile ? 3 : 5,
        axisLine: DARK_AXIS_LINE,
        axisLabel: {
          ...DARK_AXIS_LABEL,
          hideOverlap: true,
          formatter: (val: number) =>
            isMobile && Math.abs(val) >= 10000
              ? `¥${(val / 10000).toFixed(1).replace(/\.0$/, '')}w`
              : `¥${val}`,
        },
        splitLine: DARK_SPLIT_LINE,
      },
      yAxis: {
        type: 'category',
        data: display.map((x) => x.name),
        axisLine: DARK_AXIS_LINE,
        axisLabel: { ...DARK_AXIS_LABEL, color: '#c8d6e8', fontSize: isMobile ? 10.5 : 11 },
      },
      series: [
        {
          name: '平仓盈亏',
          type: 'bar',
          data: display.map((x) => {
            const c = x.realized_pnl >= 0 ? CHART_COLORS.up : CHART_COLORS.down;
            return {
              value: x.realized_pnl,
              itemStyle: { color: c, borderRadius: x.realized_pnl >= 0 ? [0, 3, 3, 0] : [3, 0, 0, 3] },
            };
          }),
        },
      ],
    };
  }, [transactions, isMobile]);

  const { reconcileCurveOption, reconcileLegend } = useMemo<{
    reconcileCurveOption: EChartsOption;
    reconcileLegend: LegendChipItem[];
  }>(() => {
    if (!curve) return { reconcileCurveOption: {}, reconcileLegend: [] };
    const locName = '本地引擎收益';
    const refName = '聚宽官方参考';
    const patternMap: Record<string, LinePattern> = {
      [locName]: 'solid',
      [refName]: 'dashed',
    };
    const chips: LegendChipItem[] = [
      {
        name: locName,
        color: CHART_COLORS.strategy,
        pattern: 'solid',
        valueText: fmtPct(lastFinite(curve.strategy_ret)),
      },
      {
        name: refName,
        color: CHART_COLORS.jqRef,
        pattern: 'dashed',
        valueText: fmtPct(lastFinite(curve.ref_strategy_ret)),
      },
    ];
    return {
      reconcileLegend: chips,
      reconcileCurveOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, data: [locName, refName] },
        grid: isMobile
          ? { left: 44, right: 10, top: 12, bottom: 52 }
          : { left: 54, right: 18, top: 34, bottom: 44 },
        dataZoom: darkDataZoom(0, isMobile),
        xAxis: {
          type: 'category',
          data: curve.dates,
          boundaryGap: false,
          axisLine: DARK_AXIS_LINE,
          axisLabel: DARK_AXIS_LABEL,
        },
        yAxis: {
          type: 'value',
          axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
          splitLine: DARK_SPLIT_LINE,
        },
        series: [
          {
            name: locName,
            type: 'line',
            color: CHART_COLORS.strategy,
            itemStyle: { color: CHART_COLORS.strategy },
            showSymbol: false,
            data: curve.strategy_ret,
            lineStyle: { width: 2.3, color: CHART_COLORS.strategy },
          },
          {
            name: refName,
            type: 'line',
            color: CHART_COLORS.jqRef,
            itemStyle: { color: CHART_COLORS.jqRef },
            showSymbol: false,
            data: curve.ref_strategy_ret || [],
            lineStyle: { width: 1.9, type: 'dashed', color: CHART_COLORS.jqRef },
          },
        ],
      },
    };
  }, [curve, isMobile]);

  const heatmapYears = useMemo(() => {
    if (!curve?.monthly_returns) return [];
    const byYear: Record<number, Record<number, number>> = {};
    curve.monthly_returns.forEach((m) => {
      if (!byYear[m.year]) byYear[m.year] = {};
      byYear[m.year][m.month] = m.ret_pct;
    });
    return Object.entries(byYear)
      .map(([y, months]) => ({ year: Number(y), months }))
      .sort((a, b) => a.year - b.year);
  }, [curve]);

  const filteredTx = useMemo(() => {
    if (!transactions) return [];
    return transactions.items.filter((x) => {
      if (txSide !== 'all' && x.side !== txSide) return false;
      if (txSearch.trim()) {
        const q = txSearch.trim().toLowerCase();
        if (!`${x.code} ${x.name} ${x.date}`.toLowerCase().includes(q)) return false;
      }
      return true;
    });
  }, [transactions, txSide, txSearch]);

  const filteredLogLines = useMemo(() => {
    const raw = (logs || (isRunning ? live?.log_tail : '')) || '';
    return raw.split('\n').filter((line) => {
      if (!line.trim()) return false;
      if (logLevel !== 'ALL' && !line.includes(`- ${logLevel}`)) return false;
      if (logSearch.trim() && !line.toLowerCase().includes(logSearch.trim().toLowerCase())) return false;
      return true;
    });
  }, [isRunning, live, logs, logLevel, logSearch]);

  const visibleLogLines = useMemo(() => {
    if (filteredLogLines.length <= logTailLimit) return filteredLogLines;
    return filteredLogLines.slice(filteredLogLines.length - logTailLimit);
  }, [filteredLogLines, logTailLimit]);

  const signalReconcileRows = useMemo(() => {
    const sigObj = item?.run?.reconcile?.signals as Record<string, unknown> | undefined;
    if (!sigObj) return { channels: [], mismatches: [] };
    const channels = Object.keys(SIGNAL_CHANNEL_LABELS).map((ch) => {
      const matchText = String(sigObj[`${ch}_match`] ?? '—');
      const [hit, tot] = matchText.split('/').map(Number);
      const perfect = Number.isFinite(hit) && Number.isFinite(tot) && tot > 0 && hit === tot;
      return { key: ch, label: SIGNAL_CHANNEL_LABELS[ch], matchText, perfect };
    });
    const mismatches: { date: string; channel: string; local: unknown; ref: unknown }[] = [];
    for (const ch of Object.keys(SIGNAL_CHANNEL_LABELS)) {
      const arr = sigObj[`${ch}_mismatches`];
      if (Array.isArray(arr)) {
        for (const m of arr) {
          if (m && typeof m === 'object') {
            const rec = m as { date?: string; local?: unknown; ref?: unknown };
            mismatches.push({
              date: String(rec.date || '—'),
              channel: SIGNAL_CHANNEL_LABELS[ch] || ch,
              local: rec.local,
              ref: rec.ref,
            });
          }
        }
      }
    }
    mismatches.sort((a, b) => a.date.localeCompare(b.date));
    return { channels, mismatches };
  }, [item?.run?.reconcile?.signals]);

  if (!item) {
    return (
      <div className="panel">
        <div className="panel-body" style={{ textAlign: 'center', padding: 48, color: 'var(--text-muted)' }}>
          请先从任务队列选择一个回测任务查看实时动态或详细图表。
        </div>
      </div>
    );
  }

  const { job, run } = item;
  const idParts = compactJobId(job.job_id);
  const liveStamp = live?.updated_at || job.updated_at;
  const liveAgeMs = liveStamp ? Date.now() - Date.parse(liveStamp) : 0;
  const isStalled = isRunning && (!runner?.online || (Number.isFinite(liveAgeMs) && liveAgeMs > 60_000));
  const showLiveMonitor = job.status === 'running' || (job.status === 'uploading' && !curve);
  const showArtifactTabs = job.status !== 'running' && (job.status !== 'uploading' || Boolean(curve));

  const recCurve = run?.reconcile?.curve;
  const recDiffPp = recCurve?.return_diff_pp;
  const recEval = evaluateReconcile(run?.reconcile);
  const reconcileFailed = recEval.failed;
  const factorEval = evaluateFactorOverlay(run?.factor_overlay);
  const priceSourceText = run?.price_sources?.length ? run.price_sources.join('+') : job.price_mode || 'open';
  const trackInfo = inferTrackInfo(job.strategy);
  const allocExp = computeAllocationExperience(run, curve);
  const groupingModeLabel =
    positions?.grouping_mode === 'custom_groups'
      ? '策略自声明子腿'
      : positions?.grouping_mode === 'by_asset'
        ? '按单标的直出'
        : positions?.grouping_mode === 'by_asset_class'
          ? '大类资产自动归类'
          : positions?.grouping_mode === 'v219_sleeves'
            ? '核心卫星 6 子腿'
            : null;

  function renderMissingState(name: string, st: LoadStatus, errText?: string) {
    if (!shouldLoadR2) {
      return (
        <div className="text-muted" style={{ padding: 20, textAlign: 'center' }}>
          任务当前处于「{STATUS_LABEL[job.status] || job.status}」阶段，尚未生成 {name}。
        </div>
      );
    }
    if (st === 'loading' || st === 'idle') {
      return (
        <div className="text-muted mono" style={{ padding: 20, textAlign: 'center' }}>
          FETCH // 正在从 Cloudflare R2 读取 {name}...
        </div>
      );
    }
    if (st === 'missing') {
      return (
        <div className="alert-box alert-warn">
          <span>
            R2 上缺失产物文件 <strong className="mono">{name}</strong>（上传未完成或历史运行未包含该产物）。
          </span>
        </div>
      );
    }
    return (
      <div className="alert-box alert-danger">
        <span>
          读取 R2 产物 <strong className="mono">{name}</strong> 失败：{errText || '未知错误'}
        </span>
      </div>
    );
  }

  const uploadedSet = new Set(run?.artifact_files || []);

  const SUB_TABS: { key: DetailTab; full: string; short: string }[] = [
    { key: 'overview', full: '收益与分段总览', short: '总览' },
    { key: 'risk', full: '风险工程与持有体感', short: '风险·体感' },
    { key: 'positions', full: '仓位结构与策略信号', short: '仓位·信号' },
    { key: 'transactions', full: '成交明细与盈亏归因', short: '成交·归因' },
    { key: 'reconcile', full: '聚宽官方对账', short: '对账' },
    { key: 'logs', full: '完整日志与产物下载', short: '日志·下载' },
  ];

  return (
    <div className="stack-v">
      {/* Header bar — clean 2-row hierarchy on mobile */}
      <div className="panel">
        <div className="panel-header detail-header-bar">
          <div className="detail-nav-row">
            <button type="button" className="btn btn-sm" onClick={onBack}>
              <ArrowLeft size={14} /> 返回队列
            </button>

            <div className="detail-actions-right">
              <button type="button" className="btn btn-sm" onClick={() => onClone(job)}>
                <Copy size={13} /> 复制对照
              </button>
              {(isRunning || job.status === 'queued') && (
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={() => onCancel(job.job_id)}
                  disabled={job.cancel_requested}
                >
                  <Square size={12} /> {job.cancel_requested ? '取消中...' : '终止'}
                </button>
              )}
            </div>
          </div>

          <div className="detail-title-row">
            <h1 className="panel-title mono detail-job-title" title={job.job_id}>
              {isMobile ? idParts.shortLabel : job.job_id}
            </h1>
            <div className="detail-badges-wrap">
              <span className={`badge badge-${job.status}`}>{STATUS_LABEL[job.status] || job.status}</span>
              <span
                className={`badge mono ${trackInfo.track === 'track2' ? 'badge-uploading' : 'badge-running'}`}
                title={job.strategy}
              >
                {trackInfo.shortBadge}
              </span>
              {recEval.tier !== 'none' && (
                <span className={`badge ${recEval.badgeClass}`} title={recEval.reason}>
                  {recEval.shortLabel}
                </span>
              )}
              {factorEval.show && (
                <span className={`badge ${factorEval.badgeClass}`} title={factorEval.detailText}>
                  {factorEval.shortLabel}
                </span>
              )}
              <span className="badge badge-queued mono" title="实际撮合与估值价格列来源">
                PX // {priceSourceText}
              </span>
            </div>
          </div>

          <div className="detail-timeline-strip mono">
            <span className="detail-timeline-item">
              <Clock size={12} />
              <strong>派发</strong> {formatLocalFull(getEffectiveAssignIso(job, run))}
              {formatRelativeAge(getEffectiveAssignIso(job, run))
                ? ` (${formatRelativeAge(getEffectiveAssignIso(job, run))})`
                : ''}
            </span>
            {run?.started_at && (
              <span className="detail-timeline-item">
                <strong>开始运行</strong> {formatLocalTimeOnly(run.started_at)}
              </span>
            )}
            {run?.finished_at && (
              <span className="detail-timeline-item">
                <strong>完成</strong> {formatLocalTimeOnly(run.finished_at)}
                {run.elapsed_seconds != null ? ` (${run.elapsed_seconds.toFixed(1)}s)` : ''}
              </span>
            )}
            <span className="detail-timeline-item text-muted">
              {job.strategy.split('/').pop()} · {job.start_date} ~ {job.end_date} · {job.author}
            </span>
          </div>
        </div>

        {job.notes && (
          <div
            style={{
              padding: '9px 16px',
              fontSize: 12,
              color: 'var(--text-secondary)',
              background: 'var(--bg-subtle)',
              borderTop: '1px solid var(--border)',
            }}
          >
            <strong>备注：</strong>
            {job.notes}
            {Object.keys(job.params_override || {}).length > 0 && (
              <span className="mono" style={{ marginLeft: 10, color: 'var(--warn)', wordBreak: 'break-word' }}>
                覆盖参数: {JSON.stringify(job.params_override)}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Prominent warning banner when factor_overlay is placeholder or partial */}
      {factorEval.isWarning && (
        <div className="alert-box alert-warn" role="status">
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
            <AlertTriangle size={17} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>
              <strong>复权因子未完全就绪（<span className="mono">factor_overlay={run?.factor_overlay}</span>）：</strong>
              {factorEval.detailText}。
            </div>
          </div>
        </div>
      )}

      {/* Prominent top red banner when 3-gate reconciliation fails */}
      {reconcileFailed && (
        <div className="alert-box alert-danger" role="alert">
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>
              <strong>未通过聚宽官方对账验收：</strong>
              本地 <strong className="mono">{fmtPct(recCurve?.local_total_return_pct ?? run?.total_return_pct)}</strong>
              {' vs '}
              聚宽 <strong className="mono">{fmtPct(recCurve?.ref_total_return_pct)}</strong>
              {recEval.reason ? `（${recEval.reason}）` : ''}。
            </div>
          </div>
          <button type="button" className="btn btn-danger btn-sm" onClick={() => setTab('reconcile')}>
            对账差异明细 →
          </button>
        </div>
      )}

      {job.status === 'uploading' && (
        <div className={`live-banner ${isStalled ? 'stalled' : ''}`} style={{ marginBottom: 0 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              fontSize: 13,
              fontWeight: 600,
              color: isStalled ? 'var(--warn)' : 'var(--brand-bright)',
            }}
          >
            <AlertTriangle size={15} />
            {isStalled
              ? `上传阶段进度停滞（${!runner?.online ? 'Mac 离线' : '逾 60s 未确认'}）`
              : '回测计算已结束，正在向 Cloudflare R2 上传产物...'}
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            {curve
              ? '已从 R2 检测到完整净值曲线，下方直接展示完整图表。'
              : '暂未读到完整 curve.json，下方暂显示实时采样快照。'}
          </div>
        </div>
      )}

      {job.status === 'done' && run?.error && (
        <div className="alert-box alert-warn">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <AlertTriangle size={15} style={{ flexShrink: 0 }} />
            <span>
              <strong>部分产物告警：</strong>
              {run.error}
            </span>
          </div>
        </div>
      )}

      {/* LIVE RUNNING MONITOR */}
      {showLiveMonitor && (
        <div className="stack-v">
          <div className={`live-banner ${isStalled ? 'stalled' : ''}`}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5, color: isStalled ? 'var(--warn)' : undefined }}>
                  {isStalled ? (
                    <>
                      进度停滞（{!runner?.online ? 'Mac 离线' : '逾 60s 无更新'}） · 最后模拟日{' '}
                      <span className="mono">{live?.current_date || '—'}</span>
                    </>
                  ) : (
                    <>
                      Mac mini 实时回测中 · 模拟日 <span className="mono">{live?.current_date || '准备中...'}</span>
                    </>
                  )}
                </div>
                <div className="text-muted mono" style={{ fontSize: 11.5 }}>
                  进度 {live?.days_done ?? 0} / {live?.total_days ?? 0} 天 ({live?.progress_pct?.toFixed(1) ?? '0.0'}%) · seq #{live?.seq ?? 0}
                </div>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setLivePaused((v) => !v)}>
                {livePaused ? <Play size={13} /> : <Pause size={13} />}
                {livePaused ? '恢复轮询' : '暂停刷新'}
              </button>
            </div>
            <div className="progress-track">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, live?.progress_pct || 0)}%`,
                  background: isStalled ? 'var(--warn)' : undefined,
                }}
              />
            </div>
          </div>

          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">LIVE // 累计收益</div>
              <div className={`kpi-value mono ${toneClass(live?.strategy_ret_pct)}`}>
                {fmtPct(live?.strategy_ret_pct)}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">BENCH // 基准收益</div>
              <div className="kpi-value mono">{fmtPct(live?.benchmark_ret_pct)}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">RISK // 最大回撤</div>
              <div className="kpi-value mono text-down">{live ? `${live.max_dd_pct.toFixed(2)}%` : '—'}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">EXEC // 成交·报错</div>
              <div className="kpi-value mono">
                {live?.trade_count ?? 0} /{' '}
                <span className={(live?.error_count ?? 0) > 0 ? 'text-err' : ''}>{live?.error_count ?? 0}</span>
              </div>
            </div>
          </div>

          <div className="grid-2">
            <section className="panel">
              <div className="panel-header">
                <h2 className="panel-title">
                  <span className="panel-tag">LIVE CURVE</span>
                  实时生长净值曲线
                </h2>
              </div>
              <div className="panel-body stack-v" style={{ gap: 10 }}>
                <div className="chart-header-bar">
                  <SeriesLegendBar items={liveLegend} />
                </div>
                <EChartBox option={liveChartOption} height={isMobile ? 260 : 300} />
              </div>
            </section>
            <section className="panel">
              <div className="panel-header">
                <h2 className="panel-title">
                  <span className="panel-tag">STDOUT</span>
                  实时运行日志流
                </h2>
              </div>
              <div className="panel-body">
                <div className="log-terminal" style={{ height: isMobile ? 260 : 344 }}>
                  {filteredLogLines.length === 0 ? '等待 Mac mini 推送首条日志...' : filteredLogLines.join('\n')}
                </div>
              </div>
            </section>
          </div>
        </div>
      )}

      {/* COMPLETED / HISTORICAL TABS */}
      {showArtifactTabs && (
        <div className="stack-v">
          {run && (
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-label">RET // 总收益</div>
                <div className={`kpi-value mono ${toneClass(run.total_return_pct)}`}>
                  {fmtPct(run.total_return_pct)}
                </div>
                <div className="kpi-sub mono">年化 {fmtPct(run.annualized_return_pct)}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">ALPHA // 超额</div>
                <div className={`kpi-value mono ${toneClass(run.excess_return_pct)}`}>{fmtPct(run.excess_return_pct)}</div>
                <div className="kpi-sub mono">
                  基准 {fmtPct(run.benchmark_return_pct)}
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">RISK // 最大回撤</div>
                <div className={`kpi-value mono ${run.max_drawdown_pct != null ? 'text-down' : 'text-muted'}`}>
                  {run.max_drawdown_pct !== undefined && run.max_drawdown_pct !== null ? `${run.max_drawdown_pct.toFixed(2)}%` : '—'}
                </div>
                <div className="kpi-sub mono">{run.max_drawdown_date || '—'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">SHARPE // 夏普</div>
                <div className="kpi-value mono">{run.sharpe_rf04?.toFixed(3) ?? '—'}</div>
                <div className="kpi-sub mono">rf=0%: {run.sharpe_rf0?.toFixed(2) ?? '—'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">CALMAR // 卡玛·水下期</div>
                <div className={`kpi-value mono ${toneClass(allocExp.calmar)}`}>
                  {allocExp.calmar !== null ? allocExp.calmar.toFixed(2) : '—'}
                </div>
                <div className="kpi-sub mono">
                  最长水下 {allocExp.maxUnderwaterDays !== null ? `${allocExp.maxUnderwaterDays}d` : '—'}
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">EXEC // 成交笔数</div>
                <div className="kpi-value mono">{run.trades?.count ?? '—'}</div>
                <div className="kpi-sub mono">费用 ¥{run.trades?.total_fee?.toFixed(0) ?? '—'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">SYS // 报错·耗时</div>
                <div className={`kpi-value mono ${(run.trades?.error_count ?? 0) > 0 ? 'text-warn' : ''}`}>
                  {run.trades?.error_count ?? 0}
                </div>
                <div className="kpi-sub mono">{run.elapsed_seconds ? `${run.elapsed_seconds.toFixed(1)}s` : '—'}</div>
              </div>
            </div>
          )}

          {job.status === 'failed' && run?.error && (
            <div className="panel">
              <div className="panel-header"><h2 className="panel-title text-err">失败报错信息</h2></div>
              <div className="panel-body">
                <div className="log-terminal">{run.error}</div>
              </div>
            </div>
          )}

          <section className="panel">
            <div className="sub-tabs" role="tablist">
              {SUB_TABS.map(({ key, full, short }) => (
                <button
                  key={key}
                  type="button"
                  role="tab"
                  aria-selected={tab === key}
                  className={`sub-tab ${tab === key ? 'active' : ''}`}
                  onClick={() => setTab(key)}
                >
                  <span className="hide-mobile">{full}</span>
                  <span className="show-mobile-inline">{short}</span>
                  {key === 'reconcile' && reconcileFailed ? ' (!)' : ''}
                </button>
              ))}
            </div>

            <div className="panel-body">
              {tab === 'overview' && (
                <div className="stack-v">
                  {curve ? (
                    <div className="stack-v" style={{ gap: 10 }}>
                      <div className="chart-header-bar">
                        <ReferenceIndexSelect
                          id="detail-ref-index-select"
                          value={refCode}
                          onChange={handleChangeRef}
                          loading={refLoading}
                          error={refErr}
                        />
                        <SeriesLegendBar items={equityLegend} />
                      </div>
                      <EChartBox option={equityAndDdOption} height={isMobile ? 350 : 430} />
                    </div>
                  ) : (
                    renderMissingState('curve.json', curveRes.status, curveRes.error)
                  )}

                  <div className="grid-2">
                    <div>
                      <h3 style={{ margin: '0 0 10px', fontSize: 13 }}>分年度与熊牛分段检验</h3>
                      <div className="table-wrap">
                        <table className="data-table compact-mobile-table">
                          <thead>
                            <tr>
                              <th>区间</th>
                              <th className="num">策略</th>
                              <th className="num">基准</th>
                              <th className="num">超额</th>
                              <th className="num">回撤</th>
                            </tr>
                          </thead>
                          <tbody>
                            {run?.segments &&
                              Object.entries(run.segments).map(([k, seg]) => (
                                <tr key={k} className="row-segment">
                                  <td>
                                    <strong>{k === 'bear_2023_2024' ? '下跌段' : k === 'bull_2024_2026' ? '上涨段' : k}</strong>
                                    <div className="mono text-muted" style={{ fontSize: 10.5 }}>
                                      {seg.start.slice(2)}~{seg.end.slice(2)}
                                    </div>
                                  </td>
                                  <td className={`num mono ${toneClass(seg.strategy_pct)}`}>{fmtPct(seg.strategy_pct)}</td>
                                  <td className="num mono">{fmtPct(seg.benchmark_pct)}</td>
                                  <td className={`num mono ${toneClass(seg.strategy_pct - seg.benchmark_pct)}`}>
                                    {fmtPct(seg.strategy_pct - seg.benchmark_pct)}
                                  </td>
                                  <td className="num mono text-down">{seg.max_dd_pct.toFixed(1)}%</td>
                                </tr>
                              ))}
                            {run?.annual &&
                              Object.entries(run.annual).map(([yr, a]) => (
                                <tr key={yr}>
                                  <td className="mono">{yr}</td>
                                  <td className={`num mono ${toneClass(a.strategy_pct)}`}>{fmtPct(a.strategy_pct)}</td>
                                  <td className="num mono">{fmtPct(a.benchmark_pct)}</td>
                                  <td className={`num mono ${toneClass(a.excess_pct)}`}>{fmtPct(a.excess_pct)}</td>
                                  <td className="num mono text-down">{a.max_dd_pct.toFixed(1)}%</td>
                                </tr>
                              ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    <div>
                      <h3 style={{ margin: '0 0 10px', fontSize: 13 }}>月度收益热力图 (%)</h3>
                      {/* Desktop 13-col heatmap */}
                      <div className="table-wrap desktop-table-wrap">
                        <table className="heatmap-table">
                          <thead>
                            <tr>
                              <th>年份</th>
                              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((m) => (
                                <th key={m}>{m}月</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {heatmapYears.map(({ year, months }) => (
                              <tr key={year}>
                                <td className="mono" style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>{year}</td>
                                {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((m) => {
                                  const val = months[m];
                                  if (val === undefined) return <td key={m} className="heatmap-cell text-muted">—</td>;
                                  const { bg, fg } = heatBg(val);
                                  return (
                                    <td key={m} className="heatmap-cell" style={{ background: bg, color: fg }}>
                                      {val > 0 ? `+${val.toFixed(1)}` : val.toFixed(1)}
                                    </td>
                                  );
                                })}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      {/* Mobile 4x3 year-grouped heatmap cards (zero horizontal scrolling!) */}
                      <div className="mobile-heatmap-stack">
                        {heatmapYears.map(({ year, months }) => (
                          <div key={year} className="mobile-heatmap-year">
                            <div className="mono mobile-heatmap-year-hdr">{year} 年月度分布</div>
                            <div className="mobile-heatmap-grid">
                              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((m) => {
                                const val = months[m];
                                const style = val !== undefined ? heatBg(val) : { bg: 'rgba(148,163,184,0.05)', fg: '#5f7492' };
                                return (
                                  <div
                                    key={m}
                                    className="mobile-heatmap-cell mono"
                                    style={{ background: style.bg, color: style.fg }}
                                  >
                                    <span className="mhc-month">{m}月</span>
                                    <strong className="mhc-val">
                                      {val === undefined ? '—' : val > 0 ? `+${val.toFixed(1)}%` : `${val.toFixed(1)}%`}
                                    </strong>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {tab === 'risk' && (
                <RiskEngineeringPanel curve={curve} positions={positions} />
              )}

              {tab === 'positions' && (
                <div className="stack-v">
                  <div className="stack-v" style={{ gap: 10 }}>
                    <div className="signal-header-row">
                      <h3 style={{ margin: 0, fontSize: 13 }}>
                        动态仓位结构堆叠图（期末占比直显于图例）
                      </h3>
                      {groupingModeLabel && (
                        <span className="badge badge-queued mono">{groupingModeLabel}</span>
                      )}
                    </div>
                    {positions ? (
                      <>
                        <div className="chart-header-bar">
                          <SeriesLegendBar items={positionsLegend} />
                        </div>
                        <EChartBox option={positionsOption} height={isMobile ? 290 : 340} />
                      </>
                    ) : (
                      renderMissingState('positions.json', positionsRes.status, positionsRes.error)
                    )}
                  </div>

                  <div className="stack-v" style={{ gap: 10 }}>
                    {isRecordMode && signals?.custom_series ? (
                      <>
                        <div className="signal-header-row">
                          <h3 style={{ margin: 0, fontSize: 13 }}>
                            策略内部信号与配置遥测 (<span className="mono">record</span>)
                          </h3>
                          <span className="badge badge-running mono">
                            RECORD // {Object.keys(signals.custom_series).length} 路序列
                          </span>
                        </div>
                        <div className="signal-chip-pool" role="group" aria-label="选择展示的 record 指标序列">
                          {Object.entries(signals.custom_series).map(([k, entry], idx) => {
                            const active = selectedRecordKeys.includes(k);
                            const color = DYNAMIC_SLEEVE_PALETTE[idx % DYNAMIC_SLEEVE_PALETTE.length];
                            return (
                              <button
                                key={k}
                                type="button"
                                className={`btn btn-sm mono ${active ? 'btn-primary' : ''}`}
                                style={active ? { borderColor: color } : undefined}
                                onClick={() =>
                                  setSelectedRecordKeys((prev) => {
                                    if (prev.includes(k)) {
                                      return prev.length > 1 ? prev.filter((x) => x !== k) : prev;
                                    }
                                    return [...prev, k];
                                  })
                                }
                              >
                                <span
                                  style={{
                                    display: 'inline-block',
                                    width: 8,
                                    height: 8,
                                    borderRadius: '50%',
                                    background: color,
                                  }}
                                />
                                {entry.label || k}
                              </button>
                            );
                          })}
                        </div>
                        <div className="chart-header-bar">
                          <SeriesLegendBar items={recordSignalsLegend} />
                        </div>
                        <EChartBox option={recordSignalsOption} height={isMobile ? 265 : 305} />
                        {signals.breaker_events && signals.breaker_events.length > 0 && (
                          <div style={{ fontSize: 12, color: 'var(--warn)', lineHeight: 1.6 }}>
                            共捕获 <strong>{signals.breaker_events.length}</strong> 条关键事件：
                            {signals.breaker_events.map((ev, i) => (
                              <span key={i} className="mono" style={{ marginLeft: 6, display: 'inline-block' }}>
                                [{ev.date} {ev.code}]
                              </span>
                            ))}
                          </div>
                        )}
                      </>
                    ) : signals && (signals.mode === 'empty' || signals.rebalance_dates.length === 0) ? (
                      <>
                        <div className="signal-header-row">
                          <h3 style={{ margin: 0, fontSize: 13 }}>策略内部信号与配置遥测</h3>
                        </div>
                        <div className="alert-box alert-info" style={{ fontSize: 12.5, lineHeight: 1.65 }}>
                          <div>
                            当前回测未输出 <span className="mono">record()</span> 遥测指标。在任意策略中调用聚宽标准{' '}
                            <code className="mono">record(指标名=数值, ...)</code>（及可选{' '}
                            <code className="mono">g.asset_groups = &#123;&apos;权益腿&apos;: [...]&#125;</code>），平台将自动生成可交互的多路信号曲线与子腿仓位归因，无需修改前端代码。
                          </div>
                        </div>
                      </>
                    ) : (
                      <>
                        <div className="signal-header-row">
                          <h3 style={{ margin: 0, fontSize: 13 }}>
                            Kernel 确认延迟与熔断诊断
                          </h3>
                          <div className="segmented-3col">
                            {(
                              [
                                ['total_pos', '总仓位'],
                                ['smallcap', '小盘权重'],
                                ['active', '主动比例'],
                              ] as ['total_pos' | 'smallcap' | 'active', string][]
                            ).map(([k, lbl]) => (
                              <button
                                key={k}
                                type="button"
                                className={`btn btn-sm ${signalKey === k ? 'btn-primary' : ''}`}
                                onClick={() => setSignalKey(k)}
                              >
                                {lbl}
                              </button>
                            ))}
                          </div>
                        </div>
                        {signals ? (
                          <>
                            <div className="chart-header-bar">
                              <SeriesLegendBar items={signalsLegend} />
                            </div>
                            <EChartBox option={signalsOption} height={isMobile ? 265 : 300} />
                            {signals.stuck_spells.length > 0 && (
                              <div style={{ fontSize: 12, color: 'var(--state-error)', lineHeight: 1.6 }}>
                                共检测到 <strong>{signals.stuck_spells.length}</strong> 段卡档区间：
                                {signals.stuck_spells.map((sp, i) => (
                                  <span key={i} className="mono" style={{ marginLeft: 6, display: 'inline-block' }}>
                                    [{sp.series}: {sp.start_date}~{sp.end_date} ({sp.periods}期)]
                                  </span>
                                ))}
                              </div>
                            )}
                            {signals.breaker_events && signals.breaker_events.length > 0 && (
                              <div style={{ fontSize: 12, color: 'var(--warn)', lineHeight: 1.6 }}>
                                共触发 <strong>{signals.breaker_events.length}</strong> 次熔断事件：
                                {signals.breaker_events.map((ev, i) => (
                                  <span key={i} className="mono" style={{ marginLeft: 6, display: 'inline-block' }}>
                                    [{ev.date} {ev.code}]
                                  </span>
                                ))}
                              </div>
                            )}
                          </>
                        ) : (
                          renderMissingState('signals.json', signalsRes.status, signalsRes.error)
                        )}
                      </>
                    )}
                  </div>

                  {positions && positions.latest_snapshot.length > 0 && (
                    <div>
                      <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>
                        期末持仓快照（{positions.latest_snapshot[0].date}）
                      </h3>
                      {/* Desktop Table */}
                      <div className="table-wrap desktop-table-wrap">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>标的</th>
                              <th>大类</th>
                              <th className="num">持股数</th>
                              <th className="num">收盘价</th>
                              <th className="num">市值</th>
                              <th className="num">浮盈</th>
                              <th className="num">仓位占比</th>
                            </tr>
                          </thead>
                          <tbody>
                            {positions.latest_snapshot.map((p) => (
                              <tr key={p.code}>
                                <td><strong>{p.name}</strong> <span className="mono text-muted">{p.code}</span></td>
                                <td>{p.category}</td>
                                <td className="num mono">{p.shares.toLocaleString()}</td>
                                <td className="num mono">{p.close.toFixed(3)}</td>
                                <td className="num mono">¥{p.market_value.toLocaleString()}</td>
                                <td className={`num mono ${p.float_pnl >= 0 ? 'text-up' : 'text-down'}`}>
                                  {p.float_pnl >= 0 ? '+' : ''}¥{p.float_pnl.toFixed(1)}
                                </td>
                                <td className="num mono">{p.weight_pct.toFixed(2)}%</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      {/* Mobile Brokerage Holding Cards */}
                      <div className="mobile-fin-list">
                        {positions.latest_snapshot.map((p) => (
                          <div key={p.code} className="mobile-fin-card">
                            <div className="mfc-top">
                              <div>
                                <strong>{p.name}</strong>{' '}
                                <span className="mono text-muted" style={{ fontSize: 11.5 }}>{p.code}</span>
                                <span className="badge badge-queued" style={{ marginLeft: 6 }}>{p.category}</span>
                              </div>
                              <div className="mono" style={{ fontWeight: 700 }}>
                                {p.weight_pct.toFixed(2)}%
                              </div>
                            </div>
                            <div className="mfc-grid mono">
                              <div>
                                <span>市值</span>
                                <strong>¥{p.market_value.toLocaleString()}</strong>
                              </div>
                              <div>
                                <span>数量 × 现价</span>
                                <strong>{p.shares.toLocaleString()} × {p.close.toFixed(3)}</strong>
                              </div>
                              <div style={{ textAlign: 'right' }}>
                                <span>浮动盈亏</span>
                                <strong className={p.float_pnl >= 0 ? 'text-up' : 'text-down'}>
                                  {p.float_pnl >= 0 ? '+' : ''}¥{p.float_pnl.toFixed(1)}
                                </strong>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {tab === 'transactions' && (
                <div className="stack-v">
                  {transactions ? (
                    <>
                      <div>
                        <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>单标的平仓盈亏贡献归因（Top 8 与 Bottom 6）</h3>
                        <EChartBox option={symbolPnlOption} height={isMobile ? 310 : 340} />
                      </div>

                      <div>
                        <div className="tx-filter-header">
                          <h3 style={{ margin: 0, fontSize: 13 }}>
                            逐笔成交明细（匹配 {filteredTx.length} 条，展示前 100 条）
                          </h3>
                          <div className="tx-filter-controls">
                            <input
                              className="input"
                              placeholder="搜索代码 / 名称 / 日期"
                              value={txSearch}
                              onChange={(e) => setTxSearch(e.target.value)}
                            />
                            <select className="select" value={txSide} onChange={(e) => setTxSide(e.target.value)}>
                              <option value="all">全部方向</option>
                              <option value="买">仅买入</option>
                              <option value="卖">仅卖出</option>
                            </select>
                          </div>
                        </div>

                        {/* Desktop Table */}
                        <div className="table-wrap desktop-table-wrap">
                          <table className="data-table">
                            <thead>
                              <tr>
                                <th>日期</th>
                                <th>标的</th>
                                <th>方向</th>
                                <th className="num">数量</th>
                                <th className="num">成交价</th>
                                <th className="num">成交额</th>
                                <th className="num">平仓盈亏</th>
                                <th className="num">手续费</th>
                              </tr>
                            </thead>
                            <tbody>
                              {filteredTx.slice(0, 100).map((t, idx) => (
                                <tr key={`${t.date}-${t.code}-${idx}`}>
                                  <td className="mono">{t.date}</td>
                                  <td><strong>{t.name}</strong> <span className="mono text-muted">{t.code}</span></td>
                                  <td>
                                    <span className={`badge ${t.side === '买' ? 'badge-buy' : 'badge-sell'}`}>{t.side}</span>
                                  </td>
                                  <td className="num mono">{t.shares}</td>
                                  <td className="num mono">{t.price.toFixed(3)}</td>
                                  <td className="num mono">¥{Math.abs(t.amount).toLocaleString()}</td>
                                  <td className={`num mono ${t.realized_pnl > 0 ? 'text-up' : t.realized_pnl < 0 ? 'text-down' : 'text-muted'}`}>
                                    {t.realized_pnl !== 0 ? `${t.realized_pnl > 0 ? '+' : ''}${t.realized_pnl.toFixed(1)}` : '—'}
                                  </td>
                                  <td className="num mono text-muted">¥{t.fee.toFixed(2)}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>

                        {/* Mobile Brokerage Execution Cards (交割单卡片) */}
                        <div className="mobile-fin-list">
                          {filteredTx.slice(0, 100).map((t, idx) => (
                            <div key={`${t.date}-${t.code}-${idx}`} className="mobile-fin-card">
                              <div className="mfc-top">
                                <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                                  <span className={`badge ${t.side === '买' ? 'badge-buy' : 'badge-sell'}`}>
                                    {t.side}
                                  </span>
                                  <strong>{t.name}</strong>
                                  <span className="mono text-muted" style={{ fontSize: 11.5 }}>{t.code}</span>
                                </div>
                                <span className="mono text-muted" style={{ fontSize: 11.5 }}>{t.date}</span>
                              </div>
                              <div className="mfc-grid mono">
                                <div>
                                  <span>成交价 × 股数</span>
                                  <strong>{t.price.toFixed(3)} × {Math.abs(t.shares)}</strong>
                                </div>
                                <div>
                                  <span>成交额 (费¥{t.fee.toFixed(1)})</span>
                                  <strong>¥{Math.abs(t.amount).toLocaleString()}</strong>
                                </div>
                                <div style={{ textAlign: 'right' }}>
                                  <span>平仓盈亏</span>
                                  <strong className={t.realized_pnl > 0 ? 'text-up' : t.realized_pnl < 0 ? 'text-down' : 'text-muted'}>
                                    {t.realized_pnl !== 0 ? `${t.realized_pnl > 0 ? '+' : ''}¥${t.realized_pnl.toFixed(1)}` : '—'}
                                  </strong>
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    </>
                  ) : (
                    renderMissingState('transactions.json', transactionsRes.status, transactionsRes.error)
                  )}
                </div>
              )}

              {tab === 'reconcile' && (
                <div className="stack-v">
                  {run?.reconcile ? (
                    <>
                      <div
                        className={`alert-box ${
                          recEval.tier === 'strict_pass'
                            ? 'alert-success'
                            : recEval.failed
                              ? 'alert-danger'
                              : 'alert-warn'
                        }`}
                      >
                        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                          <strong>{recEval.shortLabel}：</strong>
                          <span>{recEval.reason}</span>
                          {run.reconcile.curve?.passed !== undefined && (
                            <span className="mono" style={{ fontSize: 11.5, opacity: 0.9 }}>
                              [净值·日历门: {run.reconcile.curve.passed ? 'PASS' : 'FAIL'} | 成交股数·价差门:{' '}
                              {run.reconcile.transactions?.passed ? 'PASS' : 'FAIL'} | 6路信号门:{' '}
                              {run.reconcile.signals?.passed ? 'PASS' : 'FAIL'}]
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="kpi-grid">
                        <div className="kpi-card">
                          <div className="kpi-label">DIFF // 终点收益差</div>
                          <div className={`kpi-value mono ${reconcileFailed ? 'text-err' : Math.abs(recDiffPp ?? 0) <= 1 ? 'text-ok' : 'text-warn'}`}>
                            {recDiffPp !== null && recDiffPp !== undefined
                              ? `${recDiffPp >= 0 ? '+' : ''}${recDiffPp.toFixed(2)} pp`
                              : '—'}
                          </div>
                          <div className="kpi-sub mono">
                            {run.reconcile.curve?.max_return_diff_pp != null
                              ? `峰值日差 ${run.reconcile.curve.max_return_diff_pp.toFixed(2)} pp`
                              : '门槛：|偏差| ≤ 1.00 pp'}
                          </div>
                        </div>

                        <div className="kpi-card">
                          <div className="kpi-label">CORR // 日收益相关</div>
                          <div className={`kpi-value mono ${(run.reconcile.curve?.daily_return_corr ?? 0) >= 0.99 ? 'text-ok' : 'text-warn'}`}>
                            {run.reconcile.curve?.daily_return_corr?.toFixed(4) ?? '—'}
                          </div>
                          <div className="kpi-sub mono">
                            跟踪误差 {run.reconcile.curve?.annualized_tracking_error_pct ?? '—'}%
                          </div>
                        </div>

                        <div className="kpi-card">
                          <div className="kpi-label">MATCH // 召回·精确</div>
                          <div className="kpi-value mono" style={{ fontSize: isMobile ? 15.5 : 19 }}>
                            {run.reconcile.transactions?.recall_pct ?? '—'}% / {run.reconcile.transactions?.precision_pct ?? '—'}%
                          </div>
                          <div className="kpi-sub mono">
                            匹配 {run.reconcile.transactions?.matched_orders ?? '—'} / {run.reconcile.transactions?.unique_ref_orders ?? '—'} 笔
                          </div>
                        </div>

                        <div className="kpi-card">
                          <div className="kpi-label">QTY // 股数一致率</div>
                          <div
                            className={`kpi-value mono ${
                              run.reconcile.transactions?.qty_match_rate === undefined
                                ? 'text-muted'
                                : run.reconcile.transactions.qty_match_rate === 100
                                  ? 'text-ok'
                                  : 'text-err'
                            }`}
                          >
                            {run.reconcile.transactions?.qty_match_rate !== undefined
                              ? `${run.reconcile.transactions.qty_match_rate}%`
                              : '历史未计'}
                          </div>
                          <div className="kpi-sub mono">
                            {run.reconcile.transactions?.max_qty_diff !== undefined
                              ? `最大差 ${run.reconcile.transactions.max_qty_diff} 股 · ${
                                  run.reconcile.transactions.order_sequence_match ? '顺序一致' : '顺序有异'
                                }`
                              : '新任务自动校验股数'}
                          </div>
                        </div>

                        <div className="kpi-card">
                          <div className="kpi-label">FILL // 成交价·费差</div>
                          <div className="kpi-value mono">
                            {run.reconcile.transactions?.mean_price_diff_pct != null
                              ? `${run.reconcile.transactions.mean_price_diff_pct}%`
                              : '—'}
                          </div>
                          <div className="kpi-sub mono">
                            {run.reconcile.transactions?.max_fee_diff !== undefined
                              ? `费差≤¥${run.reconcile.transactions.max_fee_diff.toFixed(2)} · 额差≤¥${(
                                  run.reconcile.transactions.max_amount_diff ?? 0
                                ).toFixed(1)}`
                              : `中位价差 ${run.reconcile.transactions?.median_price_diff_pct ?? '—'}%`}
                          </div>
                        </div>

                        <div className="kpi-card">
                          <div className="kpi-label">COV // 日历·信号覆盖</div>
                          <div
                            className={`kpi-value mono ${
                              run.reconcile.curve?.calendar_match === false ? 'text-err' : 'text-ok'
                            }`}
                            style={{ fontSize: isMobile ? 15.5 : 19 }}
                          >
                            {run.reconcile.curve?.calendar_coverage_pct !== undefined
                              ? `${run.reconcile.curve.calendar_coverage_pct}%`
                              : `${run.reconcile.curve?.common_days ?? '—'}天`}
                          </div>
                          <div className="kpi-sub mono">
                            信号覆盖{' '}
                            {run.reconcile.signals?.coverage_pct !== undefined
                              ? `${run.reconcile.signals.coverage_pct}%`
                              : `${run.reconcile.signals?.common_rebalance_days ?? '—'}期`}
                          </div>
                        </div>
                      </div>

                      {curve ? (
                        <div className="stack-v" style={{ gap: 10 }}>
                          <h3 style={{ margin: 0, fontSize: 13 }}>本地回测 vs 聚宽官方净值叠加</h3>
                          <div className="chart-header-bar">
                            <SeriesLegendBar items={reconcileLegend} />
                          </div>
                          <EChartBox option={reconcileCurveOption} height={isMobile ? 290 : 330} />
                        </div>
                      ) : (
                        renderMissingState('curve.json', curveRes.status, curveRes.error)
                      )}

                      {run.reconcile.signals && (
                        <div className="stack-v">
                          <div>
                            <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>6 路信号逐调仓日一致率汇总</h3>
                            <div className="kpi-grid" style={{ marginBottom: 0 }}>
                              {signalReconcileRows.channels.map((ch) => (
                                <div key={ch.key} className="kpi-card" style={{ padding: '10px 12px' }}>
                                  <div className="kpi-label">{ch.label}</div>
                                  <div className={`kpi-value mono ${ch.perfect ? 'text-ok' : 'text-warn'}`} style={{ fontSize: 16 }}>
                                    {ch.matchText}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>

                          <div>
                            <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>
                              信号不一致调仓日明细（共 {signalReconcileRows.mismatches.length} 处）
                            </h3>
                            {signalReconcileRows.mismatches.length === 0 ? (
                              <div className="alert-box alert-success">
                                全部 6 路 Kernel 信号在所有共同调仓日上 100% 一致。
                              </div>
                            ) : (
                              <div className="table-wrap">
                                <table className="data-table compact-mobile-table">
                                  <thead>
                                    <tr>
                                      <th>调仓日</th>
                                      <th>通道</th>
                                      <th className="num">本地</th>
                                      <th className="num">聚宽</th>
                                      <th className="num">差(pp)</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {signalReconcileRows.mismatches.map((m, idx) => {
                                      const lv = typeof m.local === 'number' ? m.local : Number(m.local);
                                      const rv = typeof m.ref === 'number' ? m.ref : Number(m.ref);
                                      const delta = Number.isFinite(lv) && Number.isFinite(rv) ? lv - rv : null;
                                      return (
                                        <tr key={`${m.date}-${m.channel}-${idx}`}>
                                          <td className="mono">{m.date}</td>
                                          <td>{m.channel}</td>
                                          <td className="num mono">{String(m.local ?? '—')}</td>
                                          <td className="num mono">{String(m.ref ?? '—')}</td>
                                          <td className={`num mono ${delta !== null ? 'text-err' : 'text-muted'}`}>
                                            {delta !== null ? `${delta >= 0 ? '+' : ''}${delta.toFixed(1)}` : '—'}
                                          </td>
                                        </tr>
                                      );
                                    })}
                                  </tbody>
                                </table>
                              </div>
                            )}
                          </div>
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="text-muted" style={{ padding: 24, textAlign: 'center' }}>
                      该任务未启用聚宽官方对账基准（可在新建任务时勾选「启用聚宽官方回测逐笔对账」）。
                    </div>
                  )}
                </div>
              )}

              {tab === 'logs' && (
                <div className="stack-v">
                  {/* Direct download bar for all 8 whitelisted R2 artifacts */}
                  <div
                    style={{
                      padding: '12px 14px',
                      borderRadius: 6,
                      background: 'var(--bg-subtle)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div className="mono" style={{ fontSize: 11.5, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>
                      ARTIFACTS // R2 产物直链下载（8 文件）
                    </div>
                    <div className="artifact-download-grid">
                      {ALL_WHITE_ARTIFACTS.map((fname) => {
                        const knownPresent = uploadedSet.size === 0 || uploadedSet.has(fname);
                        return (
                          <a
                            key={fname}
                            href={getArtifactUrl(job.job_id, fname)}
                            download={`${job.job_id}_${fname}`}
                            className="btn btn-sm mono artifact-dl-btn"
                            style={{
                              textDecoration: 'none',
                              opacity: knownPresent ? 1 : 0.55,
                            }}
                            title={knownPresent ? `下载 ${fname}` : `记录中未列出 ${fname}，点击尝试下载`}
                          >
                            <Download size={12} /> {fname}
                          </a>
                        );
                      })}
                    </div>
                  </div>

                  {logsRes.status === 'ready' || (isRunning && live?.log_tail) ? (
                    <>
                      <div className="log-filter-bar">
                        <div className="log-filter-inputs">
                          <select
                            className="select"
                            value={logLevel}
                            onChange={(e) => {
                              setLogLevel(e.target.value);
                              setLogTailLimit(400);
                            }}
                          >
                            <option value="ALL">全部日志级别</option>
                            <option value="ERROR">仅 ERROR</option>
                            <option value="WARNING">仅 WARNING</option>
                            <option value="INFO">仅 INFO</option>
                          </select>
                          <input
                            className="input"
                            placeholder="搜索关键词（如 熔断 / 资金 / 信号日）"
                            value={logSearch}
                            onChange={(e) => {
                              setLogSearch(e.target.value);
                              setLogTailLimit(400);
                            }}
                          />
                        </div>
                        <div className="log-filter-meta">
                          <span className="text-muted mono" style={{ fontSize: 11.5 }}>
                            尾部 {visibleLogLines.length} / 共 {filteredLogLines.length} 行
                          </span>
                          <div style={{ display: 'flex', gap: 6 }}>
                            {filteredLogLines.length > visibleLogLines.length && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                onClick={() => setLogTailLimit((n) => n + 800)}
                              >
                                +800 行
                              </button>
                            )}
                            {logTailLimit > 400 && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                onClick={() => setLogTailLimit(400)}
                              >
                                重置 400 行
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                      <div className="log-terminal">
                        {visibleLogLines.length === 0 ? '无匹配日志行' : visibleLogLines.map((line, i) => {
                          const cls = line.includes('ERROR') ? 'log-line-err' : line.includes('WARNING') ? 'log-line-warn' : '';
                          return (
                            <span key={i} className={cls}>
                              {line}
                              {'\n'}
                            </span>
                          );
                        })}
                      </div>
                    </>
                  ) : (
                    renderMissingState('log.txt', logsRes.status, logsRes.error)
                  )}
                </div>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
