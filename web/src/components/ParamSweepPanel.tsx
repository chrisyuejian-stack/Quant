import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { Grid3X3, Play } from 'lucide-react';
import { createSweep } from '../api/client';
import type { JobWithRun, StrategiesResponse, StrategyItem } from '../types';
import {
  CHART_COLORS,
  computeAllocationExperience,
  DARK_AXIS_LABEL,
  DARK_AXIS_LINE,
  DARK_LEGEND_BASE,
  DARK_SPLIT_LINE,
  useIsMobile,
} from '../utils/chartTheme';
import { EChartBox } from './EChartBox';

interface ParamSweepPanelProps {
  allJobs: JobWithRun[];
  strategiesData: StrategiesResponse;
  onSelectJob: (jobId: string) => void;
  onSweepCreated: () => Promise<void>;
}

type SweepMetricKey = 'sharpe' | 'calmar' | 'return' | 'drawdown' | 'trades';

interface ParsedSweepTag {
  sweepId: string;
  name: string;
  xKey: string;
  xVal: string;
  yKey?: string;
  yVal?: string;
}

interface SweepGroup {
  sweepId: string;
  name: string;
  strategy: string;
  dateRange: string;
  xKey: string;
  yKey?: string;
  xValues: string[];
  yValues: string[];
  cells: Map<string, JobWithRun>; // key = `${yVal ?? ''}||${xVal}`
  jobs: JobWithRun[];
  doneCount: number;
  runningCount: number;
  latestCreatedAt: string;
}

const SWEEP_TAG_RE = /^\[SWEEP:([^\s\]]+)\s+x=([^:\s\]]+):([^\s\]]+)(?:\s+y=([^:\s\]]+):([^\s\]]+))?(?:\s+name=([^\]]+))?\]/;

function parseSweepTag(notes?: string | null): ParsedSweepTag | null {
  if (!notes) return null;
  const m = notes.trim().match(SWEEP_TAG_RE);
  if (!m) return null;
  return {
    sweepId: m[1]!,
    xKey: m[2]!,
    xVal: m[3]!,
    yKey: m[4] || undefined,
    yVal: m[5] || undefined,
    name: (m[6] || m[1]!).trim(),
  };
}

function parseValueList(raw: string): (number | string | boolean)[] {
  const seen = new Set<string>();
  const out: (number | string | boolean)[] = [];
  for (const part of raw.split(/[,，\s]+/)) {
    const t = part.trim();
    if (!t) continue;
    let parsed: number | string | boolean = t;
    if (t === 'true') parsed = true;
    else if (t === 'false') parsed = false;
    else {
      const n = Number(t);
      if (Number.isFinite(n)) parsed = n;
    }
    const sig = JSON.stringify(parsed);
    if (!seen.has(sig)) {
      seen.add(sig);
      out.push(parsed);
    }
  }
  return out;
}

function sortAxisLabels(vals: string[]): string[] {
  const arr = [...vals];
  const allNum = arr.every((v) => !Number.isNaN(Number(v)));
  if (allNum) return arr.sort((a, b) => Number(a) - Number(b));
  return arr.sort();
}

function extractMetric(item: JobWithRun | undefined, key: SweepMetricKey): number | null {
  const run = item?.run;
  if (!run || item?.job.status !== 'done') return null;
  if (key === 'sharpe') return run.sharpe_rf04 ?? null;
  if (key === 'calmar') return computeAllocationExperience(run, null).calmar;
  if (key === 'return') return run.total_return_pct ?? null;
  if (key === 'drawdown') return run.max_drawdown_pct ?? null;
  if (key === 'trades') return run.trades?.count ?? null;
  return null;
}

function formatMetric(val: number | null, key: SweepMetricKey): string {
  if (val === null || !Number.isFinite(val)) return '—';
  if (key === 'sharpe') return val.toFixed(3);
  if (key === 'calmar') return val.toFixed(2);
  if (key === 'return') return `${val >= 0 ? '+' : ''}${val.toFixed(1)}%`;
  if (key === 'drawdown') return `${val.toFixed(1)}%`;
  return `${Math.round(val)}`;
}

