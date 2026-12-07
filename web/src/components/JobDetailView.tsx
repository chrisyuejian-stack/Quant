import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { AlertTriangle, ArrowLeft, Copy, Download, Pause, Play, Square } from 'lucide-react';
import { getArtifact, getJobLive } from '../api/client';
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

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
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

export function JobDetailView({ item, runner, onBack, onClone, onCancel }: JobDetailViewProps) {
  const [tab, setTab] = useState<DetailTab>('overview');
  const [live, setLive] = useState<JobLiveSnapshot | null>(item?.live || null);
  const [livePaused, setLivePaused] = useState(false);

  const [curve, setCurve] = useState<CurveArtifact | null>(null);
  const [positions, setPositions] = useState<PositionsArtifact | null>(null);
  const [signals, setSignals] = useState<SignalsArtifact | null>(null);
  const [transactions, setTransactions] = useState<TransactionsArtifact | null>(null);
  const [logs, setLogs] = useState<string>('');
  const [signalKey, setSignalKey] = useState<'total_pos' | 'smallcap' | 'active'>('total_pos');

  const [txSearch, setTxSearch] = useState('');
  const [txSide, setTxSide] = useState('all');
  const [logLevel, setLogLevel] = useState('ALL');
  const [logSearch, setLogSearch] = useState('');

  const jobId = item?.job.job_id;
  const status = item?.job.status;
  const isRunning = status === 'running' || status === 'uploading';
  const shouldLoadR2 = Boolean(jobId && status && status !== 'queued' && status !== 'running');
  const artifactFilesKey = (item?.run?.artifact_files || []).join(',');

  useEffect(() => {
    setLive(item?.live || null);
  }, [jobId, item?.live]);

  // Reset cached artifacts when switching jobs
  useEffect(() => {
    setCurve(null);
    setPositions(null);
    setSignals(null);
    setTransactions(null);
    setLogs('');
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

  // Load R2 artifacts as soon as status enters uploading / terminal (do NOT wait for uploading -> done)
  useEffect(() => {
    if (!jobId || !shouldLoadR2) return;
    let active = true;

    Promise.all([
      getArtifact<CurveArtifact>(jobId, 'curve.json'),
      getArtifact<PositionsArtifact>(jobId, 'positions.json'),
      getArtifact<SignalsArtifact>(jobId, 'signals.json'),
      getArtifact<TransactionsArtifact>(jobId, 'transactions.json'),
      getArtifact<string>(jobId, 'log.txt'),
    ]).then(([c, p, s, t, l]) => {
      if (!active) return;
      if (c) setCurve(c);
      if (p) setPositions(p);
      if (s) setSignals(s);
      if (t) setTransactions(t);
      if (l) setLogs(l);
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
            <span className={`badge badge-${job.status}`}>{job.status}</span>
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
              <div className={`kpi-value mono ${(live?.strategy_ret_pct ?? 0) >= 0 ? 'text-pos' : 'text-neg'}`}>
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
                <div className={`kpi-value mono ${(run.total_return_pct ?? 0) >= 0 ? 'text-pos' : 'text-neg'}`}>
                  {fmtPct(run.total_return_pct)}
                </div>
                <div className="kpi-sub mono">年化 {fmtPct(run.annualized_return_pct)}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">基准 / 超额收益</div>
                <div className="kpi-value mono text-pos">{fmtPct(run.excess_return_pct)}</div>
                <div className="kpi-sub mono">基准 {fmtPct(run.benchmark_return_pct)}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">最大回撤</div>
                <div className="kpi-value mono text-neg">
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
                  ['logs', '完整日志'],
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
                </button>
              ))}
            </div>

            <div className="panel-body">
              {tab === 'overview' && (
                <div className="stack-v">
                  {curve ? (
                    <EChartBox option={equityAndDdOption} height={420} />
                  ) : (
                    <div className="text-muted" style={{ padding: 24, textAlign: 'center' }}>正在从 R2 加载净值曲线...</div>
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
                                  <td className={`num mono ${seg.strategy_pct >= 0 ? 'text-pos' : 'text-neg'}`}>{fmtPct(seg.strategy_pct)}</td>
                                  <td className="num mono">{fmtPct(seg.benchmark_pct)}</td>
                                  <td className={`num mono ${seg.strategy_pct - seg.benchmark_pct >= 0 ? 'text-pos' : 'text-neg'}`}>
                                    {fmtPct(seg.strategy_pct - seg.benchmark_pct)}
                                  </td>
                                  <td className="num mono text-neg">{seg.max_dd_pct.toFixed(2)}%</td>
                                </tr>
                              ))}
                            {run?.annual &&
                              Object.entries(run.annual).map(([yr, a]) => (
                                <tr key={yr}>
                                  <td className="mono">{yr} 年</td>
                                  <td className={`num mono ${a.strategy_pct >= 0 ? 'text-pos' : 'text-neg'}`}>{fmtPct(a.strategy_pct)}</td>
                                  <td className="num mono">{fmtPct(a.benchmark_pct)}</td>
                                  <td className={`num mono ${a.excess_pct >= 0 ? 'text-pos' : 'text-neg'}`}>{fmtPct(a.excess_pct)}</td>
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
                      <div className="text-muted">暂无持仓产物</div>
                    )}
                  </div>

                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, flexWrap: 'wrap', gap: 8 }}>
                      <h3 style={{ margin: 0, fontSize: 13 }}>
                        Kernel 确认延迟诊断（红色高亮 = 连续 ≥4 期 raw &lt; confirmed 卡档区间）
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
                      </>
                    ) : (
                      <div className="text-muted">暂无信号产物</div>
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
                  {transactions && (
                    <>
                      <div>
                        <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>单标的平仓盈亏贡献归因（排查利润集中度）</h3>
                        <EChartBox option={symbolPnlOption} height={320} />
                      </div>

                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
                          <h3 style={{ margin: 0, fontSize: 13 }}>逐笔成交明细（最近 {filteredTx.length} 条）</h3>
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
                          <div className="kpi-value mono">
                            {run.reconcile.curve?.return_diff_pp !== null && run.reconcile.curve?.return_diff_pp !== undefined
                              ? `${run.reconcile.curve.return_diff_pp >= 0 ? '+' : ''}${run.reconcile.curve.return_diff_pp.toFixed(2)} pp`
                              : '—'}
                          </div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">日收益相关系数</div>
                          <div className="kpi-value mono text-pos">{run.reconcile.curve?.daily_return_corr?.toFixed(4) ?? '—'}</div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">订单召回 / 精确率</div>
                          <div className="kpi-value mono">
                            {run.reconcile.transactions?.recall_pct ?? '—'}% / {run.reconcile.transactions?.precision_pct ?? '—'}%
                          </div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">成交均价偏差</div>
                          <div className="kpi-value mono">{run.reconcile.transactions?.mean_price_diff_pct ?? '—'}%</div>
                        </div>
                      </div>

                      {curve && (
                        <div>
                          <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>本地回测 vs 聚宽官方净值叠加</h3>
                          <EChartBox option={reconcileCurveOption} height={320} />
                        </div>
                      )}

                      {run.reconcile.signals && (
                        <div>
                          <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>6 路信号逐调仓日一致率</h3>
                          <pre className="log-terminal" style={{ maxHeight: 220 }}>
                            {JSON.stringify(run.reconcile.signals, null, 2)}
                          </pre>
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
                  <div className="toolbar" style={{ justifyContent: 'space-between' }}>
                    <div className="toolbar">
                      <select className="select" value={logLevel} onChange={(e) => setLogLevel(e.target.value)}>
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
                        onChange={(e) => setLogSearch(e.target.value)}
                      />
                    </div>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => {
                        const blob = new Blob([logs], { type: 'text/plain;charset=utf-8' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = `${job.job_id}_log.txt`;
                        a.click();
                        URL.revokeObjectURL(url);
                      }}
                    >
                      <Download size={13} /> 下载日志
                    </button>
                  </div>
                  <div className="log-terminal">
                    {filteredLogLines.length === 0 ? '无匹配日志行' : filteredLogLines.map((line, i) => {
                      const cls = line.includes('ERROR') ? 'log-line-err' : line.includes('WARNING') ? 'log-line-warn' : '';
                      return (
                        <span key={i} className={cls}>
                          {line}
                          {'\n'}
                        </span>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
