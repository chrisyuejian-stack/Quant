import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { AlertTriangle, ArrowLeft, Copy, Download, Pause, Play, Square } from 'lucide-react';
import { getArtifactState, getArtifactUrl, getJobLive } from '../api/client';
import type {
  CurveArtifact,
  JobLiveSnapshot,
  JobRecord,
  JobWithRun,
  PositionsArtifact,
  RunnerStatus,
  SignalsArtifact,
  TransactionsArtifact,
} from '../types';
import { EChartBox } from './EChartBox';

interface JobDetailViewProps {
  item: JobWithRun | null;
  runner?: RunnerStatus | null;
  onBack: () => void;
  onClone: (job: JobRecord) => void;
  onCancel: (jobId: string) => void;
}

type DetailTab = 'overview' | 'positions' | 'transactions' | 'reconcile' | 'logs';
type LoadStatus = 'idle' | 'loading' | 'ready' | 'missing' | 'error';

interface ResourceBox<T> {
  status: LoadStatus;
  data: T | null;
  error?: string;
}

const STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  running: '运行中',
  uploading: '上传产物中',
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
  return v >= 0 ? 'text-pos' : 'text-neg';
}

function heatBg(v: number): { bg: string; fg: string } {
  if (v >= 8) return { bg: '#0f766e', fg: '#ffffff' };
  if (v >= 3) return { bg: '#5eead4', fg: '#0f172a' };
  if (v > 0) return { bg: '#ccfbf1', fg: '#0f172a' };
  if (v <= -8) return { bg: '#b91c1c', fg: '#ffffff' };
  if (v <= -3) return { bg: '#fca5a5', fg: '#0f172a' };
  if (v < 0) return { bg: '#fee2e2', fg: '#0f172a' };
  return { bg: '#f1f5f9', fg: '#475569' };
}

function emptyRes<T>(): ResourceBox<T> {
  return { status: 'idle', data: null };
}