function heatCellStyle(
  val: number | null,
  minV: number,
  maxV: number,
  higherIsBetter: boolean,
  isReturnMetric = false,
): React.CSSProperties {
  if (val === null || !Number.isFinite(val)) {
    return { background: 'rgba(15, 23, 42, 0.45)', color: 'var(--text-muted)' };
  }
  const span = maxV - minV;
  let norm = span > 1e-9 ? (val - minV) / span : 0.5;
  if (!higherIsBetter) norm = 1 - norm;
  if (isReturnMetric) {
    // A-share convention for return heatmap: high return = red, low return = green
    if (norm >= 0.5) {
      const a = 0.14 + (norm - 0.5) * 1.05;
      return {
        background: `rgba(255, 90, 110, ${Math.min(0.65, a).toFixed(2)})`,
        color: norm > 0.78 ? '#fff1f2' : '#e2e8f0',
      };
    }
    const a = 0.14 + (0.5 - norm) * 1.05;
    return {
      background: `rgba(46, 189, 133, ${Math.min(0.62, a).toFixed(2)})`,
      color: norm < 0.22 ? '#ecfdf5' : '#e2e8f0',
    };
  }
  // Non-return metrics (Sharpe / Calmar / Drawdown / Trades): neutral cyan luminance gradient
  const a = 0.08 + norm * 0.52;
  return {
    background: `rgba(14, 165, 233, ${Math.min(0.62, a).toFixed(2)})`,
    color: norm > 0.72 ? '#e0f2fe' : '#cbd5e1',
  };
}

