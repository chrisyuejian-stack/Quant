import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import {
  AlertTriangle,
  ArrowLeftRight,
  ChevronDown,
  ChevronUp,
  Clock,
  Plus,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import { getCompare, getReferenceIndex } from '../api/client';
import type { CompareResponse, JobWithRun, ReferenceSeriesResponse, StrategiesResponse } from '../types';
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
  inferTrackInfo,
  REFERENCE_INDICES,
  useIsMobile,
  type LegendChipItem,
  type LinePattern,
} from '../utils/chartTheme';
import { evaluateFactorOverlay, evaluateReconcile } from '../utils/reconcileStatus';
import {
  extractWaveTag,
  formatLocalFull,
  formatLocalShort,
  formatRelativeAge,
  getEffectiveAssignIso,
  getSortTimestampMs,
  matchesWorkspacePartition,
  type WorkspacePartition,
} from '../utils/timeFormat';
import { ReferenceIndexSelect, SeriesLegendBar } from './ChartLegendBar';
import { EChartBox } from './EChartBox';
import { ParamSweepPanel } from './ParamSweepPanel';
import { PortfolioBlenderPanel } from './PortfolioBlenderPanel';

interface CompareViewProps {
  allJobs: JobWithRun[];
  allDoneJobs: JobWithRun[];
  strategiesData: StrategiesResponse;
  selectedIds: string[];
  onChangeSelected: (ids: string[]) => void;
  onSelectJob: (jobId: string) => void;
  onSweepCreated: () => Promise<void>;
}

const SPEC_LABELS: Record<string, string> = {
  strategy: '策略文件',
  start_date: '开始日期',
  end_date: '结束日期',
  initial_cash: '初始资金',
  benchmark: '基准代码',
  price_mode: '撮合价模式',
};

type CompareSortKey = 'newest' | 'return_desc' | 'sharpe_desc' | 'dd_asc';

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

function toneClass(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'text-muted';
  return v >= 0 ? 'text-up' : 'text-down';
}

function fmtDelta(v?: number | null, base?: number | null, suffix = ' pp'): string {
  if (v === null || v === undefined || base === null || base === undefined) return '—';
  const d = v - base;
  return `${d >= 0 ? '+' : ''}${d.toFixed(2)}${suffix}`;
}

function lastFinite(arr?: (number | null)[]): number | null {
  if (!arr) return null;
  for (let i = arr.length - 1; i >= 0; i--) {
    const v = arr[i];
    if (v !== null && v !== undefined && Number.isFinite(v)) return v;
  }
  return null;
}

