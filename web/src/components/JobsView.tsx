import { useMemo, useState } from 'react';
import { Activity, Copy, GitCompare, Search, Square } from 'lucide-react';
import type { JobRecord, JobWithRun, OverviewResponse } from '../types';

interface JobsViewProps {
  overview: OverviewResponse | null;
  jobs: JobWithRun[];
  selectedCompareIds: string[];
  onToggleCompare: (jobId: string) => void;
  onOpenCompare: () => void;
  onSelectJob: (jobId: string) => void;
  onCloneJob: (job: JobRecord) => void;
  onCancelJob: (jobId: string) => void;
}

const STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  running: '运行中',
  uploading: '上传产物',
  done: '已完成',
  failed: '失败',
  cancelled: '已取消',
};

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

function toneClass(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'text-muted';
  return v >= 0 ? 'text-pos' : 'text-neg';
}

export function JobsView({
  overview,
  jobs,
  selectedCompareIds,
  onToggleCompare,
  onOpenCompare,
  onSelectJob,
  onCloneJob,
  onCancelJob,
}: JobsViewProps) {
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [authorFilter, setAuthorFilter] = useState<string>('all');
  const [query, setQuery] = useState<string>('');

  const authors = useMemo(() => {
    const s = new Set<string>();
    jobs.forEach((x) => s.add(x.job.author));
    return Array.from(s).sort();
  }, [jobs]);

  const filtered = useMemo(() => {
    return jobs.filter(({ job }) => {
      if (statusFilter !== 'all' && job.status !== statusFilter) return false;
      if (authorFilter !== 'all' && job.author !== authorFilter) return false;
      if (query.trim()) {
        const q = query.trim().toLowerCase();
        const hay = `${job.job_id} ${job.strategy} ${job.notes || ''} ${JSON.stringify(job.params_override || {})}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [jobs, statusFilter, authorFilter, query]);

  const active = overview?.active_job;
  const runnerOnline = Boolean(overview?.runner?.online);
  const stats = overview?.stats || {
    total: jobs.length,
    queued: jobs.filter((x) => x.job.status === 'queued').length,
    running: jobs.filter((x) => x.job.status === 'running').length,
    uploading: jobs.filter((x) => x.job.status === 'uploading').length,
    done: jobs.filter((x) => x.job.status === 'done').length,
    failed: jobs.filter((x) => x.job.status === 'failed').length,
  };
  const uploadingCount = stats.uploading ?? jobs.filter((x) => x.job.status === 'uploading').length;
  const activeInFlight = stats.running + uploadingCount;

  const activeLiveAgeMs = active?.live?.updated_at
    ? Date.now() - Date.parse(active.live.updated_at)
    : active?.job.updated_at
      ? Date.now() - Date.parse(active.job.updated_at)
      : 0;
  const activeStalled = Boolean(
    active && (!runnerOnline || (Number.isFinite(activeLiveAgeMs) && activeLiveAgeMs > 60_000)),
  );

  return (
    <div className="stack-v">
      {active && (
        <section
          className="live-banner"
          style={
            activeStalled
              ? { background: 'var(--warn-bg)', borderColor: '#fcd34d' }
              : undefined
          }
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <span className={`badge ${activeStalled ? 'badge-cancelled' : active.job.status === 'uploading' ? 'badge-uploading' : 'badge-running'}`}>
                <Activity size={12} />{' '}
                {activeStalled
                  ? active.job.status === 'uploading'
                    ? '上传停滞'
                    : '进度停滞'
                  : active.job.status === 'uploading'
                    ? '上传产物中'
                    : '实时回测中'}
              </span>
              <strong className="mono" style={{ fontSize: 14 }}>{active.job.job_id}</strong>
              <span className="text-muted" style={{ fontSize: 12 }}>
                {activeStalled ? (
                  <>
                    最后快照停在 <span className="mono">{active.live?.current_date || '—'}</span>（{!runnerOnline ? 'Mac mini 当前离线' : '逾 60 秒无新进度'}）
                  </>
                ) : active.job.status === 'uploading' ? (
                  <>回测计算已完成，正在上传图表产物至 R2</>
                ) : (
                  <>
                    当前模拟日 <span className="mono">{active.live?.current_date || '—'}</span> · {active.live?.days_done ?? 0}/{active.live?.total_days ?? 0} 交易日
                  </>
                )}
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              {active.live && (
                <span className="mono" style={{ fontSize: 13 }}>
                  收益 <strong className={active.live.strategy_ret_pct >= 0 ? 'text-pos' : 'text-neg'}>{fmtPct(active.live.strategy_ret_pct)}</strong>
                  {' · '}
                  回撤 <strong className="text-neg">{active.live.max_dd_pct.toFixed(2)}%</strong>
                </span>
              )}
              <button type="button" className="btn btn-primary btn-sm" onClick={() => onSelectJob(active.job.job_id)}>
                {active.job.status === 'uploading' ? '查看已传产物' : '查看实时动态'}
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => onCancelJob(active.job.job_id)}
                disabled={active.job.cancel_requested}
              >
                <Square size={11} /> 终止
              </button>
            </div>
          </div>
          {active.live && (
            <div className="progress-track">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, active.job.status === 'uploading' && !activeStalled ? 100 : active.live.progress_pct)}%`,
                  background: activeStalled ? 'var(--warn)' : undefined,
                }}
              />
            </div>
          )}
        </section>
      )}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">总任务数</div>
          <div className="kpi-value mono">{stats.total}</div>
          <div className="kpi-sub">GitHub + GUI 双向同步</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">执行中（含上传） / 排队</div>
          <div className="kpi-value mono" style={{ color: 'var(--brand)' }}>
            {activeInFlight} / {stats.queued}
          </div>
          <div className="kpi-sub">
            {uploadingCount > 0
              ? `运行 ${stats.running} · 上传产物 ${uploadingCount}`
              : 'Mac mini 独占顺序执行'}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">已完成回测</div>
          <div className="kpi-value mono text-pos">{stats.done}</div>
          <div className="kpi-sub">图表产物托管于 R2</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">最近失败</div>
          <div className={`kpi-value mono ${stats.failed > 0 ? 'text-neg' : ''}`}>{stats.failed}</div>
          <div className="kpi-sub">可点进详情排查 traceback</div>
        </div>
      </div>

      <section className="panel">
        <div className="panel-header">
          <h1 className="panel-title">回测任务队列</h1>
          <div className="toolbar">
            <div style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}>
              <Search size={14} style={{ position: 'absolute', left: 9, color: 'var(--text-muted)' }} />
              <input
                className="input"
                style={{ paddingLeft: 28, width: 210 }}
                placeholder="搜索 job_id / 策略 / 备注"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>

            <select className="select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="all">全部状态</option>
              <option value="running">运行中</option>
              <option value="uploading">上传产物中</option>
              <option value="queued">排队中</option>
              <option value="done">已完成</option>
              <option value="failed">失败</option>
              <option value="cancelled">已取消</option>
            </select>

            <select className="select" value={authorFilter} onChange={(e) => setAuthorFilter(e.target.value)}>
              <option value="all">全部发起方</option>
              {authors.map((a) => (
                <option key={a} value={a}>{a}</option>
              ))}
            </select>

            {selectedCompareIds.length >= 2 && (
              <button type="button" className="btn btn-primary btn-sm" onClick={onOpenCompare}>
                <GitCompare size={13} /> 对比所选 ({selectedCompareIds.length})
              </button>
            )}
          </div>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th style={{ width: 34 }} title="勾选 2~4 个已完成任务进行 A/B 对比">比</th>
                <th>任务 ID / 备注</th>
                <th>状态</th>
                <th>策略与区间</th>
                <th>发起方</th>
                <th className="num">总收益</th>
                <th className="num">超额</th>
                <th className="num">最大回撤</th>
                <th className="num">夏普 (rf=4%)</th>
                <th className="num">耗时</th>
                <th style={{ width: 136 }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={11} style={{ textAlign: 'center', padding: 36, color: 'var(--text-muted)' }}>
                    没有匹配的回测任务
                  </td>
                </tr>
              )}
              {filtered.map(({ job, run }) => {
                const isDone = job.status === 'done';
                const checked = selectedCompareIds.includes(job.job_id);
                const overrideKeys = Object.keys(job.params_override || {});
                const stratShort = job.strategy.split('/').pop() || job.strategy;
                const recDiff = run?.reconcile?.curve?.return_diff_pp;
                const reconcileFailed =
                  recDiff !== null && recDiff !== undefined && Number.isFinite(recDiff) && Math.abs(recDiff) > 1.0;
                return (
                  <tr key={job.job_id}>
                    <td>
                      <input
                        type="checkbox"
                        disabled={!isDone || (!checked && selectedCompareIds.length >= 4)}
                        checked={checked}
                        onChange={() => onToggleCompare(job.job_id)}
                        aria-label={`选择 ${job.job_id} 用于对比`}
                      />
                    </td>
                    <td>
                      <div
                        className="mono"
                        style={{ fontWeight: 600, color: 'var(--brand)', cursor: 'pointer' }}
                        onClick={() => onSelectJob(job.job_id)}
                      >
                        {job.job_id}
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>
                        {job.notes || '—'}
                        {overrideKeys.length > 0 && (
                          <span className="mono" style={{ marginLeft: 6, color: 'var(--warn)' }}>
                            [{overrideKeys.length} 项覆盖]
                          </span>
                        )}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 4 }}>
                        <span className={`badge badge-${job.status}`}>
                          {STATUS_LABEL[job.status] || job.status}
                        </span>
                        {reconcileFailed && (
                          <span className="badge badge-failed" title={`相对聚宽官方收益偏差 ${recDiff!.toFixed(2)} pp`}>
                            对账未过 ({recDiff! >= 0 ? '+' : ''}{recDiff!.toFixed(1)}pp)
                          </span>
                        )}
                      </div>
                    </td>
                    <td>
                      <div className="mono" style={{ fontSize: 12 }}>{stratShort}</div>
                      <div className="mono text-muted" style={{ fontSize: 11 }}>
                        {job.start_date} ~ {job.end_date}
                      </div>
                    </td>
                    <td>
                      <div>{job.author}</div>
                      <div className="text-muted" style={{ fontSize: 11 }}>
                        {job.source === 'gui' ? 'Web GUI' : 'GitHub'}
                      </div>
                    </td>
                    <td className={`num mono ${toneClass(run?.total_return_pct)}`} style={{ fontWeight: 600 }}>
                      {fmtPct(run?.total_return_pct)}
                    </td>
                    <td className={`num mono ${toneClass(run?.excess_return_pct)}`}>
                      {fmtPct(run?.excess_return_pct)}
                    </td>
                    <td className={`num mono ${run?.max_drawdown_pct != null ? 'text-neg' : 'text-muted'}`}>
                      {run?.max_drawdown_pct !== undefined && run?.max_drawdown_pct !== null
                        ? `${run.max_drawdown_pct.toFixed(2)}%`
                        : '—'}
                    </td>
                    <td className="num mono">
                      {run?.sharpe_rf04 !== undefined && run?.sharpe_rf04 !== null ? run.sharpe_rf04.toFixed(2) : '—'}
                    </td>
                    <td className="num mono text-muted">
                      {run?.elapsed_seconds ? `${run.elapsed_seconds.toFixed(0)}s` : '—'}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button type="button" className="btn btn-sm" onClick={() => onSelectJob(job.job_id)}>
                          {job.status === 'running' ? '实时' : '详情'}
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          title="复制配置新建对照任务"
                          onClick={() => onCloneJob(job)}
                        >
                          <Copy size={12} />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