export function ParamSweepPanel({
  allJobs,
  strategiesData,
  onSelectJob,
  onSweepCreated,
}: ParamSweepPanelProps) {
  const isMobile = useIsMobile(768);
  const [showCreator, setShowCreator] = useState(false);

  // Creator form state
  const [strategy, setStrategy] = useState('track1_live/strategy/adaptive_satellite_v2.19.py');
  const [startDate, setStartDate] = useState('2023-01-03');
  const [endDate, setEndDate] = useState('2026-08-14');
  const [benchmark, setBenchmark] = useState('000852.XSHG');
  const [sweepName, setSweepName] = useState('');
  const [xKey, setXKey] = useState('rebalance_days');
  const [xRaw, setXRaw] = useState('3, 5, 10, 15');
  const [enableY, setEnableY] = useState(true);
  const [yKey, setYKey] = useState('growth_min_score');
  const [yRaw, setYRaw] = useState('0, 0.02, 0.05');
  const [baseParamsText, setBaseParamsText] = useState('{}');
  const [submitting, setSubmitting] = useState(false);
  const [formErr, setFormErr] = useState<string | null>(null);
  const [formOk, setFormOk] = useState<string | null>(null);

  // Viewer state
  const [selectedSweepId, setSelectedSweepId] = useState<string>('');
  const [metricKey, setMetricKey] = useState<SweepMetricKey>('sharpe');

  const selectedMeta = useMemo<StrategyItem | undefined>(
    () => strategiesData.strategies.find((s) => s.path === strategy),
    [strategiesData.strategies, strategy],
  );

  // Group all jobs that carry a [SWEEP:...] tag
  const groups = useMemo<SweepGroup[]>(() => {
    const map = new Map<string, SweepGroup>();
    for (const item of allJobs) {
      const tag = parseSweepTag(item.job.notes);
      if (!tag) continue;
      let grp = map.get(tag.sweepId);
      if (!grp) {
        grp = {
          sweepId: tag.sweepId,
          name: tag.name,
          strategy: item.job.strategy,
          dateRange: `${item.job.start_date} ~ ${item.job.end_date}`,
          xKey: tag.xKey,
          yKey: tag.yKey,
          xValues: [],
          yValues: [],
          cells: new Map(),
          jobs: [],
          doneCount: 0,
          runningCount: 0,
          latestCreatedAt: item.job.created_at,
        };
        map.set(tag.sweepId, grp);
      }
      grp.jobs.push(item);
      if (!grp.xValues.includes(tag.xVal)) grp.xValues.push(tag.xVal);
      if (tag.yVal !== undefined && !grp.yValues.includes(tag.yVal)) grp.yValues.push(tag.yVal);
      grp.cells.set(`${tag.yVal ?? ''}||${tag.xVal}`, item);
      if (item.job.status === 'done') grp.doneCount += 1;
      if (item.job.status === 'running' || item.job.status === 'uploading') grp.runningCount += 1;
      if (item.job.created_at > grp.latestCreatedAt) grp.latestCreatedAt = item.job.created_at;
    }
    const list = Array.from(map.values());
    for (const g of list) {
      g.xValues = sortAxisLabels(g.xValues);
      g.yValues = sortAxisLabels(g.yValues);
    }
    return list.sort((a, b) => b.latestCreatedAt.localeCompare(a.latestCreatedAt));
  }, [allJobs]);

  useEffect(() => {
    if (!groups.length) {
      setShowCreator(true);
      setSelectedSweepId('');
      return;
    }
    if (!selectedSweepId || !groups.some((g) => g.sweepId === selectedSweepId)) {
      setSelectedSweepId(groups[0]!.sweepId);
    }
  }, [groups, selectedSweepId]);

  const activeGroup = useMemo(
    () => groups.find((g) => g.sweepId === selectedSweepId) || null,
    [groups, selectedSweepId],
  );

  // Compute grid stats + anti-overfitting plateau center (best 3x3 / 1D-3pt neighborhood mean)
  const analysis = useMemo(() => {
    if (!activeGroup) return null;
    const is2D = Boolean(activeGroup.yKey && activeGroup.yValues.length > 0);
    const rows = is2D ? activeGroup.yValues : [''];
    const cols = activeGroup.xValues;
    const higherIsBetter = metricKey !== 'trades'; // drawdown is negative so higher (closer to 0) is also better!

    const grid: (number | null)[][] = rows.map((yv) =>
      cols.map((xv) => extractMetric(activeGroup.cells.get(`${yv}||${xv}`), metricKey)),
    );

    const flatValid: number[] = [];
    let bestCell: { r: number; c: number; val: number } | null = null;

    for (let r = 0; r < rows.length; r++) {
      for (let c = 0; c < cols.length; c++) {
        const v = grid[r]![c]!;
        if (v === null) continue;
        flatValid.push(v);
        if (
          !bestCell ||
          (higherIsBetter ? v > bestCell.val : v < bestCell.val)
        ) {
          bestCell = { r, c, val: v };
        }
      }
    }

    let plateauCell: { r: number; c: number; val: number; neighborMean: number } | null = null;
    for (let r = 0; r < rows.length; r++) {
      for (let c = 0; c < cols.length; c++) {
        const v = grid[r]![c]!;
        if (v === null) continue;
        const neigh: number[] = [];
        for (let dr = -1; dr <= 1; dr++) {
          for (let dc = -1; dc <= 1; dc++) {
            const nv = grid[r + dr]?.[c + dc];
            if (nv !== null && nv !== undefined) neigh.push(nv);
          }
        }
        const nMean = neigh.reduce((a, b) => a + b, 0) / neigh.length;
        if (
          !plateauCell ||
          (higherIsBetter ? nMean > plateauCell.neighborMean : nMean < plateauCell.neighborMean)
        ) {
          plateauCell = { r, c, val: v, neighborMean: nMean };
        }
      }
    }

    const minV = flatValid.length ? Math.min(...flatValid) : 0;
    const maxV = flatValid.length ? Math.max(...flatValid) : 1;

    return {
      is2D,
      rows,
      cols,
      grid,
      higherIsBetter,
      minV,
      maxV,
      bestCell,
      plateauCell,
    };
  }, [activeGroup, metricKey]);

  const chart1DOption = useMemo<EChartsOption>(() => {
    if (!activeGroup || !analysis || analysis.is2D) return {};
    const cols = analysis.cols;
    const primaryData = cols.map((_, c) => analysis.grid[0]![c]!);
    const ddData = cols.map((xv) => {
      const it = activeGroup.cells.get(`||${xv}`);
      return it?.job.status === 'done' ? (it.run?.max_drawdown_pct ?? null) : null;
    });
    const metricLabel: Record<SweepMetricKey, string> = {
      sharpe: '夏普 (rf=4%)',
      calmar: '卡玛比率',
      return: '总收益 %',
      drawdown: '最大回撤 %',
      trades: '成交笔数',
    };

    return {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(10, 15, 29, 0.94)',
        borderColor: 'rgba(56, 189, 248, 0.35)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
      },
      legend: { ...DARK_LEGEND_BASE, top: 0 },
      grid: { left: 48, right: 48, top: 36, bottom: 36 },
      xAxis: {
        type: 'category',
        name: activeGroup.xKey,
        nameLocation: 'middle',
        nameGap: 22,
        data: cols,
        axisLine: DARK_AXIS_LINE,
        axisLabel: DARK_AXIS_LABEL,
      },
      yAxis: [
        {
          type: 'value',
          name: metricLabel[metricKey],
          axisLabel: DARK_AXIS_LABEL,
          splitLine: DARK_SPLIT_LINE,
        },
        {
          type: 'value',
          name: '最大回撤%',
          max: 0,
          axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: metricLabel[metricKey],
          type: 'line',
          yAxisIndex: 0,
          smooth: false,
          symbolSize: 8,
          itemStyle: { color: CHART_COLORS.strategy },
          lineStyle: { width: 2.5, color: CHART_COLORS.strategy },
          data: primaryData,
        },
        ...(metricKey !== 'drawdown'
          ? [
              {
                name: '最大回撤 %',
                type: 'bar' as const,
                yAxisIndex: 1,
                barMaxWidth: 24,
                itemStyle: { color: 'rgba(46, 189, 133, 0.42)', borderRadius: [0, 0, 3, 3] },
                data: ddData,
              },
            ]
          : []),
      ],
    };
  }, [activeGroup, analysis, metricKey]);

  const xParsed = useMemo(() => parseValueList(xRaw), [xRaw]);
  const yParsed = useMemo(() => (enableY ? parseValueList(yRaw) : []), [enableY, yRaw]);
  const gridCount = enableY ? xParsed.length * yParsed.length : xParsed.length;

  async function handleLaunchSweep(e: React.FormEvent) {
    e.preventDefault();
    setFormErr(null);
    setFormOk(null);
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(xKey.trim())) {
      setFormErr('X 轴参数名必须是合法 Python 标识符（如 rebalance_days）');
      return;
    }
    if (xParsed.length < 2) {
      setFormErr('X 轴至少需要填写 2 个不同候选值（逗号分隔）');
      return;
    }
    if (enableY) {
      if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(yKey.trim())) {
        setFormErr('Y 轴参数名必须是合法 Python 标识符');
        return;
      }
      if (yKey.trim() === xKey.trim()) {
        setFormErr('X 轴与 Y 轴不能使用同一个参数名');
        return;
      }
      if (yParsed.length < 2) {
        setFormErr('Y 轴至少需要填写 2 个不同候选值');
        return;
      }
    }
    if (gridCount < 2 || gridCount > 25) {
      setFormErr(`网格总点数需在 2 ~ 25 之间（当前 ${gridCount} 格），避免过拟合与排队过久`);
      return;
    }
    let baseParams: Record<string, unknown> = {};
    try {
      const parsed = JSON.parse(baseParamsText || '{}');
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error('not object');
      }
      baseParams = parsed;
    } catch {
      setFormErr('基础参数必须是合法 JSON 对象（如 {}）');
      return;
    }

    setSubmitting(true);
    try {
      const res = await createSweep({
        strategy,
        start_date: startDate,
        end_date: endDate,
        initial_cash: 100000,
        benchmark: benchmark.trim() || undefined,
        price_mode: 'open',
        base_params: baseParams,
        sweep_name: sweepName.trim() || undefined,
        axis_x: { key: xKey.trim(), values: xParsed },
        ...(enableY ? { axis_y: { key: yKey.trim(), values: yParsed } } : {}),
      });
      setFormOk(`已通过单次原子提交派发 ${res.count} 项扫描任务（${res.sweep_id}），Mac mini 将按序自动回测并实时填充高原热力图！`);
      setSelectedSweepId(res.sweep_id);
      setShowCreator(false);
      await onSweepCreated();
    } catch (err) {
      setFormErr((err as Error).message || '派发参数高原扫描失败');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="stack-v">
      <div className="risk-subpanel">
        <div className="risk-subpanel-head">
          <div>
            <div className="risk-subpanel-title">
              防过拟合参数高原扫描 (1D/2D BATCH SWEEP) // PLATEAU ANALYZER
            </div>
            <div className="text-muted" style={{ fontSize: 11.5, marginTop: 2 }}>
              一次原子提交批量派发 ≤25 个网格点至 Mac mini 串行验证，自动对比「全局尖峰」与「邻域最稳健高原中心」
            </div>
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => setShowCreator((v) => !v)}
          >
            <Grid3X3 size={14} /> {showCreator ? '收起派发面板' : '发起新的 1D/2D 扫描'}
          </button>
        </div>

        {formOk && (
          <div className="alert-box" style={{ marginTop: 10, borderColor: 'rgba(16, 185, 129, 0.45)', color: '#a7f3d0' }}>
            {formOk}
          </div>
        )}

        {showCreator && (
          <form onSubmit={handleLaunchSweep} className="stack-v" style={{ marginTop: 14, paddingTop: 12, borderTop: '1px dashed var(--border)' }}>
            {formErr && <div className="alert-box alert-danger">{formErr}</div>}

            <div className="form-grid">
              <div className="field">
                <label>目标策略</label>
                <select
                  className="select mono"
                  value={strategy}
                  onChange={(e) => {
                    const p = e.target.value;
                    setStrategy(p);
                    const meta = strategiesData.strategies.find((s) => s.path === p);
                    if (meta?.benchmark) setBenchmark(meta.benchmark);
                    if (meta?.params && meta.params.length >= 1) {
                      setXKey(meta.params[0]!.key);
                    }
                    if (meta?.params && meta.params.length >= 2) {
                      setYKey(meta.params[1]!.key);
                    }
                  }}
                >
                  {strategiesData.strategies.length === 0 ? (
                    <option value={strategy}>{strategy}</option>
                  ) : (
                    strategiesData.strategies.map((s) => (
                      <option key={s.path} value={s.path}>
                        [{s.track === 'track2' ? 'T2' : 'T1'}] {s.label}
                      </option>
                    ))
                  )}
                </select>
              </div>
              <div className="field">
                <label>扫描组名称（可选）</label>
                <input
                  className="input"
                  value={sweepName}
                  onChange={(e) => setSweepName(e.target.value)}
                  placeholder="如：V219_调仓周期x成长门槛"
                />
              </div>
              <div className="field">
                <label>开始日期</label>
                <input className="input mono" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
              </div>
              <div className="field">
                <label>结束日期</label>
                <input className="input mono" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
              </div>
            </div>

            {selectedMeta?.params && selectedMeta.params.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                <span className="text-muted" style={{ fontSize: 11.5 }}>快捷填轴：</span>
                {selectedMeta.params.map((pf) => (
                  <button
                    key={pf.key}
                    type="button"
                    className="btn btn-sm mono"
                    style={{ fontSize: 11, padding: '3px 8px' }}
                    onClick={() => {
                      if (!enableY || xKey === pf.key) setXKey(pf.key);
                      else setYKey(pf.key);
                    }}
                    title={`点击填入参数名 ${pf.key}`}
                  >
                    {pf.key}
                  </button>
                ))}
              </div>
            )}

            <div className="form-grid">
              <div className="field">
                <label>X 轴参数名</label>
                <input className="input mono" value={xKey} onChange={(e) => setXKey(e.target.value)} placeholder="rebalance_days" />
              </div>
              <div className="field">
                <label>X 轴候选值（逗号分隔，2~12个）</label>
                <input className="input mono" value={xRaw} onChange={(e) => setXRaw(e.target.value)} placeholder="3, 5, 10, 15" />
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <input
                id="sweep-enable-y"
                type="checkbox"
                checked={enableY}
                onChange={(e) => setEnableY(e.target.checked)}
              />
              <label htmlFor="sweep-enable-y" style={{ fontSize: 12.5, cursor: 'pointer' }}>
                启用 Y 轴（2D 参数高原热力图；取消勾选则跑 1D 单参数敏感度曲线）
              </label>
            </div>

            {enableY && (
              <div className="form-grid">
                <div className="field">
                  <label>Y 轴参数名</label>
                  <input className="input mono" value={yKey} onChange={(e) => setYKey(e.target.value)} placeholder="growth_min_score" />
                </div>
                <div className="field">
                  <label>Y 轴候选值（逗号分隔，2~8个）</label>
                  <input className="input mono" value={yRaw} onChange={(e) => setYRaw(e.target.value)} placeholder="0, 0.02, 0.05" />
                </div>
              </div>
            )}

            <div className="form-grid">
              <div className="field">
                <label>基准代码</label>
                <input className="input mono" value={benchmark} onChange={(e) => setBenchmark(e.target.value)} />
              </div>
              <div className="field">
                <label>固定基础参数 (JSON)</label>
                <input className="input mono" value={baseParamsText} onChange={(e) => setBaseParamsText(e.target.value)} placeholder="{}" />
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
              <div className={`mono ${gridCount > 25 || gridCount < 2 ? 'text-err' : 'text-muted'}`} style={{ fontSize: 12 }}>
                网格点数：{enableY ? `${xParsed.length} × ${yParsed.length} = ` : ''}
                <strong>{gridCount}</strong> / 25 · 预计 Mac mini 耗时约 <strong>{Math.ceil((gridCount * 15) / 60)} 分钟</strong>
              </div>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting || gridCount < 2 || gridCount > 25}
              >
                <Play size={14} /> {submitting ? '正在原子提交...' : `一键派发 ${gridCount} 个网格任务`}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Existing Sweep Groups Selector & Plateau Visualization */}
      {groups.length === 0 ? (
        <div className="risk-subpanel text-muted" style={{ textAlign: 'center', padding: 28 }}>
          暂无参数高原扫描记录。点击上方「发起新的 1D/2D 扫描」即可一键向 Mac mini 派发批量网格验证。
        </div>
      ) : (
        <>
          <div className="risk-subpanel">
            <div className="risk-subpanel-head">
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {groups.map((g) => {
                  const active = g.sweepId === selectedSweepId;
                  return (
                    <button
                      key={g.sweepId}
                      type="button"
                      className={`btn btn-sm mono ${active ? 'btn-primary' : ''}`}
                      onClick={() => setSelectedSweepId(g.sweepId)}
                    >
                      [{g.yKey ? '2D' : '1D'}] {g.name} ({g.doneCount}/{g.jobs.length})
                    </button>
                  );
                })}
              </div>

              <div className="track-workspace-bar" role="tablist" aria-label="参数高原目标指标">
                {(
                  [
                    ['sharpe', '夏普'],
                    ['calmar', '卡玛'],
                    ['return', '总收益'],
                    ['drawdown', '回撤'],
                    ['trades', '笔数'],
                  ] as const
                ).map(([mk, lbl]) => (
                  <button
                    key={mk}
                    type="button"
                    role="tab"
                    aria-selected={metricKey === mk}
                    className={`track-pill ${metricKey === mk ? 'active' : ''}`}
                    onClick={() => setMetricKey(mk)}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>

            {activeGroup && analysis && (
              <div className="stack-v" style={{ marginTop: 14 }}>
                <div className="text-muted mono" style={{ fontSize: 11.5 }}>
                  {activeGroup.sweepId} · {activeGroup.strategy.split('/').pop()} · {activeGroup.dateRange} · 完成{' '}
                  <strong>
                    {activeGroup.doneCount}/{activeGroup.jobs.length}
                  </strong>
                  {activeGroup.runningCount > 0 ? `（运行中 ${activeGroup.runningCount}）` : ''}
                </div>

                {/* Anti-overfitting Plateau Diagnostic */}
                {analysis.bestCell && analysis.plateauCell && (
                  <div className="kpi-grid" style={{ marginBottom: 0 }}>
                    <div className="kpi-card">
                      <div className="kpi-label">★ 全局单点极值</div>
                      <div
                        className={`kpi-value mono ${
                          metricKey === 'return'
                            ? analysis.bestCell.val >= 0
                              ? 'text-up'
                              : 'text-down'
                            : metricKey === 'drawdown'
                              ? 'text-down'
                              : 'text-brand'
                        }`}
                      >
                        {formatMetric(analysis.bestCell.val, metricKey)}
                      </div>
                      <div className="kpi-sub mono">
                        {activeGroup.xKey}={analysis.cols[analysis.bestCell.c]}
                        {analysis.is2D ? ` · ${activeGroup.yKey}=${analysis.rows[analysis.bestCell.r]}` : ''}
                      </div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">◎ 稳健高原中心 (邻域均值最优)</div>
                      <div className="kpi-value mono">{formatMetric(analysis.plateauCell.neighborMean, metricKey)}</div>
                      <div className="kpi-sub mono">
                        中心格 {activeGroup.xKey}={analysis.cols[analysis.plateauCell.c]}
                        {analysis.is2D ? ` · ${activeGroup.yKey}=${analysis.rows[analysis.plateauCell.r]}` : ''}
                      </div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">高原稳健度判定</div>
                      <div
                        className={`kpi-value mono ${
                          analysis.bestCell.r === analysis.plateauCell.r && analysis.bestCell.c === analysis.plateauCell.c
                            ? 'text-ok'
                            : 'text-warn'
                        }`}
                        style={{ fontSize: 15 }}
                      >
                        {analysis.bestCell.r === analysis.plateauCell.r && analysis.bestCell.c === analysis.plateauCell.c
                          ? 'PASS · 位于参数高原'
                          : 'CAUTION · 尖峰偏离高原'}
                      </div>
                      <div className="kpi-sub">
                        {analysis.bestCell.r === analysis.plateauCell.r && analysis.bestCell.c === analysis.plateauCell.c
                          ? '最优点与邻域稳健中心重合'
                          : '建议优先采用高原中心参数防过拟合'}
                      </div>
                    </div>
                  </div>
                )}

                {analysis.is2D ? (
                  <div className="table-wrap">
                    <table className="data-table corr-matrix-table">
                      <thead>
                        <tr>
                          <th className="sticky-col mono">
                            {activeGroup.yKey} \ {activeGroup.xKey}
                          </th>
                          {analysis.cols.map((xv) => (
                            <th key={xv} className="num mono">
                              {xv}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {analysis.rows.map((yv, r) => (
                          <tr key={yv}>
                            <td className="sticky-col mono" style={{ fontWeight: 600 }}>
                              {yv}
                            </td>
                            {analysis.cols.map((xv, c) => {
                              const cellJob = activeGroup.cells.get(`${yv}||${xv}`);
                              const val = analysis.grid[r]![c]!;
                              const isBest = analysis.bestCell?.r === r && analysis.bestCell?.c === c;
                              const isPlat = analysis.plateauCell?.r === r && analysis.plateauCell?.c === c;
                              const status = cellJob?.job.status;
                              return (
                                <td
                                  key={`${yv}-${xv}`}
                                  className="num mono sweep-heat-cell"
                                  style={{
                                    ...heatCellStyle(val, analysis.minV, analysis.maxV, analysis.higherIsBetter, metricKey === 'return'),
                                    cursor: cellJob ? 'pointer' : 'default',
                                    outline: isPlat ? '2px solid #facc15' : isBest ? '1px solid #38bdf8' : undefined,
                                  }}
                                  onClick={() => cellJob && onSelectJob(cellJob.job.job_id)}
                                  title={
                                    cellJob
                                      ? `点击查看详情 ${cellJob.job.job_id} (${status}) · 收益 ${cellJob.run?.total_return_pct ?? '—'}% · 回撤 ${cellJob.run?.max_drawdown_pct ?? '—'}%`
                                      : '无对应任务'
                                  }
                                >
                                  <div style={{ fontWeight: 700 }}>
                                    {isBest ? '★ ' : ''}
                                    {isPlat ? '◎ ' : ''}
                                    {status === 'done' ? formatMetric(val, metricKey) : status === 'running' ? 'RUN…' : status === 'queued' ? 'QUEUE' : '—'}
                                  </div>
                                  {status === 'done' && cellJob?.run && (
                                    <div style={{ fontSize: 10, opacity: 0.85 }}>
                                      {cellJob.run.total_return_pct != null ? `${cellJob.run.total_return_pct >= 0 ? '+' : ''}${cellJob.run.total_return_pct.toFixed(0)}%` : '—'} /{' '}
                                      {cellJob.run.max_drawdown_pct != null ? `${cellJob.run.max_drawdown_pct.toFixed(0)}%` : '—'}
                                    </div>
                                  )}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="stack-v">
                    <EChartBox option={chart1DOption} height={isMobile ? 250 : 290} />
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th className="sticky-col mono">{activeGroup.xKey}</th>
                            <th>状态</th>
                            <th className="num">总收益</th>
                            <th className="num">最大回撤</th>
                            <th className="num">夏普 (4%)</th>
                            <th className="num">卡玛</th>
                            <th className="num">成交笔数</th>
                          </tr>
                        </thead>
                        <tbody>
                          {analysis.cols.map((xv, c) => {
                            const item = activeGroup.cells.get(`||${xv}`);
                            const run = item?.run;
                            const calmar = computeAllocationExperience(run, null).calmar;
                            const isBest = analysis.bestCell?.c === c;
                            const isPlat = analysis.plateauCell?.c === c;
                            return (
                              <tr
                                key={xv}
                                style={{ cursor: item ? 'pointer' : 'default' }}
                                onClick={() => item && onSelectJob(item.job.job_id)}
                              >
                                <td className="sticky-col mono" style={{ fontWeight: 600 }}>
                                  {isBest ? '★ ' : ''}
                                  {isPlat ? '◎ ' : ''}
                                  {xv}
                                </td>
                                <td className="mono">{item?.job.status ?? '—'}</td>
                                <td
                                  className={`num mono ${
                                    run?.total_return_pct != null
                                      ? run.total_return_pct >= 0
                                        ? 'text-up'
                                        : 'text-down'
                                      : 'text-muted'
                                  }`}
                                >
                                  {run?.total_return_pct != null ? `${run.total_return_pct >= 0 ? '+' : ''}${run.total_return_pct.toFixed(2)}%` : '—'}
                                </td>
                                <td className="num mono text-down">
                                  {run?.max_drawdown_pct != null ? `${run.max_drawdown_pct.toFixed(2)}%` : '—'}
                                </td>
                                <td className="num mono">{run?.sharpe_rf04?.toFixed(3) ?? '—'}</td>
                                <td className="num mono">{calmar !== null ? calmar.toFixed(2) : '—'}</td>
                                <td className="num mono">{run?.trades?.count ?? '—'}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