export function CompareView({
  allJobs,
  allDoneJobs,
  strategiesData,
  selectedIds,
  onChangeSelected,
  onSelectJob,
  onSweepCreated,
}: CompareViewProps) {
  const isMobile = useIsMobile(768);
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [partitionFilter, setPartitionFilter] = useState<WorkspacePartition>('all');
  const [waveFilter, setWaveFilter] = useState<string>('all');
  const [sortBy, setSortBy] = useState<CompareSortKey>('newest');
  const [searchText, setSearchText] = useState<string>('');
  const [browserOpen, setBrowserOpen] = useState<boolean>(() => selectedIds.length < 2);
  const [pickingSlot, setPickingSlot] = useState<number | null>(null);
  const [visibleCount, setVisibleCount] = useState<number>(24);
  const [viewMode, setViewMode] = useState<'compare' | 'blender' | 'sweep'>('compare');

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

  const activeIds = useMemo(() => selectedIds.slice(0, 4), [selectedIds]);
  const doneById = useMemo(
    () => new Map(allDoneJobs.map((item) => [item.job.job_id, item])),
    [allDoneJobs],
  );

  // Extract sorted unique Factory waves (newest first)
  const availableWaves = useMemo(() => {
    const set = new Set<string>();
    for (const { job } of allDoneJobs) {
      const w = extractWaveTag(job.job_id);
      if (w) set.add(w);
    }
    return Array.from(set).sort((a, b) => Number(b.slice(1)) - Number(a.slice(1)));
  }, [allDoneJobs]);

  const visibleDoneJobs = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    const filtered = allDoneJobs.filter(({ job }) => {
      if (!matchesWorkspacePartition(job, partitionFilter)) return false;
      const w = extractWaveTag(job.job_id);
      if (waveFilter === 'non_factory' && w !== null) return false;
      if (waveFilter !== 'all' && waveFilter !== 'non_factory' && w !== waveFilter) return false;
      if (q) {
        const hay = `${job.job_id} ${job.notes || ''} ${job.strategy} ${job.author} ${w || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const sorted = [...filtered];
    sorted.sort((a, b) => {
      if (sortBy === 'return_desc') {
        const va = a.run?.total_return_pct ?? -1e9;
        const vb = b.run?.total_return_pct ?? -1e9;
        return vb - va;
      }
      if (sortBy === 'sharpe_desc') {
        const va = a.run?.sharpe_rf04 ?? a.run?.sharpe_rf0 ?? -1e9;
        const vb = b.run?.sharpe_rf04 ?? b.run?.sharpe_rf0 ?? -1e9;
        return vb - va;
      }
      if (sortBy === 'dd_asc') {
        const va = a.run?.max_drawdown_pct ?? -1e9;
        const vb = b.run?.max_drawdown_pct ?? -1e9;
        return vb - va; // Closer to 0 (e.g. -3%) beats deeper (-15%)
      }
      const ta = getSortTimestampMs(a.job, a.run);
      const tb = getSortTimestampMs(b.job, b.run);
      if (tb !== ta) return tb - ta;
      return b.job.job_id.localeCompare(a.job.job_id);
    });
    return sorted;
  }, [allDoneJobs, partitionFilter, waveFilter, searchText, sortBy]);

  useEffect(() => {
    setVisibleCount(24);
  }, [partitionFilter, waveFilter, searchText, sortBy]);

  useEffect(() => {
    if (activeIds.length < 2) {
      setBrowserOpen(true);
    }
  }, [activeIds.length]);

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
    if (activeIds.length < 2) {
      setCompareData(null);
      setErr(null);
      setLoading(false);
      return;
    }
    let alive = true;
    setLoading(true);
    setErr(null);
    getCompare(activeIds)
      .then((res) => {
        if (alive) setCompareData(res);
      })
      .catch((e) => {
        if (alive) setErr((e as Error).message || '请求 /api/compare 对比对齐数据失败');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [activeIds]);

  const items = compareData?.items || [];
  const dates = compareData?.dates || [];
  const curves = compareData?.curves || {};
  const paramsDiff = compareData?.params_diff || [];
  const specDiff = useMemo(() => {
    if (compareData?.spec_diff) return compareData.spec_diff;
    const fields = ['strategy', 'start_date', 'end_date', 'initial_cash', 'benchmark', 'price_mode'] as const;
    return fields
      .map((key) => ({
        key,
        values: Object.fromEntries(items.map((it) => [it.job.job_id, it.job[key] ?? null])),
      }))
      .filter((d) => new Set(Object.values(d.values).map((v) => JSON.stringify(v))).size > 1);
  }, [compareData, items]);

  const specDiffSet = useMemo(() => new Set(specDiff.map((d) => d.key)), [specDiff]);

  const alignedRef = useMemo(() => {
    if (!refCode || !refSeries || !dates.length) return null;
    const meta = REFERENCE_INDICES.find((x) => x.code === refCode);
    const values = alignReferenceToDates(refSeries.points, dates);
    const label = `参考: ${meta?.name || refSeries.name} (${meta?.ticker || refSeries.ticker})`;
    return { label, values };
  }, [refCode, refSeries, dates]);

  const { overlayOption, overlayLegend } = useMemo<{
    overlayOption: EChartsOption;
    overlayLegend: LegendChipItem[];
  }>(() => {
    if (!dates.length || !items.length) return { overlayOption: {}, overlayLegend: [] };
    const retSeries: NonNullable<EChartsOption['series']> = [];
    const ddSeries: NonNullable<EChartsOption['series']> = [];
    const chips: LegendChipItem[] = [];
    const patternMap: Record<string, LinePattern> = {};

    items.forEach((it, idx) => {
      const c = curves[it.job.job_id];
      const color = CHART_COLORS.compare[idx % CHART_COLORS.compare.length];
      const dispId = isMobile ? compactJobId(it.job.job_id).shortLabel : it.job.job_id;
      const tag = `[${String.fromCharCode(65 + idx)}] ${dispId}`;
      const ddName = `[${String.fromCharCode(65 + idx)}] 回撤`;

      patternMap[tag] = 'solid';
      patternMap[ddName] = 'area';
      chips.push({
        name: tag,
        color,
        pattern: 'solid',
        valueText: fmtPct(it.run?.total_return_pct ?? lastFinite(c?.strategy_ret)),
      });

      retSeries.push({
        name: tag,
        type: 'line',
        color,
        itemStyle: { color },
        showSymbol: false,
        connectNulls: false,
        data: c?.strategy_ret || [],
        lineStyle: { width: idx === 0 ? 2.4 : 2.0, color },
      });
      ddSeries.push({
        name: ddName,
        type: 'line',
        color,
        itemStyle: { color },
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        connectNulls: false,
        data: c?.drawdown || [],
        lineStyle: { width: 1.3, color },
        areaStyle: { color: `${color}1f` },
      });
    });

    const seenBench = new Set<string>();
    items.forEach((it) => {
      const bmCode = it.job.benchmark || '000852.XSHG';
      if (seenBench.has(bmCode)) return;
      const c = curves[it.job.job_id];
      if (!c?.benchmark_ret) return;
      seenBench.add(bmCode);
      const bmName = `基准 (${bmCode})`;
      patternMap[bmName] = 'dashed';
      chips.push({
        name: bmName,
        color: CHART_COLORS.benchmark,
        pattern: 'dashed',
        valueText: fmtPct(lastFinite(c.benchmark_ret)),
      });
      retSeries.push({
        name: bmName,
        type: 'line',
        color: CHART_COLORS.benchmark,
        itemStyle: { color: CHART_COLORS.benchmark },
        showSymbol: false,
        connectNulls: false,
        data: c.benchmark_ret,
        lineStyle: { width: 1.4, type: 'dashed', color: CHART_COLORS.benchmark },
      });
    });

    if (alignedRef && alignedRef.values.some((v) => v !== null)) {
      patternMap[alignedRef.label] = 'dotted';
      chips.push({
        name: alignedRef.label,
        color: CHART_COLORS.compareRef,
        pattern: 'dotted',
        valueText: fmtPct(lastFinite(alignedRef.values)),
      });
      retSeries.push({
        name: alignedRef.label,
        type: 'line',
        color: CHART_COLORS.compareRef,
        itemStyle: { color: CHART_COLORS.compareRef },
        showSymbol: false,
        connectNulls: true,
        data: alignedRef.values,
        lineStyle: { width: 1.8, type: 'dotted', color: CHART_COLORS.compareRef },
      });
    }

    return {
      overlayLegend: chips,
      overlayOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, type: 'scroll' },
        axisPointer: { link: [{ xAxisIndex: 'all' }] },
        grid: isMobile
          ? [
              { left: 44, right: 16, top: 12, height: '54%' },
              { left: 44, right: 16, top: '69%', height: '19%' },
            ]
          : [
              { left: 54, right: 18, top: 34, height: '52%' },
              { left: 54, right: 18, top: '66%', height: '21%' },
            ],
        dataZoom: darkDataZoom([0, 1], isMobile),
        xAxis: [
          {
            type: 'category',
            data: dates,
            boundaryGap: false,
            axisLine: DARK_AXIS_LINE,
            axisLabel: { show: false },
          },
          {
            type: 'category',
            gridIndex: 1,
            data: dates,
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
        series: [...retSeries, ...ddSeries],
      },
    };
  }, [items, dates, curves, alignedRef, isMobile]);

  const { relativeOption, relativeLegend } = useMemo<{
    relativeOption: EChartsOption;
    relativeLegend: LegendChipItem[];
  }>(() => {
    const baseItem = items[0];
    const baseCurve = baseItem ? curves[baseItem.job.job_id] : null;
    if (!baseCurve?.strategy_ret || !dates.length || items.length < 2) {
      return { relativeOption: {}, relativeLegend: [] };
    }
    const chips: LegendChipItem[] = [];
    const patternMap: Record<string, LinePattern> = {};

    const series = items.slice(1).map((it, idx) => {
      const c = curves[it.job.job_id];
      const color = CHART_COLORS.compare[(idx + 1) % CHART_COLORS.compare.length];
      const sName = `[${String.fromCharCode(66 + idx)}] / [A] 相对超额`;
      const rel: (number | null)[] = dates.map((_, i) => {
        const ra = baseCurve.strategy_ret?.[i];
        const rb = c?.strategy_ret?.[i];
        if (ra === null || ra === undefined || rb === null || rb === undefined) return null;
        const baseEq = 1 + ra / 100;
        if (baseEq <= 0) return null;
        return Number((((1 + rb / 100) / baseEq - 1) * 100).toFixed(2));
      });
      patternMap[sName] = 'solid';
      chips.push({
        name: sName,
        color,
        pattern: 'solid',
        valueText: fmtPct(lastFinite(rel)),
      });
      return {
        name: sName,
        type: 'line' as const,
        color,
        itemStyle: { color },
        showSymbol: false,
        connectNulls: false,
        data: rel,
        lineStyle: { width: 2.1, color },
      };
    });

    return {
      relativeLegend: chips,
      relativeOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, type: 'scroll' },
        grid: isMobile
          ? { left: 44, right: 16, top: 12, bottom: 52 }
          : { left: 54, right: 18, top: 34, bottom: 44 },
        dataZoom: darkDataZoom(0, isMobile),
        xAxis: {
          type: 'category',
          data: dates,
          boundaryGap: false,
          axisLine: DARK_AXIS_LINE,
          axisLabel: {
            ...DARK_AXIS_LABEL,
            hideOverlap: true,
            formatter: isMobile ? (v: string) => v.slice(2) : undefined,
          },
        },
        yAxis: {
          type: 'value',
          axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
          splitLine: DARK_SPLIT_LINE,
        },
        series,
      },
    };
  }, [items, dates, curves, isMobile]);

  function assignCandidate(jobId: string) {
    const existingIdx = activeIds.indexOf(jobId);

    // If explicitly picking/replacing a targeted slot (A/B/C/D)
    if (pickingSlot !== null) {
      const next = [...activeIds];
      if (existingIdx >= 0 && existingIdx !== pickingSlot) {
        // Swap if the clicked job is already in another slot
        const targetOld = next[pickingSlot];
        next[pickingSlot] = jobId;
        if (targetOld) {
          next[existingIdx] = targetOld;
        } else {
          next.splice(existingIdx, 1);
        }
      } else if (pickingSlot < next.length) {
        next[pickingSlot] = jobId;
      } else if (next.length < 4) {
        next.push(jobId);
      }
      const dedup = Array.from(new Set(next)).slice(0, 4);
      onChangeSelected(dedup);
      setPickingSlot(null);
      if (dedup.length >= 2) setBrowserOpen(false);
      return;
    }

    // Standard toggle mode: click to add into next slot A -> B -> C -> D, or click active to remove
    if (existingIdx >= 0) {
      onChangeSelected(activeIds.filter((x) => x !== jobId));
    } else if (activeIds.length < 4) {
      const next = [...activeIds, jobId];
      onChangeSelected(next);
      if (next.length === 2) setBrowserOpen(false);
    }
  }

  function promoteToBaseline(idx: number) {
    if (idx <= 0 || idx >= activeIds.length) return;
    const next = [...activeIds];
    const [picked] = next.splice(idx, 1);
    next.unshift(picked);
    onChangeSelected(next);
  }

  function swapAB() {
    if (activeIds.length < 2) return;
    const next = [...activeIds];
    [next[0], next[1]] = [next[1], next[0]];
    onChangeSelected(next);
  }

  function removeSlot(idx: number) {
    onChangeSelected(activeIds.filter((_, i) => i !== idx));
    if (pickingSlot === idx) setPickingSlot(null);
  }

  function pickPresetRecent2() {
    const sorted = [...allDoneJobs].sort(
      (a, b) => getSortTimestampMs(b.job, b.run) - getSortTimestampMs(a.job, a.run),
    );
    const ids = sorted.slice(0, 2).map((x) => x.job.job_id);
    if (ids.length >= 2) {
      onChangeSelected(ids);
      setPickingSlot(null);
      setBrowserOpen(false);
    }
  }

  function pickPresetTop2Return() {
    const sorted = [...allDoneJobs].sort(
      (a, b) => (b.run?.total_return_pct ?? -1e9) - (a.run?.total_return_pct ?? -1e9),
    );
    const ids = sorted.slice(0, 2).map((x) => x.job.job_id);
    if (ids.length >= 2) {
      onChangeSelected(ids);
      setPickingSlot(null);
      setBrowserOpen(false);
    }
  }

  function pickPresetLiveVsLatest() {
    const liveCore = allDoneJobs.find(({ job }) => matchesWorkspacePartition(job, 'live_core'));
    const newest = allDoneJobs.find(({ job }) => job.job_id !== liveCore?.job.job_id);
    const ids = [liveCore?.job.job_id, newest?.job.job_id].filter((x): x is string => Boolean(x));
    if (ids.length >= 2) {
      onChangeSelected(ids);
      setPickingSlot(null);
      setBrowserOpen(false);
    } else {
      pickPresetRecent2();
    }
  }

  const slotCount = Math.min(4, Math.max(2, activeIds.length));
  const nextAutoSlotIdx = pickingSlot !== null ? pickingSlot : activeIds.length < 4 ? activeIds.length : null;
  const shownCandidates = visibleDoneJobs.slice(0, visibleCount);

  const baseRun = items[0]?.run;
  const anyReconcileFail = items.some((it) => evaluateReconcile(it.run?.reconcile).failed);
  const anyFactorWarn = items.some((it) => evaluateFactorOverlay(it.run?.factor_overlay).isWarning);

  return (
    <div className="stack-v">
      <section className="panel">
        <div className="panel-header">
          <div>
            <h1 className="panel-title">
              <span className="panel-tag">LAB</span>
              A/B 对比 · 组合拼装 · 参数高原
            </h1>
            <div className="text-muted hide-mobile" style={{ fontSize: 12, marginTop: 3 }}>
              A/B 对齐对比 · 在线多策略风险平价拼装（Portfolio Blender）· 防过拟合 1D/2D 参数高原扫描
            </div>
          </div>
          {viewMode !== 'sweep' && activeIds.length > 0 && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => {
                onChangeSelected([]);
                setPickingSlot(null);
                setBrowserOpen(true);
              }}
            >
              清空 ({activeIds.length})
            </button>
          )}
        </div>

        <div className="panel-body stack-v">
          <div className="workspace-bar-scroll">
            <div className="blender-mode-bar blender-mode-bar-3" role="tablist" aria-label="研究实验室模式切换">
              <button
                type="button"
                role="tab"
                aria-selected={viewMode === 'compare'}
                className={`track-pill ${viewMode === 'compare' ? 'active' : ''}`}
                onClick={() => setViewMode('compare')}
              >
                A/B 对比
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={viewMode === 'blender'}
                className={`track-pill ${viewMode === 'blender' ? 'active' : ''}`}
                onClick={() => setViewMode('blender')}
              >
                ★ 组合拼装
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={viewMode === 'sweep'}
                className={`track-pill ${viewMode === 'sweep' ? 'active' : ''}`}
                onClick={() => setViewMode('sweep')}
              >
                ⊞ 参数高原
              </button>
            </div>
          </div>

          {viewMode === 'sweep' ? (
            <ParamSweepPanel
              allJobs={allJobs}
              strategiesData={strategiesData}
              onSelectJob={onSelectJob}
              onSweepCreated={onSweepCreated}
            />
          ) : allDoneJobs.length < 2 ? (
            <div style={{ padding: 36, textAlign: 'center', color: 'var(--text-muted)' }}>
              至少需要 2 个已完成的回测任务才能开展 A/B 对比或组合拼装（可先切换上方「⊞ 参数高原」派发批量实验）。
            </div>
          ) : (
            <>
              {/* 1. Visual A / B / C / D Slot Dock */}
              <div className="compare-slot-dock">
                {Array.from({ length: slotCount }, (_, idx) => {
                  const jid = activeIds[idx];
                  const rec = jid ? doneById.get(jid) : undefined;
                  const letter = String.fromCharCode(65 + idx);
                  const color = CHART_COLORS.compare[idx % CHART_COLORS.compare.length];
                  const isPicking = pickingSlot === idx;
                  const roleLabel = idx === 0 ? '基准' : idx === 1 ? '对照' : `对照 ${letter}`;

                  if (!jid) {
                    return (
                      <button
                        key={`empty-${idx}`}
                        type="button"
                        className={`compare-slot-card is-empty ${isPicking ? 'is-picking' : ''}`}
                        onClick={() => {
                          setPickingSlot(idx);
                          setBrowserOpen(true);
                        }}
                      >
                        <div className="compare-slot-head">
                          <span className="compare-slot-letter mono" style={{ background: `${color}22`, color, borderColor: `${color}66` }}>
                            {letter} · {roleLabel}
                          </span>
                          <Plus size={14} className="text-muted" />
                        </div>
                        <div className="compare-slot-empty-hint">
                          {isPicking ? `请在下方点选任务填入 [${letter}]` : `点击选择 [${letter} ${roleLabel}] 任务`}
                        </div>
                      </button>
                    );
                  }

                  const idParts = compactJobId(jid);
                  const stratShort = rec?.job.strategy.split('/').pop() || '';
                  const sharpeVal = rec?.run?.sharpe_rf04 ?? rec?.run?.sharpe_rf0;

                  return (
                    <div
                      key={jid}
                      className={`compare-slot-card is-filled ${isPicking ? 'is-picking' : ''}`}
                      style={{ borderLeftColor: color }}
                    >
                      <div className="compare-slot-head">
                        <span className="compare-slot-letter mono" style={{ background: `${color}22`, color, borderColor: `${color}66` }}>
                          {letter} · {roleLabel}
                        </span>
                        <div className="compare-slot-btns">
                          {idx > 0 && (
                            <button
                              type="button"
                              className="compare-slot-mini-btn"
                              title="提升为基准 A"
                              onClick={() => promoteToBaseline(idx)}
                            >
                              设为A
                            </button>
                          )}
                          <button
                            type="button"
                            className="compare-slot-mini-btn"
                            title={`更换 [${letter}] 槽位任务`}
                            onClick={() => {
                              setPickingSlot(isPicking ? null : idx);
                              setBrowserOpen(true);
                            }}
                          >
                            {isPicking ? '取消' : '更换'}
                          </button>
                          <button
                            type="button"
                            className="compare-slot-mini-btn is-del"
                            aria-label={`移除 ${letter}`}
                            onClick={() => removeSlot(idx)}
                          >
                            <X size={12} />
                          </button>
                        </div>
                      </div>

                      <div className="compare-slot-name mono" title={jid}>
                        {idParts.slugPart}
                      </div>
                      <div className="compare-slot-sub mono text-muted">
                        <span>{stratShort || jid}</span>
                        {rec && getEffectiveAssignIso(rec.job, rec.run) && (
                          <span title={`派发: ${formatLocalFull(getEffectiveAssignIso(rec.job, rec.run))}`}>
                            派发 {formatLocalShort(getEffectiveAssignIso(rec.job, rec.run))}
                          </span>
                        )}
                      </div>

                      <div className="compare-slot-metrics mono">
                        <span className={toneClass(rec?.run?.total_return_pct)}>
                          收益 {fmtPct(rec?.run?.total_return_pct)}
                        </span>
                        <span className="text-down">
                          回撤 {rec?.run?.max_drawdown_pct != null ? `${rec.run.max_drawdown_pct.toFixed(2)}%` : '—'}
                        </span>
                        <span className="text-muted">
                          夏普 {sharpeVal != null ? sharpeVal.toFixed(2) : '—'}
                        </span>
                      </div>
                    </div>
                  );
                })}

                {activeIds.length >= 2 && activeIds.length < 4 && (
                  <button
                    type="button"
                    className={`compare-slot-add ${pickingSlot === activeIds.length ? 'is-picking' : ''}`}
                    onClick={() => {
                      setPickingSlot(activeIds.length);
                      setBrowserOpen(true);
                    }}
                  >
                    <Plus size={15} />
                    <span>加第 {activeIds.length + 1} 项 ({String.fromCharCode(65 + activeIds.length)})</span>
                  </button>
                )}
              </div>

              {/* 2. Quick Presets & Browser Toggle Bar */}
              <div className="compare-quick-bar">
                <div className="compare-quick-presets">
                  <button type="button" className="btn btn-sm" onClick={pickPresetRecent2}>
                    <Sparkles size={12} /> 最近 2 次
                  </button>
                  <button type="button" className="btn btn-sm" onClick={pickPresetTop2Return}>
                    🏆 Top 2 收益
                  </button>
                  <button type="button" className="btn btn-sm" onClick={pickPresetLiveVsLatest}>
                    ⭐ 实盘基准 vs 最新
                  </button>
                  {activeIds.length >= 2 && (
                    <button type="button" className="btn btn-sm" onClick={swapAB} title="互换 A 与 B 槽位">
                      <ArrowLeftRight size={12} /> 互换 A/B
                    </button>
                  )}
                </div>

                <button
                  type="button"
                  className={`btn btn-sm ${browserOpen ? 'btn-primary' : ''}`}
                  onClick={() => {
                    const next = !browserOpen;
                    setBrowserOpen(next);
                    if (!next) setPickingSlot(null);
                  }}
                >
                  {browserOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                  {browserOpen ? '收起候选库' : `展开候选库 / 更换任务 (${allDoneJobs.length})`}
                </button>
              </div>

              {/* 3. Smart Searchable & Filterable Candidate Browser */}
              {browserOpen && (
                <div className="compare-browser">
                  {pickingSlot !== null && (
                    <div className="compare-picking-banner">
                      <span>
                        正在为 <strong className="mono">[{String.fromCharCode(65 + pickingSlot)} {pickingSlot === 0 ? '基准' : '对照'}]</strong> 挑选任务 — 点击下方任意一行即可填入
                      </span>
                      <button type="button" className="btn btn-sm" onClick={() => setPickingSlot(null)}>
                        取消指定
                      </button>
                    </div>
                  )}

                  <div className="compare-browser-controls">
                    <div className="queue-search-wrap compare-search-grow">
                      <Search size={14} className="queue-search-icon" />
                      <input
                        className="input compare-search-input"
                        placeholder="搜索任务 ID / 策略 / 备注 / 波次 (如 w16、trileg、v2.19)"
                        value={searchText}
                        onChange={(e) => setSearchText(e.target.value)}
                      />
                      {searchText && (
                        <button
                          type="button"
                          className="queue-search-clear"
                          onClick={() => setSearchText('')}
                          aria-label="清空搜索"
                        >
                          <X size={14} />
                        </button>
                      )}
                    </div>

                    <div className="compare-select-pair">
                      <select
                        className="select"
                        aria-label="按波次过滤"
                        value={waveFilter}
                        onChange={(e) => setWaveFilter(e.target.value)}
                      >
                        <option value="all">全部波次</option>
                        <option value="non_factory">非 Factory（实盘/单测）</option>
                        {availableWaves.map((w) => (
                          <option key={w} value={w}>
                            Wave {Number(w.slice(1))} ({w})
                          </option>
                        ))}
                      </select>

                      <select
                        className="select"
                        aria-label="候选排序方式"
                        value={sortBy}
                        onChange={(e) => setSortBy(e.target.value as CompareSortKey)}
                      >
                        <option value="newest">排序：最新派发</option>
                        <option value="return_desc">排序：总收益 ↓</option>
                        <option value="sharpe_desc">排序：夏普 ↓</option>
                        <option value="dd_asc">排序：回撤最小 ↑</option>
                      </select>
                    </div>
                  </div>

                  <div className="workspace-bar-scroll">
                    <div className="track-workspace-bar" role="tablist" aria-label="对比候选分区过滤">
                      {(
                        [
                          ['all', '全部'],
                          ['live_core', '⭐ 实盘基准'],
                          ['vault', '🔒 2026盲测'],
                          ['factory', '🏭 Factory'],
                          ['track1', 'T1 主线'],
                          ['track2', 'T2 研究'],
                        ] as const
                      ).map(([tk, lbl]) => (
                        <button
                          key={tk}
                          type="button"
                          role="tab"
                          aria-selected={partitionFilter === tk}
                          className={`track-pill ${partitionFilter === tk ? 'active' : ''}`}
                          onClick={() => setPartitionFilter(tk)}
                        >
                          {lbl}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="compare-browser-meta mono text-muted">
                    匹配 {visibleDoneJobs.length} / {allDoneJobs.length} 项已完成任务
                    {nextAutoSlotIdx !== null && (
                      <span> · 点选将填入 [{String.fromCharCode(65 + nextAutoSlotIdx)}]</span>
                    )}
                  </div>

                  <div className="compare-candidate-list">
                    {shownCandidates.length === 0 && (
                      <div className="text-muted" style={{ padding: 20, textAlign: 'center', fontSize: 12.5 }}>
                        当前筛选条件下没有匹配的已完成任务，试试清空关键词或切换波次。
                      </div>
                    )}
                    {shownCandidates.map(({ job, run }) => {
                      const idx = activeIds.indexOf(job.job_id);
                      const isSelected = idx >= 0;
                      const slotColor = isSelected ? CHART_COLORS.compare[idx % CHART_COLORS.compare.length] : undefined;
                      const idParts = compactJobId(job.job_id);
                      const stratShort = job.strategy.split('/').pop() || job.strategy;
                      const tk = inferTrackInfo(job.strategy);
                      const waveTag = extractWaveTag(job.job_id);
                      const sharpeVal = run?.sharpe_rf04 ?? run?.sharpe_rf0;
                      const disabled = !isSelected && pickingSlot === null && activeIds.length >= 4;

                      return (
                        <button
                          key={job.job_id}
                          type="button"
                          className={`compare-cand-row ${isSelected ? 'is-selected' : ''}`}
                          style={isSelected ? { borderColor: slotColor, background: `${slotColor}12` } : undefined}
                          disabled={disabled}
                          onClick={() => assignCandidate(job.job_id)}
                        >
                          <div className="compare-cand-main">
                            <div className="compare-cand-top">
                              <span
                                className="compare-cand-slot mono"
                                style={
                                  isSelected
                                    ? { background: `${slotColor}28`, color: slotColor, borderColor: `${slotColor}80` }
                                    : undefined
                                }
                              >
                                {isSelected
                                  ? `[${String.fromCharCode(65 + idx)}]`
                                  : nextAutoSlotIdx !== null
                                    ? `+${String.fromCharCode(65 + nextAutoSlotIdx)}`
                                    : '满'}
                              </span>
                              <span className="mono compare-cand-slug" title={job.job_id}>
                                {idParts.slugPart}
                              </span>
                              {waveTag && <span className="badge badge-queued mono">{waveTag}</span>}
                              <span className={`badge ${tk.track === 'track2' ? 'badge-uploading' : 'badge-queued'}`}>
                                {tk.track === 'track2' ? 'T2' : 'T1'}
                              </span>
                            </div>

                            {job.notes && (
                              <div className="compare-cand-notes">{job.notes}</div>
                            )}

                            <div className="compare-cand-sub mono text-muted">
                              <span>{stratShort}</span>
                              <span>{job.start_date.slice(2)}~{job.end_date.slice(2)}</span>
                              <span title={`派发: ${formatLocalFull(getEffectiveAssignIso(job, run))}`}>
                                <Clock size={10} style={{ verticalAlign: '-1px', marginRight: 3 }} />
                                派发 {formatLocalShort(getEffectiveAssignIso(job, run))}
                                {formatRelativeAge(getEffectiveAssignIso(job, run))
                                  ? ` (${formatRelativeAge(getEffectiveAssignIso(job, run))})`
                                  : ''}
                              </span>
                            </div>
                          </div>

                          <div className="compare-cand-metrics mono">
                            <div className={`compare-cand-ret ${toneClass(run?.total_return_pct)}`}>
                              {fmtPct(run?.total_return_pct)}
                            </div>
                            <div className="compare-cand-sub-metrics">
                              <span className="text-down">
                                {run?.max_drawdown_pct != null ? `${run.max_drawdown_pct.toFixed(1)}%` : '—'}
                              </span>
                              <span className="text-muted">
                                S {sharpeVal != null ? sharpeVal.toFixed(2) : '—'}
                              </span>
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  {visibleDoneJobs.length > shownCandidates.length && (
                    <div style={{ textAlign: 'center', marginTop: 8 }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => setVisibleCount((c) => c + 24)}
                      >
                        显示更多（剩余 {visibleDoneJobs.length - shownCandidates.length} 项）
                      </button>
                    </div>
                  )}
                </div>
              )}

              {activeIds.length < 2 && (
                <div className="compare-empty-prompt">
                  <div style={{ color: 'var(--text-secondary)', marginBottom: 10 }}>
                    请先为上方 <strong>[A 基准]</strong> 和 <strong>[B 对照]</strong> 选定 2 个已完成任务（已选 {activeIds.length}/2）。
                  </div>
                  <button type="button" className="btn btn-primary btn-sm" onClick={pickPresetRecent2}>
                    <Sparkles size={13} /> 一键填入最近 2 个已完成任务
                  </button>
                </div>
              )}

          {err && <div className="alert-box alert-danger">加载对比数据失败：{err}</div>}

          {loading && activeIds.length >= 2 && (
            <div className="text-muted mono" style={{ padding: 24, textAlign: 'center' }}>
              SYNCING // 正在按交易日对齐净值与回撤序列...
            </div>
          )}

          {!loading && items.length >= 2 && (
            <>
              {viewMode === 'blender' ? (
                <PortfolioBlenderPanel items={items} dates={dates} curves={curves} />
              ) : (
                <>
              {(anyReconcileFail || anyFactorWarn) && (
                <div className={`alert-box ${anyReconcileFail ? 'alert-danger' : 'alert-warn'}`}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <AlertTriangle size={15} style={{ flexShrink: 0 }} />
                    <span>
                      <strong>注意：</strong>
                      {anyReconcileFail
                        ? '对比项中包含未通过聚宽官方对账（收益/股数/日历/信号门未过）的运行，请先完成对账验收再下结论。'
                        : '对比项中包含未加载完整真实复权因子（factor=1.0 占位或部分覆盖）的运行，拆分/分红区间可能存在偏差。'}
                    </span>
                  </div>
                </div>
              )}

              {/* Metrics + Segments + Diff Table with Sticky First Column on Mobile */}
              <div className="table-wrap compare-table-wrap">
                <table className="data-table compare-table">
                  <thead>
                    <tr>
                      <th className="sticky-col">{isMobile ? '指标' : '指标 / 规格'}</th>
                      {items.map((it, idx) => (
                        <th key={it.job.job_id} className="num">
                          <span
                            className="mono compare-col-hdr"
                            style={{ color: CHART_COLORS.compare[idx % CHART_COLORS.compare.length] }}
                            title={it.job.job_id}
                          >
                            [{String.fromCharCode(65 + idx)}]{' '}
                            {isMobile ? compactJobId(it.job.job_id).slugPart.slice(0, 10) : it.job.job_id}
                          </span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {items.some((it) => it.run?.factor_overlay || it.run?.price_sources?.length) && (
                      <tr>
                        <td className="sticky-col">{isMobile ? '复权/价源' : '复权因子 / 价格源'}</td>
                        {items.map((it) => {
                          const fe = evaluateFactorOverlay(it.run?.factor_overlay);
                          const ps = it.run?.price_sources?.join('+') || it.job.price_mode || 'open';
                          return (
                            <td
                              key={it.job.job_id}
                              className={`num mono ${fe.isWarning ? 'text-warn' : fe.show ? 'text-ok' : 'text-muted'}`}
                            >
                              {it.run?.factor_overlay || '—'} · {ps}
                            </td>
                          );
                        })}
                      </tr>
                    )}
                    <tr className={specDiffSet.has('strategy') ? 'row-highlight' : undefined}>
                      <td className="sticky-col">策略文件</td>
                      {items.map((it) => {
                        const fname = it.job.strategy.split('/').pop() || it.job.strategy;
                        const shortName = fname
                          .replace(/^adaptive_satellite_/i, 'sat_')
                          .replace(/^etf_rotation_/i, 'rot_');
                        return (
                          <td key={it.job.job_id} className="num mono" title={fname}>
                            {isMobile ? shortName : fname}
                          </td>
                        );
                      })}
                    </tr>
                    <tr className={specDiffSet.has('start_date') || specDiffSet.has('end_date') ? 'row-highlight' : undefined}>
                      <td className="sticky-col">回测区间</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className="num mono">
                          {isMobile ? (
                            <>
                              <div>{it.job.start_date.slice(2)}</div>
                              <div className="text-muted" style={{ fontSize: 10 }}>~{it.job.end_date.slice(2)}</div>
                            </>
                          ) : (
                            `${it.job.start_date} ~ ${it.job.end_date}`
                          )}
                        </td>
                      ))}
                    </tr>
                    {(specDiffSet.has('initial_cash') || specDiffSet.has('benchmark') || specDiffSet.has('price_mode')) &&
                      specDiff
                        .filter((d) => ['initial_cash', 'benchmark', 'price_mode'].includes(d.key))
                        .map((d) => (
                          <tr key={d.key} className="row-highlight">
                            <td className="sticky-col" style={{ color: 'var(--warn)', fontWeight: 600 }}>
                              {SPEC_LABELS[d.key] || d.key}
                            </td>
                            {items.map((it) => (
                              <td key={it.job.job_id} className="num mono">
                                {String(d.values[it.job.job_id] ?? '—')}
                              </td>
                            ))}
                          </tr>
                        ))}
                    <tr>
                      <td className="sticky-col">总收益</td>
                      {items.map((it, idx) => (
                        <td key={it.job.job_id} className="num mono">
                          <strong className={toneClass(it.run?.total_return_pct)}>
                            {fmtPct(it.run?.total_return_pct)}
                          </strong>
                          {idx > 0 && (
                            <div style={{ fontSize: 10.5, color: 'var(--text-muted)' }}>
                              {fmtDelta(it.run?.total_return_pct, baseRun?.total_return_pct)}
                            </div>
                          )}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td className="sticky-col">超额收益</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className={`num mono ${toneClass(it.run?.excess_return_pct)}`}>
                          {fmtPct(it.run?.excess_return_pct)}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td className="sticky-col">最大回撤</td>
                      {items.map((it, idx) => (
                        <td key={it.job.job_id} className={`num mono ${it.run?.max_drawdown_pct != null ? 'text-down' : 'text-muted'}`}>
                          {it.run?.max_drawdown_pct !== undefined && it.run?.max_drawdown_pct !== null
                            ? `${it.run.max_drawdown_pct.toFixed(2)}%`
                            : '—'}
                          {idx > 0 && (
                            <div style={{ fontSize: 10.5, color: 'var(--text-muted)' }}>
                              {fmtDelta(it.run?.max_drawdown_pct, baseRun?.max_drawdown_pct)}
                            </div>
                          )}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td className="sticky-col">{isMobile ? '夏普 (4%)' : '夏普 (rf=4%)'}</td>
                      {items.map((it, idx) => (
                        <td key={it.job.job_id} className="num mono">
                          {it.run?.sharpe_rf04?.toFixed(3) ?? '—'}
                          {idx > 0 && (
                            <div style={{ fontSize: 10.5, color: 'var(--text-muted)' }}>
                              {fmtDelta(it.run?.sharpe_rf04, baseRun?.sharpe_rf04, '')}
                            </div>
                          )}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td className="sticky-col">{isMobile ? '卡玛 / 水下' : '卡玛比率 / 最长水下期'}</td>
                      {items.map((it) => {
                        const c = curves[it.job.job_id];
                        const exp = computeAllocationExperience(it.run, c ? { drawdown: (c.drawdown || []).map((v) => v ?? 0) } : null);
                        return (
                          <td key={it.job.job_id} className="num mono">
                            <span>{exp.calmar !== null ? exp.calmar.toFixed(2) : '—'}</span>
                            <span className="text-muted" style={{ fontSize: 10.5, marginLeft: 4 }}>
                              {exp.maxUnderwaterDays !== null ? `(${exp.maxUnderwaterDays}d)` : ''}
                            </span>
                          </td>
                        );
                      })}
                    </tr>
                    <tr>
                      <td className="sticky-col">{isMobile ? '下跌 23~24' : '下跌段 (23-01~24-09)'}</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className={`num mono ${toneClass(it.run?.segments?.bear_2023_2024?.strategy_pct)}`}>
                          {fmtPct(it.run?.segments?.bear_2023_2024?.strategy_pct)}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td className="sticky-col">{isMobile ? '上涨 24~26' : '上涨段 (24-09~26-08)'}</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className={`num mono ${toneClass(it.run?.segments?.bull_2024_2026?.strategy_pct)}`}>
                          {fmtPct(it.run?.segments?.bull_2024_2026?.strategy_pct)}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td className="sticky-col">{isMobile ? '笔/费/错' : '成交 / 费用 / 报错'}</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className="num mono">
                          {it.run?.trades?.count ?? '—'}/{isMobile ? '' : ' '}¥{it.run?.trades?.total_fee?.toFixed(0) ?? '—'}/{isMobile ? '' : ' '}{it.run?.trades?.error_count ?? 0}
                        </td>
                      ))}
                    </tr>
                    {paramsDiff.length === 0 && specDiff.length === 0 && (
                      <tr>
                        <td className="sticky-col text-muted">参数差异</td>
                        <td colSpan={items.length} className="num text-muted" style={{ fontSize: 12 }}>
                          区间、基准、撮合模式与 params_override 完全一致
                        </td>
                      </tr>
                    )}
                    {paramsDiff.map((d) => (
                      <tr key={d.key} className="row-highlight">
                        <td className="sticky-col mono" style={{ color: 'var(--warn)', fontWeight: 600 }}>
                          {d.key}
                        </td>
                        {items.map((it) => {
                          const val = d.values[it.job.job_id];
                          return (
                            <td key={it.job.job_id} className="num mono">
                              {val === null || val === undefined ? '(默认)' : JSON.stringify(val)}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="grid-2">
                <div className="stack-v" style={{ gap: 10 }}>
                  <div className="chart-header-bar">
                    <SeriesLegendBar items={overlayLegend} />
                    <ReferenceIndexSelect
                      id="compare-ref-index-select"
                      value={refCode}
                      onChange={handleChangeRef}
                      loading={refLoading}
                      error={refErr}
                    />
                  </div>
                  <EChartBox option={overlayOption} height={isMobile ? 350 : 400} />
                </div>
                <div className="stack-v" style={{ gap: 10 }}>
                  <div className="chart-header-bar">
                    <SeriesLegendBar items={relativeLegend} />
                    <span className="mono text-muted" style={{ fontSize: 11 }}>
                      REL // ((1+R_B)/(1+R_A) - 1)
                    </span>
                  </div>
                  <EChartBox option={relativeOption} height={isMobile ? 310 : 400} />
                </div>
              </div>
                </>
              )}
            </>
          )}
            </>
          )}
        </div>
      </section>
    </div>
  );
}