export function JobDetailView({ item, runner, onBack, onClone, onCancel }: JobDetailViewProps) {
  const [tab, setTab] = useState<DetailTab>('overview');
  const [live, setLive] = useState<JobLiveSnapshot | null>(item?.live || null);
  const [livePaused, setLivePaused] = useState(false);

  const [curveRes, setCurveRes] = useState<ResourceBox<CurveArtifact>>(emptyRes);
  const [positionsRes, setPositionsRes] = useState<ResourceBox<PositionsArtifact>>(emptyRes);
  const [signalsRes, setSignalsRes] = useState<ResourceBox<SignalsArtifact>>(emptyRes);
  const [transactionsRes, setTransactionsRes] = useState<ResourceBox<TransactionsArtifact>>(emptyRes);
  const [logsRes, setLogsRes] = useState<ResourceBox<string>>(emptyRes);

  const curve = curveRes.data;
  const positions = positionsRes.data;
  const signals = signalsRes.data;
  const transactions = transactionsRes.data;
  const logs = logsRes.data || '';

  const [signalKey, setSignalKey] = useState<'total_pos' | 'smallcap' | 'active'>('total_pos');
  const [txSearch, setTxSearch] = useState('');
  const [txSide, setTxSide] = useState('all');
  const [logLevel, setLogLevel] = useState('ALL');
  const [logSearch, setLogSearch] = useState('');
  const [logTailLimit, setLogTailLimit] = useState<number>(400);

  const jobId = item?.job.job_id;
  const status = item?.job.status;
  const isRunning = status === 'running' || status === 'uploading';
  const shouldLoadR2 = Boolean(jobId && status && status !== 'queued' && status !== 'running');
  const artifactFilesKey = (item?.run?.artifact_files || []).join(',');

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
    setLogTailLimit(400);
  }, [jobId]);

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

  const liveChartOption = useMemo<EChartsOption>(() => {
    const pts = live?.live_curve || [];
    return {
      tooltip: { trigger: 'axis' },
      legend: { data: ['策略收益(%)', '基准收益(%)'], top: 0 },
      grid: { left: 52, right: 20, top: 36, bottom: 32 },
      xAxis: { type: 'category', data: pts.map((p) => p[0]) },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
      series: [
        { name: '策略收益(%)', type: 'line', showSymbol: false, data: pts.map((p) => p[1]), lineStyle: { width: 2.2, color: '#1d4ed8' } },
        { name: '基准收益(%)', type: 'line', showSymbol: false, data: pts.map((p) => p[2]), lineStyle: { width: 1.5, type: 'dashed', color: '#64748b' } },
      ],
    };
  }, [live]);

  const equityAndDdOption = useMemo<EChartsOption>(() => {
    if (!curve) return {};
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { data: ['策略累计收益', '基准收益', '超额收益', '动态回撤'], top: 0 },
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      grid: [
        { left: 56, right: 24, top: 38, height: '54%' },
        { left: 56, right: 24, top: '68%', height: '20%' },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1] },
        { type: 'slider', xAxisIndex: [0, 1], bottom: 4, height: 18 },
      ],
      xAxis: [
        { type: 'category', data: curve.dates, boundaryGap: false, axisLabel: { show: false } },
        { type: 'category', gridIndex: 1, data: curve.dates, boundaryGap: false },
      ],
      yAxis: [
        { type: 'value', axisLabel: { formatter: '{value}%' } },
        { type: 'value', gridIndex: 1, max: 0, axisLabel: { formatter: '{value}%' } },
      ],
      series: [
        { name: '策略累计收益', type: 'line', showSymbol: false, data: curve.strategy_ret, lineStyle: { width: 2.2, color: '#1d4ed8' } },
        { name: '基准收益', type: 'line', showSymbol: false, data: curve.benchmark_ret, lineStyle: { width: 1.5, color: '#64748b' } },
        { name: '超额收益', type: 'line', showSymbol: false, data: curve.excess_ret, lineStyle: { width: 1.3, type: 'dashed', color: '#0f766e' } },
        {
          name: '动态回撤',
          type: 'line',
          xAxisIndex: 1,
          yAxisIndex: 1,
          showSymbol: false,
          data: curve.drawdown,
          lineStyle: { width: 1.2, color: '#dc2626' },
          areaStyle: { color: 'rgba(220, 38, 38, 0.18)' },
        },
      ],
    };
  }, [curve]);

  const positionsOption = useMemo<EChartsOption>(() => {
    if (!positions) return {};
    const palette: Record<string, string> = {
      '1000ETF': '#2563eb',
      主动小盘股: '#0f766e',
      成长ETF: '#d97706',
      转债ETF: '#0284c7',
      红利: '#dc2626',
      现金: '#cbd5e1',
    };
    return {
      tooltip: { trigger: 'axis', valueFormatter: (v) => `${Number(v).toFixed(1)}%` },
      legend: { data: positions.categories, top: 0 },
      grid: { left: 50, right: 20, top: 36, bottom: 48 },
      dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 4, height: 18 }],
      xAxis: { type: 'category', boundaryGap: false, data: positions.dates },
      yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%' } },
      series: positions.categories.map((cat) => ({
        name: cat,
        type: 'line',
        stack: 'alloc',
        showSymbol: false,
        areaStyle: { opacity: 0.78 },
        lineStyle: { width: 0.8 },
        itemStyle: { color: palette[cat] || '#64748b' },
        data: positions.weights[cat] || [],
      })),
    };
  }, [positions]);

  const signalsOption = useMemo<EChartsOption>(() => {
    if (!signals) return {};
    const s = signals.series[signalKey];
    const stuckForSeries = signals.stuck_spells.filter((x) => x.series === signalKey);
    const markAreas = stuckForSeries.map((sp) => [
      { name: `卡档 ${sp.periods}期`, xAxis: sp.start_date, itemStyle: { color: 'rgba(220, 38, 38, 0.16)' } },
      { xAxis: sp.end_date },
    ]);

    // Map breaker_events onto the closest rebalance date category on xAxis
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
          itemStyle: { color: '#ea580c' },
        };
      })
      .filter(Boolean);

    return {
      tooltip: { trigger: 'axis' },
      legend: { data: ['Raw 原始信号(%)', 'Confirmed 确认档位(%)'], top: 0 },
      grid: { left: 52, right: 20, top: 36, bottom: 48 },
      dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 4, height: 18 }],
      xAxis: { type: 'category', data: signals.rebalance_dates },
      yAxis: { type: 'value', min: 0, max: 105, axisLabel: { formatter: '{value}%' } },
      series: [
        {
          name: 'Raw 原始信号(%)',
          type: 'line',
          step: 'end',
          showSymbol: false,
          data: s.raw,
          lineStyle: { width: 1.5, type: 'dashed', color: '#94a3b8' },
        },
        {
          name: 'Confirmed 确认档位(%)',
          type: 'line',
          step: 'end',
          showSymbol: false,
          data: s.confirmed,
          lineStyle: { width: 2.3, color: '#1d4ed8' },
          markArea: markAreas.length > 0 ? { data: markAreas as never, label: { color: '#991b1b', fontSize: 10 } } : undefined,
          markPoint:
            breakerPoints.length > 0
              ? {
                  symbol: 'pin',
                  symbolSize: 38,
                  label: { fontSize: 9, color: '#fff' },
                  tooltip: {
                    formatter: '{b}',
                  },
                  data: breakerPoints as never,
                }
              : undefined,
        },
      ],
    };
  }, [signals, signalKey]);

  const symbolPnlOption = useMemo<EChartsOption>(() => {
    if (!transactions) return {};
    const top = transactions.by_symbol.slice(0, 14).slice().reverse();
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: 112, right: 28, top: 12, bottom: 28 },
      xAxis: { type: 'value', axisLabel: { formatter: '¥{value}' } },
      yAxis: { type: 'category', data: top.map((x) => x.name) },
      series: [
        {
          type: 'bar',
          data: top.map((x) => ({
            value: x.realized_pnl,
            itemStyle: { color: x.realized_pnl >= 0 ? '#0f766e' : '#dc2626' },
          })),
        },
      ],
    };
  }, [transactions]);

  const reconcileCurveOption = useMemo<EChartsOption>(() => {
    if (!curve) return {};
    return {
      tooltip: { trigger: 'axis' },
      legend: { data: ['本地引擎收益(%)', '聚宽官方参考(%)'], top: 0 },
      grid: { left: 52, right: 20, top: 36, bottom: 32 },
      xAxis: { type: 'category', data: curve.dates },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
      series: [
        { name: '本地引擎收益(%)', type: 'line', showSymbol: false, data: curve.strategy_ret, lineStyle: { width: 2.2, color: '#1d4ed8' } },
        {
          name: '聚宽官方参考(%)',
          type: 'line',
          showSymbol: false,
          data: curve.ref_strategy_ret || [],
          lineStyle: { width: 1.6, type: 'dashed', color: '#d97706' },
        },
      ],
    };
  }, [curve]);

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
  const liveStamp = live?.updated_at || job.updated_at;
  const liveAgeMs = liveStamp ? Date.now() - Date.parse(liveStamp) : 0;
  const isStalled = isRunning && (!runner?.online || (Number.isFinite(liveAgeMs) && liveAgeMs > 60_000));
  const showLiveMonitor = job.status === 'running' || (job.status === 'uploading' && !curve);
  const showArtifactTabs = job.status !== 'running' && (job.status !== 'uploading' || Boolean(curve));

  const recCurve = run?.reconcile?.curve;
  const recDiffPp = recCurve?.return_diff_pp;
  const reconcileFailed =
    recDiffPp !== null && recDiffPp !== undefined && Number.isFinite(recDiffPp) && Math.abs(recDiffPp) > 1.0;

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
        <div className="text-muted" style={{ padding: 20, textAlign: 'center' }}>
          正在从 Cloudflare R2 读取 <span className="mono">{name}</span>...
        </div>
      );
    }
    if (st === 'missing') {
      return (
        <div
          style={{
            padding: '16px 20px',
            borderRadius: 8,
            background: 'var(--warn-bg)',
            border: '1px solid #fde68a',
            color: 'var(--warn)',
            fontSize: 13,
          }}
        >
          R2 上缺失产物文件 <strong className="mono">{name}</strong>（上传未完成或历史运行未包含该产物）。
        </div>
      );
    }
    return (
      <div
        style={{
          padding: '16px 20px',
          borderRadius: 8,
          background: 'var(--neg-bg)',
          border: '1px solid #fecaca',
          color: 'var(--neg)',
          fontSize: 13,
        }}
      >
        读取 R2 产物 <strong className="mono">{name}</strong> 失败：{errText || '未知错误'}
      </div>
    );
  }

  const uploadedSet = new Set(run?.artifact_files || []);

  return (
    <div className="stack-v">
      {/* Header bar */}
      <div className="panel">
        <div className="panel-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-sm" onClick={onBack}>
              <ArrowLeft size={13} /> 返回队列
            </button>
            <h1 className="panel-title mono" style={{ fontSize: 15 }}>{job.job_id}</h1>
            <span className={`badge badge-${job.status}`}>{STATUS_LABEL[job.status] || job.status}</span>
            {reconcileFailed && (
              <span className="badge badge-failed">未通过对账</span>
            )}
            <span className="text-muted mono" style={{ fontSize: 12 }}>
              {job.strategy.split('/').pop()} · {job.start_date} ~ {job.end_date}
            </span>
          </div>

          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-sm" onClick={() => onClone(job)}>
              <Copy size={13} /> 复制为对照
            </button>
            {(isRunning || job.status === 'queued') && (
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => onCancel(job.job_id)}
                disabled={job.cancel_requested}
              >
                <Square size={12} /> {job.cancel_requested ? '取消中...' : '终止任务'}
              </button>
            )}
          </div>
        </div>
        {job.notes && (
          <div style={{ padding: '10px 18px', fontSize: 12, color: 'var(--text-secondary)', background: 'var(--bg-subtle)' }}>
            <strong>备注：</strong>{job.notes}
            {Object.keys(job.params_override || {}).length > 0 && (
              <span className="mono" style={{ marginLeft: 12, color: 'var(--warn)' }}>
                覆盖参数: {JSON.stringify(job.params_override)}
              </span>
            )}
          </div>
        )}
      </div>

      {/* P1-2: Prominent top red banner when reconciliation fails (|return_diff_pp| > 1.0 pp) */}
      {reconcileFailed && (
        <div
          className="panel"
          role="alert"
          style={{ borderColor: '#f87171', background: 'var(--neg-bg)' }}
        >
          <div
            className="panel-body"
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: 12,
              flexWrap: 'wrap',
              color: 'var(--neg)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <AlertTriangle size={18} style={{ flexShrink: 0 }} />
              <div style={{ fontSize: 13 }}>
                <strong>未通过聚宽官方对账验收：</strong>
                本地总收益 <strong className="mono">{fmtPct(recCurve?.local_total_return_pct ?? run?.total_return_pct)}</strong>
                {' vs '}
                聚宽官方参考 <strong className="mono">{fmtPct(recCurve?.ref_total_return_pct)}</strong>
                （偏差 <strong className="mono">{recDiffPp! >= 0 ? '+' : ''}{recDiffPp!.toFixed(2)} pp</strong>，超出 ±1.00 pp 验收门槛）。
                请勿将当前结果作为策略优化或 A/B 结论。
              </div>
            </div>
            <button
              type="button"
              className="btn btn-danger btn-sm"
              onClick={() => setTab('reconcile')}
            >
              查看对账差异明细 →
            </button>
          </div>
        </div>
      )}

      {job.status === 'uploading' && (
        <div
          className="live-banner"
          style={isStalled ? { background: 'var(--warn-bg)', borderColor: '#fcd34d', marginBottom: 0 } : { marginBottom: 0 }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, fontWeight: 600, color: isStalled ? 'var(--warn)' : 'var(--brand)' }}>
            <AlertTriangle size={15} />
            {isStalled
              ? `上传阶段进度停滞（${!runner?.online ? 'Mac mini 当前离线' : '超过 60 秒未收到完成确认'}，最后更新 ${liveStamp || '—'}）`
              : '回测计算已结束，正在向 Cloudflare R2 上传产物...'}
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            {curve
              ? '已从 R2 检测到完整净值曲线，下方直接展示已上传完成的完整图表（不再停留在半截实时预览）。'
              : '暂未在 R2 读到完整 curve.json，下方暂显示最后一条实时采样快照。'}
          </div>
        </div>
      )}

      {job.status === 'done' && run?.error && (
        <div
          className="panel"
          style={{ borderColor: '#fcd34d', background: 'var(--warn-bg)' }}
        >
          <div className="panel-body" style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--warn)', fontSize: 13 }}>
            <AlertTriangle size={15} style={{ flexShrink: 0 }} />
            <span><strong>部分产物告警：</strong>{run.error}</span>
          </div>
        </div>
      )}

      {/* LIVE RUNNING MONITOR */}
      {showLiveMonitor && (
        <div className="stack-v">
          <div
            className="live-banner"
            style={isStalled ? { background: 'var(--warn-bg)', borderColor: '#fcd34d' } : undefined}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 14, color: isStalled ? 'var(--warn)' : undefined }}>
                  {isStalled ? (
                    <>
                      进度停滞（{!runner?.online ? 'Mac mini 当前离线' : '逾 60 秒未收到新采样'}） · 最后模拟日 <span className="mono">{live?.current_date || '—'}</span>
                    </>
                  ) : (
                    <>
                      Mac mini 正在实时运行回测 · 当前模拟交易日 <span className="mono">{live?.current_date || '准备中...'}</span>
                    </>
                  )}
                </div>
                <div className="text-muted mono" style={{ fontSize: 12 }}>
                  进度 {live?.days_done ?? 0} / {live?.total_days ?? 0} 天 ({live?.progress_pct?.toFixed(1) ?? '0.0'}%) · seq #{live?.seq ?? 0}
                  {live?.updated_at ? ` · 更新于 ${live.updated_at}` : ''}
                </div>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setLivePaused((v) => !v)}>
                {livePaused ? <Play size={13} /> : <Pause size={13} />}
                {livePaused ? '恢复 2s 轮询' : '暂停刷新'}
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
              <div className="kpi-label">实时累计收益</div>
              <div className={`kpi-value mono ${toneClass(live?.strategy_ret_pct)}`}>
                {fmtPct(live?.strategy_ret_pct)}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">实时基准收益</div>
              <div className="kpi-value mono">{fmtPct(live?.benchmark_ret_pct)}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">实时最大回撤</div>
              <div className="kpi-value mono text-neg">{live ? `${live.max_dd_pct.toFixed(2)}%` : '—'}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">成交笔数 / 报错</div>
              <div className="kpi-value mono">
                {live?.trade_count ?? 0} / <span className={(live?.error_count ?? 0) > 0 ? 'text-neg' : ''}>{live?.error_count ?? 0}</span>
              </div>
            </div>
          </div>

          <div className="grid-2">
            <section className="panel">
              <div className="panel-header"><h2 className="panel-title">实时生长净值曲线（每 2 秒更新）</h2></div>
              <div className="panel-body">
                <EChartBox option={liveChartOption} height={320} />
              </div>
            </section>
            <section className="panel">
              <div className="panel-header"><h2 className="panel-title">实时运行日志流（最新 80 行）</h2></div>
              <div className="panel-body">
                <div className="log-terminal" style={{ height: 320 }}>
                  {filteredLogLines.length === 0 ? '等待 Mac mini 推送首条日志...' : filteredLogLines.join('\n')}
                </div>
              </div>
            </section>
          </div>
        </div>
      )}

      {/* COMPLETED / HISTORICAL TABS (also shown during uploading once R2 curve.json is ready) */}
      {showArtifactTabs && (
        <div className="stack-v">
          {run && (
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-label">总收益 / 年化</div>
                <div className={`kpi-value mono ${toneClass(run.total_return_pct)}`}>
                  {fmtPct(run.total_return_pct)}
                </div>
                <div className="kpi-sub mono">年化 {fmtPct(run.annualized_return_pct)}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">基准 / 超额收益</div>
                <div className={`kpi-value mono ${toneClass(run.excess_return_pct)}`}>{fmtPct(run.excess_return_pct)}</div>
                <div className="kpi-sub mono">基准 {fmtPct(run.benchmark_return_pct)}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">最大回撤</div>
                <div className={`kpi-value mono ${run.max_drawdown_pct != null ? 'text-neg' : 'text-muted'}`}>
                  {run.max_drawdown_pct !== undefined && run.max_drawdown_pct !== null ? `${run.max_drawdown_pct.toFixed(2)}%` : '—'}
                </div>
                <div className="kpi-sub mono">谷底 {run.max_drawdown_date || '—'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">夏普比率 (rf=4% / 0%)</div>
                <div className="kpi-value mono">{run.sharpe_rf04?.toFixed(3) ?? '—'}</div>
                <div className="kpi-sub mono">rf=0%: {run.sharpe_rf0?.toFixed(2) ?? '—'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">成交笔数 / 手续费</div>
                <div className="kpi-value mono">{run.trades?.count ?? '—'}</div>
                <div className="kpi-sub mono">费用 ¥{run.trades?.total_fee?.toFixed(0) ?? '—'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">日志报错 / 耗时</div>
                <div className={`kpi-value mono ${(run.trades?.error_count ?? 0) > 0 ? 'text-warn' : ''}`}>
                  {run.trades?.error_count ?? 0}
                </div>
                <div className="kpi-sub mono">耗时 {run.elapsed_seconds ? `${run.elapsed_seconds.toFixed(1)}s` : '—'}</div>
              </div>
            </div>
          )}

          {job.status === 'failed' && run?.error && (
            <div className="panel">
              <div className="panel-header"><h2 className="panel-title text-neg">失败报错信息</h2></div>
              <div className="panel-body">
                <div className="log-terminal">{run.error}</div>
              </div>
            </div>
          )}

          <section className="panel">
            <div className="sub-tabs" role="tablist">
              {(
                [
                  ['overview', '收益与分段总览'],
                  ['positions', '仓位堆叠与 Kernel 信号'],
                  ['transactions', '成交明细与盈亏归因'],
                  ['reconcile', '聚宽官方对账'],
                  ['logs', '完整日志与产物下载'],
                ] as [DetailTab, string][]
              ).map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  role="tab"
                  aria-selected={tab === k}
                  className={`sub-tab ${tab === k ? 'active' : ''}`}
                  onClick={() => setTab(k)}
                >
                  {label}
                  {k === 'reconcile' && reconcileFailed ? ' (!)' : ''}
                </button>
              ))}
            </div>

            <div className="panel-body">
              {tab === 'overview' && (
                <div className="stack-v">
                  {curve ? (
                    <EChartBox option={equityAndDdOption} height={420} />
                  ) : (
                    renderMissingState('curve.json', curveRes.status, curveRes.error)
                  )}

                  <div className="grid-2">
                    <div>
                      <h3 style={{ margin: '0 0 10px', fontSize: 13 }}>分年度与熊牛分段检验（experiment_protocol.md）</h3>
                      <div className="table-wrap">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>区间</th>
                              <th className="num">策略</th>
                              <th className="num">基准</th>
                              <th className="num">超额</th>
                              <th className="num">最大回撤</th>
                            </tr>
                          </thead>
                          <tbody>
                            {run?.segments &&
                              Object.entries(run.segments).map(([k, seg]) => (
                                <tr key={k} style={{ background: '#f8fafc' }}>
                                  <td>
                                    <strong>{k === 'bear_2023_2024' ? '下跌段' : k === 'bull_2024_2026' ? '上涨段' : k}</strong>
                                    <div className="mono text-muted" style={{ fontSize: 11 }}>{seg.start} ~ {seg.end}</div>
                                  </td>
                                  <td className={`num mono ${toneClass(seg.strategy_pct)}`}>{fmtPct(seg.strategy_pct)}</td>
                                  <td className="num mono">{fmtPct(seg.benchmark_pct)}</td>
                                  <td className={`num mono ${toneClass(seg.strategy_pct - seg.benchmark_pct)}`}>
                                    {fmtPct(seg.strategy_pct - seg.benchmark_pct)}
                                  </td>
                                  <td className="num mono text-neg">{seg.max_dd_pct.toFixed(2)}%</td>
                                </tr>
                              ))}
                            {run?.annual &&
                              Object.entries(run.annual).map(([yr, a]) => (
                                <tr key={yr}>
                                  <td className="mono">{yr} 年</td>
                                  <td className={`num mono ${toneClass(a.strategy_pct)}`}>{fmtPct(a.strategy_pct)}</td>
                                  <td className="num mono">{fmtPct(a.benchmark_pct)}</td>
                                  <td className={`num mono ${toneClass(a.excess_pct)}`}>{fmtPct(a.excess_pct)}</td>
                                  <td className="num mono text-neg">{a.max_dd_pct.toFixed(2)}%</td>
                                </tr>
                              ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    <div>
                      <h3 style={{ margin: '0 0 10px', fontSize: 13 }}>月度收益热力图 (%)</h3>
                      <div className="table-wrap">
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
                                <td className="mono" style={{ fontWeight: 600 }}>{year}</td>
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
                    </div>
                  </div>
                </div>
              )}

              {tab === 'positions' && (
                <div className="stack-v">
                  <div>
                    <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>6 大类资产仓位堆叠面积图（实际权益敞口一目了然）</h3>
                    {positions ? (
                      <EChartBox option={positionsOption} height={340} />
                    ) : (
                      renderMissingState('positions.json', positionsRes.status, positionsRes.error)
                    )}
                  </div>

                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, flexWrap: 'wrap', gap: 8 }}>
                      <h3 style={{ margin: 0, fontSize: 13 }}>
                        Kernel 确认延迟与熔断诊断（红色区间 = 连续 ≥4 期卡档；橙色图钉 = 熔断事件）
                      </h3>
                      <div className="toolbar">
                        {(
                          [
                            ['total_pos', 'Layer1 总仓位'],
                            ['smallcap', 'Layer2A 小盘权重'],
                            ['active', 'Factor Health 主动比例'],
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
                        <EChartBox option={signalsOption} height={300} />
                        {signals.stuck_spells.length > 0 && (
                          <div style={{ marginTop: 10, fontSize: 12, color: 'var(--neg)' }}>
                            共检测到 <strong>{signals.stuck_spells.length}</strong> 段卡档区间：
                            {signals.stuck_spells.map((sp, i) => (
                              <span key={i} className="mono" style={{ marginLeft: 8 }}>
                                [{sp.series}: {sp.start_date}~{sp.end_date} ({sp.periods}期)]
                              </span>
                            ))}
                          </div>
                        )}
                        {signals.breaker_events && signals.breaker_events.length > 0 && (
                          <div style={{ marginTop: 8, fontSize: 12, color: 'var(--warn)' }}>
                            共触发 <strong>{signals.breaker_events.length}</strong> 次熔断事件：
                            {signals.breaker_events.map((ev, i) => (
                              <span key={i} className="mono" style={{ marginLeft: 8 }}>
                                [{ev.date} {ev.code}: {ev.reason}]
                              </span>
                            ))}
                          </div>
                        )}
                      </>
                    ) : (
                      renderMissingState('signals.json', signalsRes.status, signalsRes.error)
                    )}
                  </div>

                  {positions && positions.latest_snapshot.length > 0 && (
                    <div>
                      <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>
                        期末持仓快照（{positions.latest_snapshot[0].date}）
                      </h3>
                      <div className="table-wrap">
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
                                <td className={`num mono ${p.float_pnl >= 0 ? 'text-pos' : 'text-neg'}`}>
                                  {p.float_pnl >= 0 ? '+' : ''}¥{p.float_pnl.toFixed(1)}
                                </td>
                                <td className="num mono">{p.weight_pct.toFixed(2)}%</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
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
                        <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>单标的平仓盈亏贡献归因（排查利润集中度）</h3>
                        <EChartBox option={symbolPnlOption} height={320} />
                      </div>

                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
                          <h3 style={{ margin: 0, fontSize: 13 }}>逐笔成交明细（匹配 {filteredTx.length} 条，页面显示前 100 条）</h3>
                          <div className="toolbar">
                            <input
                              className="input"
                              placeholder="筛选代码/名称/日期"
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
                        <div className="table-wrap">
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
                                    <span className={`badge ${t.side === '买' ? 'badge-running' : 'badge-cancelled'}`}>{t.side}</span>
                                  </td>
                                  <td className="num mono">{t.shares}</td>
                                  <td className="num mono">{t.price.toFixed(3)}</td>
                                  <td className="num mono">¥{Math.abs(t.amount).toLocaleString()}</td>
                                  <td className={`num mono ${t.realized_pnl > 0 ? 'text-pos' : t.realized_pnl < 0 ? 'text-neg' : 'text-muted'}`}>
                                    {t.realized_pnl !== 0 ? `${t.realized_pnl > 0 ? '+' : ''}${t.realized_pnl.toFixed(1)}` : '—'}
                                  </td>
                                  <td className="num mono text-muted">¥{t.fee.toFixed(2)}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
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
                      <div className="kpi-grid">
                        <div className="kpi-card">
                          <div className="kpi-label">收益差（本地 - 聚宽）</div>
                          <div className={`kpi-value mono ${reconcileFailed ? 'text-neg' : toneClass(recDiffPp)}`}>
                            {recDiffPp !== null && recDiffPp !== undefined
                              ? `${recDiffPp >= 0 ? '+' : ''}${recDiffPp.toFixed(2)} pp`
                              : '—'}
                          </div>
                          <div className="kpi-sub">验收门槛：|偏差| ≤ 1.00 pp</div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">日收益相关系数</div>
                          <div className={`kpi-value mono ${(run.reconcile.curve?.daily_return_corr ?? 0) >= 0.99 ? 'text-pos' : 'text-warn'}`}>
                            {run.reconcile.curve?.daily_return_corr?.toFixed(4) ?? '—'}
                          </div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">订单召回 / 精确率</div>
                          <div className="kpi-value mono">
                            {run.reconcile.transactions?.recall_pct ?? '—'}% / {run.reconcile.transactions?.precision_pct ?? '—'}%
                          </div>
                          <div className="kpi-sub mono">
                            匹配 {run.reconcile.transactions?.matched_orders ?? '—'} / 参考 {run.reconcile.transactions?.unique_ref_orders ?? '—'} 笔
                          </div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">成交均价偏差</div>
                          <div className="kpi-value mono">
                            {run.reconcile.transactions?.mean_price_diff_pct != null
                              ? `${run.reconcile.transactions.mean_price_diff_pct}%`
                              : '—'}
                          </div>
                        </div>
                      </div>

                      {curve ? (
                        <div>
                          <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>本地回测 vs 聚宽官方净值叠加</h3>
                          <EChartBox option={reconcileCurveOption} height={320} />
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
                                  <div className={`kpi-value mono ${ch.perfect ? 'text-pos' : 'text-warn'}`} style={{ fontSize: 16 }}>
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
                              <div
                                style={{
                                  padding: '12px 16px',
                                  borderRadius: 8,
                                  background: 'var(--pos-bg)',
                                  color: 'var(--pos)',
                                  fontSize: 13,
                                }}
                              >
                                全部 6 路 Kernel 信号在所有共同调仓日上 100% 一致。
                              </div>
                            ) : (
                              <div className="table-wrap">
                                <table className="data-table">
                                  <thead>
                                    <tr>
                                      <th>信号调仓日</th>
                                      <th>信号通道</th>
                                      <th className="num">本地引擎值 (%)</th>
                                      <th className="num">聚宽官方参考 (%)</th>
                                      <th className="num">差值 (pp)</th>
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
                                          <td className={`num mono ${delta !== null ? 'text-neg' : 'text-muted'}`}>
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
                  {/* P1-5: Direct download bar for all 8 whitelisted R2 artifacts */}
                  <div
                    style={{
                      padding: '12px 14px',
                      borderRadius: 8,
                      background: 'var(--bg-subtle)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>
                      R2 原始与预聚合产物下载（白名单 8 文件）
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                      {ALL_WHITE_ARTIFACTS.map((fname) => {
                        const knownPresent = uploadedSet.size === 0 || uploadedSet.has(fname);
                        return (
                          <a
                            key={fname}
                            href={getArtifactUrl(job.job_id, fname)}
                            download={`${job.job_id}_${fname}`}
                            className="btn btn-sm mono"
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
                      <div className="toolbar" style={{ justifyContent: 'space-between' }}>
                        <div className="toolbar">
                          <select
                            className="select"
                            value={logLevel}
                            onChange={(e) => {
                              setLogLevel(e.target.value);
                              setLogTailLimit(400);
                            }}
                          >
                            <option value="ALL">全部日志级别</option>
                            <option value="ERROR">仅 ERROR（资金不足/异常）</option>
                            <option value="WARNING">仅 WARNING</option>
                            <option value="INFO">仅 INFO</option>
                          </select>
                          <input
                            className="input"
                            style={{ width: 240 }}
                            placeholder="关键词搜索（如 熔断 / 资金 / 信号日）"
                            value={logSearch}
                            onChange={(e) => {
                              setLogSearch(e.target.value);
                              setLogTailLimit(400);
                            }}
                          />
                          <span className="text-muted mono" style={{ fontSize: 12 }}>
                            当前渲染尾部 {visibleLogLines.length} / 共 {filteredLogLines.length} 行
                          </span>
                        </div>
                        <div style={{ display: 'flex', gap: 8 }}>
                          {filteredLogLines.length > visibleLogLines.length && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setLogTailLimit((n) => n + 800)}
                            >
                              往前多看 800 行
                            </button>
                          )}
                          {logTailLimit > 400 && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setLogTailLimit(400)}
                            >
                              仅看尾部 400 行
                            </button>
                          )}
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
