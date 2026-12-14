import { useEffect, useState } from 'react';
import { Activity, ChevronLeft, ChevronRight, Clock, Copy, GitCompare, Search, Square, X } from 'lucide-react';
import type { JobRecord, JobWithRun, OverviewResponse } from '../types';
import { compactJobId, inferTrackInfo } from '../utils/chartTheme';
import { evaluateFactorOverlay, evaluateReconcile } from '../utils/reconcileStatus';
import {
  formatLocalFull,
  formatLocalShort,
  formatLocalTimeOnly,
  formatRelativeAge,
  getEffectiveAssignIso,
} from '../utils/timeFormat';

export interface JobFilterState {
  track: 'all' | 'live_core' | 'track1' | 'track2' | 'factory' | 'vault';
  status: string;
  author: string;
  q: string;
  page: number;
}

interface JobsViewProps {
  overview: OverviewResponse | null;
  jobs: JobWithRun[];
  totalJobs: number;
  pageSize: number;
  filters: JobFilterState;
  authors: string[];
  onChangeFilters: (next: JobFilterState) => void;
  selectedCompareIds: string[];
  onClearCompare?: () => void;
  onToggleCompare: (jobId: string) => void;
  onOpenCompare: () => void;
  onSelectJob: (jobId: string) => void;
  onCloneJob: (job: JobRecord) => void;
  onCancelJob: (jobId: string) => void;
}

const STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  running: '运行中',
  uploading: '上传中',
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
  return v >= 0 ? 'text-up' : 'text-down';
}

export function JobsView({
  overview,
  jobs,
  totalJobs,
  pageSize,
  filters,
  authors,
  onChangeFilters,
  selectedCompareIds,
  onClearCompare,
  onToggleCompare,
  onOpenCompare,
  onSelectJob,
  onCloneJob,
  onCancelJob,
}: JobsViewProps) {
  const [searchDraft, setSearchDraft] = useState(filters.q);

  useEffect(() => {
    setSearchDraft(filters.q);
  }, [filters.q]);

  // Debounce search query before hitting server-side /api/jobs
  useEffect(() => {
    if (searchDraft === filters.q) return;
    const timer = window.setTimeout(() => {
      onChangeFilters({ ...filters, q: searchDraft, page: 1 });
    }, 260);
    return () => window.clearTimeout(timer);
  }, [searchDraft, filters, onChangeFilters]);

  const active = overview?.active_job;
  const runnerOnline = Boolean(overview?.runner?.online);
  const stats = overview?.stats || {
    total: totalJobs,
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

  const totalPages = Math.max(1, Math.ceil(totalJobs / pageSize));
  const rangeStart = totalJobs === 0 ? 0 : (filters.page - 1) * pageSize + 1;
  const rangeEnd = totalJobs === 0 ? 0 : Math.min(totalJobs, (filters.page - 1) * pageSize + jobs.length);

  return (
    <div className={`stack-v${selectedCompareIds.length > 0 ? ' has-compare-fab' : ''}`}>
      {active && (
        <section className={`live-banner ${activeStalled ? 'stalled' : ''}`}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <span className={`badge ${activeStalled ? 'badge-cancelled' : active.job.status === 'uploading' ? 'badge-uploading' : 'badge-running'}`}>
                <Activity size={12} />{' '}
                {activeStalled
                  ? active.job.status === 'uploading'
                    ? 'STALLED // 上传停滞'
                    : 'STALLED // 进度停滞'
                  : active.job.status === 'uploading'
                    ? 'UPLOADING // R2'
                    : 'LIVE // 实时回测'}
              </span>
              <strong className="mono" style={{ fontSize: 13.5 }}>{compactJobId(active.job.job_id).shortLabel}</strong>
              <span className="text-muted" style={{ fontSize: 12 }}>
                {activeStalled ? (
                  <>
                    停在 <span className="mono">{active.live?.current_date || '—'}</span>（{!runnerOnline ? 'Mac 离线' : '逾 60s 无更新'}）
                  </>
                ) : active.job.status === 'uploading' ? (
                  <>计算完成，正在上传图表至 R2</>
                ) : (
                  <>
                    模拟日 <span className="mono">{active.live?.current_date || '—'}</span> · {active.live?.days_done ?? 0}/{active.live?.total_days ?? 0} 天
                  </>
                )}
              </span>
            </div>
            <div className="live-banner-actions">
              {active.live && (
                <span className="mono" style={{ fontSize: 12.5 }}>
                  收益 <strong className={toneClass(active.live.strategy_ret_pct)}>{fmtPct(active.live.strategy_ret_pct)}</strong>
                  {' · '}
                  回撤 <strong className="text-down">{active.live.max_dd_pct.toFixed(2)}%</strong>
                </span>
              )}
              <button type="button" className="btn btn-primary btn-sm" onClick={() => onSelectJob(active.job.job_id)}>
                {active.job.status === 'uploading' ? '看已传图表' : '实时详情'}
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => onCancelJob(active.job.job_id)}
                disabled={active.job.cancel_requested}
              >
                <Square size={11} /> {active.job.cancel_requested ? '取消中' : '终止'}
              </button>
            </div>
          </div>
          {active.live && !activeStalled && (
            <div className="progress-track">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, active.job.status === 'uploading' ? 100 : active.live.progress_pct)}%`,
                }}
              />
            </div>
          )}
        </section>
      )}

      <div className="kpi-grid kpi-grid-overview">
        <div className="kpi-card">
          <div className="kpi-label">JOBS // 总任务</div>
          <div className="kpi-value mono">{stats.total}</div>
          <div className="kpi-sub">GitHub + D1 同步</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">EXEC // 运行·排队</div>
          <div className="kpi-value mono text-brand">
            {activeInFlight} / {stats.queued}
          </div>
          <div className="kpi-sub">
            {uploadingCount > 0
              ? `运行 ${stats.running} · 上传 ${uploadingCount}`
              : !runnerOnline && stats.queued > 0
                ? 'Mac 离线等待上线'
                : 'Mac mini 顺序执行'}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">DONE // 已完成</div>
          <div className="kpi-value mono text-ok">{stats.done}</div>
          <div className="kpi-sub">产物托管于 R2</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">FAIL // 失败数</div>
          <div className={`kpi-value mono ${stats.failed > 0 ? 'text-err' : ''}`}>{stats.failed}</div>
          <div className="kpi-sub">点进详情查日志</div>
        </div>
      </div>

      <div className="workspace-bar-scroll">
        <div className="track-workspace-bar" role="tablist" aria-label="双主线工作区切换">
          {(
            [
              ['all', '全部'],
              ['live_core', '⭐ 实盘基准'],
              ['vault', '🔒 2026盲测'],
              ['factory', '🏭 Factory'],
              ['track1', 'T1 主线'],
              ['track2', 'T2 研究'],
            ] as const
          ).map(([tk, label]) => (
            <button
              key={tk}
              type="button"
              role="tab"
              aria-selected={filters.track === tk}
              className={`track-pill ${filters.track === tk ? 'active' : ''}`}
              onClick={() => onChangeFilters({ ...filters, track: tk, page: 1 })}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <section className="panel">
        <div className="panel-header queue-panel-header">
          <h1 className="panel-title">
            <span className="panel-tag">QUEUE</span>
            {filters.track === 'live_core'
              ? '实盘主线、冻结基准与盲测终审队列'
              : filters.track === 'vault'
                ? '2026 封存盲测箱终审队列'
                : filters.track === 'factory'
                  ? 'Quant Research Factory 自动化波次队列'
                  : filters.track === 'track1'
                    ? 'Track 1 · 实盘主策略演进队列'
                    : filters.track === 'track2'
                      ? 'Track 2 · 新想法研究队列'
                      : '研究与回测任务队列'}
          </h1>
          <div className="queue-filter-bar">
            <div className="queue-search-wrap">
              <Search size={14} className="queue-search-icon" />
              <input
                id="queue-search-input"
                className="input queue-search-input"
                placeholder="搜索任务 ID / 策略 / 备注"
                value={searchDraft}
                onChange={(e) => setSearchDraft(e.target.value)}
              />
              {searchDraft && (
                <button
                  type="button"
                  className="queue-search-clear"
                  onClick={() => {
                    setSearchDraft('');
                    onChangeFilters({ ...filters, q: '', page: 1 });
                  }}
                  aria-label="清空搜索"
                >
                  <X size={14} />
                </button>
              )}
            </div>

            <div className="queue-select-pair">
              <select
                id="queue-status-filter"
                className="select"
                value={filters.status}
                onChange={(e) => onChangeFilters({ ...filters, status: e.target.value, page: 1 })}
              >
                <option value="all">全部状态</option>
                <option value="running">运行中</option>
                <option value="uploading">上传产物中</option>
                <option value="queued">排队中</option>
                <option value="done">已完成</option>
                <option value="failed">失败</option>
                <option value="cancelled">已取消</option>
              </select>

              <select
                id="queue-author-filter"
                className="select"
                value={filters.author}
                onChange={(e) => onChangeFilters({ ...filters, author: e.target.value, page: 1 })}
              >
                <option value="all">全部发起方</option>
                {authors.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </select>
            </div>

            {selectedCompareIds.length >= 2 && (
              <button
                type="button"
                className="btn btn-primary btn-sm hide-mobile-flex"
                onClick={onOpenCompare}
              >
                <GitCompare size={13} /> 对比所选 ({selectedCompareIds.length})
              </button>
            )}
          </div>
        </div>

        {/* Desktop Table (> 1024px) */}
        <div className="table-wrap desktop-table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th style={{ width: 34 }} title="勾选 2~4 个已完成任务进行 A/B 对比">比</th>
                <th>任务 ID / 备注</th>
                <th>状态</th>
                <th>策略与区间</th>
                <th>派发时间</th>
                <th>发起方</th>
                <th className="num">总收益</th>
                <th className="num">超额</th>
                <th className="num">最大回撤</th>
                <th className="num">夏普</th>
                <th style={{ width: 156 }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {jobs.length === 0 && (
                <tr>
                  <td colSpan={11} style={{ textAlign: 'center', padding: 36, color: 'var(--text-muted)' }}>
                    没有匹配的回测任务
                  </td>
                </tr>
              )}
              {jobs.map(({ job, run }) => {
                const isDone = job.status === 'done';
                const canCancel = job.status === 'queued' || job.status === 'running' || job.status === 'uploading';
                const checked = selectedCompareIds.includes(job.job_id);
                const overrideKeys = Object.keys(job.params_override || {});
                const stratShort = job.strategy.split('/').pop() || job.strategy;
                const recEval = evaluateReconcile(run?.reconcile);
                const factorEval = evaluateFactorOverlay(run?.factor_overlay);
                const queuedAgeMs = Date.now() - Date.parse(job.created_at);
                const showOfflineWait =
                  job.status === 'queued' &&
                  !job.cancel_requested &&
                  (!runnerOnline || (Number.isFinite(queuedAgeMs) && queuedAgeMs > 5 * 60_000));
                const assignIso = getEffectiveAssignIso(job, run);
                const assignShort = formatLocalShort(assignIso);
                const assignAge = formatRelativeAge(assignIso);
                const assignTip = [
                  `派发 (Assign): ${formatLocalFull(assignIso)}`,
                  run?.started_at ? `开始执行: ${formatLocalFull(run.started_at)}` : null,
                  run?.finished_at ? `完成时间: ${formatLocalFull(run.finished_at)}` : null,
                ]
                  .filter(Boolean)
                  .join('\n');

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
                    <td style={{ maxWidth: 320 }}>
                      <div
                        className="mono"
                        style={{
                          fontWeight: 600,
                          color: 'var(--brand-bright)',
                          cursor: 'pointer',
                          overflowWrap: 'anywhere',
                        }}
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
                        {job.cancel_requested && canCancel ? (
                          <span className="badge badge-cancelled">取消中</span>
                        ) : (
                          <span className={`badge badge-${job.status}`}>
                            {STATUS_LABEL[job.status] || job.status}
                          </span>
                        )}
                        {showOfflineWait && (
                          <span className="badge badge-cancelled" title="Mac mini 当前离线或排队已超过 5 分钟">
                            执行器离线 / 排队等待
                          </span>
                        )}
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
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
                        <span
                          className={`badge ${inferTrackInfo(job.strategy).track === 'track2' ? 'badge-uploading' : 'badge-queued'}`}
                        >
                          {inferTrackInfo(job.strategy).shortBadge}
                        </span>
                        <span className="mono" style={{ fontSize: 12 }}>{stratShort}</span>
                      </div>
                      <div className="mono text-muted" style={{ fontSize: 11, marginTop: 2 }}>
                        {job.start_date} ~ {job.end_date}
                      </div>
                    </td>
                    <td title={assignTip} style={{ whiteSpace: 'nowrap' }}>
                      <div className="mono" style={{ fontSize: 12, color: 'var(--text-primary)' }}>
                        派发 {assignShort}
                      </div>
                      <div className="mono text-muted" style={{ fontSize: 11, marginTop: 2 }}>
                        {run?.started_at ? `开跑 ${formatLocalTimeOnly(run.started_at).slice(0, 5)}` : assignAge || '—'}
                        {run?.elapsed_seconds ? ` · ${run.elapsed_seconds.toFixed(0)}s` : ''}
                      </div>
                    </td>
                    <td>
                      <div>{job.author}</div>
                      <div className="text-muted" style={{ fontSize: 11 }}>
                        {job.source === 'gui' ? 'Web GUI' : 'GitHub'}
                      </div>
                    </td>
                    <td className={`num mono ${toneClass(run?.total_return_pct)}`} style={{ fontWeight: 600, whiteSpace: 'nowrap' }}>
                      {fmtPct(run?.total_return_pct)}
                    </td>
                    <td className={`num mono ${toneClass(run?.excess_return_pct)}`} style={{ whiteSpace: 'nowrap' }}>
                      {fmtPct(run?.excess_return_pct)}
                    </td>
                    <td className={`num mono ${run?.max_drawdown_pct != null ? 'text-down' : 'text-muted'}`} style={{ whiteSpace: 'nowrap' }}>
                      {run?.max_drawdown_pct !== undefined && run?.max_drawdown_pct !== null
                        ? `${run.max_drawdown_pct.toFixed(2)}%`
                        : '—'}
                    </td>
                    <td className="num mono" style={{ whiteSpace: 'nowrap' }}>
                      {run?.sharpe_rf04 !== undefined && run?.sharpe_rf04 !== null ? run.sharpe_rf04.toFixed(2) : '—'}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button type="button" className="btn btn-sm" onClick={() => onSelectJob(job.job_id)}>
                          {job.status === 'running' ? '实时' : '详情'}
                        </button>
                        {canCancel && (
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            disabled={job.cancel_requested}
                            title="取消此任务（同步写入 D1 与 GitHub spec.json）"
                            onClick={() => onCancelJob(job.job_id)}
                          >
                            {job.cancel_requested ? '取消中' : '取消'}
                          </button>
                        )}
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

        {/* Mobile & iPad Card Deck (<= 1024px: 1-col on phone, 2-col grid on iPad) */}
        <div className="mobile-job-cards">
          {jobs.length === 0 && (
            <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-muted)', gridColumn: '1 / -1' }}>
              没有匹配的回测任务
            </div>
          )}
          {jobs.map(({ job, run }) => {
            const isDone = job.status === 'done';
            const canCancel = job.status === 'queued' || job.status === 'running' || job.status === 'uploading';
            const checked = selectedCompareIds.includes(job.job_id);
            const stratShort = job.strategy.split('/').pop() || job.strategy;
            const overrideKeys = Object.keys(job.params_override || {});
            const idParts = compactJobId(job.job_id);
            const recEval = evaluateReconcile(run?.reconcile);
            const factorEval = evaluateFactorOverlay(run?.factor_overlay);
            const tkInfo = inferTrackInfo(job.strategy);
            const queuedAgeMs = Date.now() - Date.parse(job.created_at);
            const showOfflineWait =
              job.status === 'queued' &&
              !job.cancel_requested &&
              (!runnerOnline || (Number.isFinite(queuedAgeMs) && queuedAgeMs > 5 * 60_000));
            const assignIso = getEffectiveAssignIso(job, run);
            const assignShort = formatLocalShort(assignIso);
            const assignAge = formatRelativeAge(assignIso);

            return (
              <article key={job.job_id} className={`mobile-job-card ${checked ? 'is-selected' : ''}`}>
                <div className="mobile-card-header" onClick={() => onSelectJob(job.job_id)}>
                  <div className="mobile-card-title-line">
                    <span className="mono mobile-card-slug" title={job.job_id}>
                      {idParts.slugPart}
                    </span>
                    <span className="mono assign-time-chip" title={`派发: ${formatLocalFull(assignIso)}`}>
                      <Clock size={11} />
                      派发 {assignShort}
                    </span>
                  </div>
                  <div className="mobile-card-badges">
                    <span className={`badge ${tkInfo.track === 'track2' ? 'badge-uploading' : 'badge-queued'}`}>
                      {tkInfo.track === 'track2' ? `T2·${tkInfo.ideaGroup || 'lab'}` : 'T1·实盘'}
                    </span>
                    {job.cancel_requested && canCancel ? (
                      <span className="badge badge-cancelled">取消中</span>
                    ) : (
                      <span className={`badge badge-${job.status}`}>{STATUS_LABEL[job.status] || job.status}</span>
                    )}
                    {recEval.tier !== 'none' && (
                      <span className={`badge ${recEval.badgeClass}`}>
                        {recEval.failed ? '对账未过' : recEval.tier === 'strict_pass' ? '对账通过' : '净值收敛'}
                      </span>
                    )}
                    {factorEval.show && (
                      <span className={`badge ${factorEval.badgeClass}`}>{factorEval.shortLabel}</span>
                    )}
                    {assignAge && (
                      <span className="mono text-muted" style={{ fontSize: 11, marginLeft: 'auto' }}>
                        {assignAge}
                      </span>
                    )}
                  </div>
                </div>

                {showOfflineWait && (
                  <div className="alert-box alert-warn" style={{ padding: '6px 10px', fontSize: 11.5 }}>
                    执行器离线 / 排队等待 Mac mini 上线
                  </div>
                )}

                {job.notes && (
                  <div className="mobile-card-notes">
                    {job.notes}
                    {overrideKeys.length > 0 && (
                      <span className="mono text-warn" style={{ marginLeft: 6 }}>
                        [{overrideKeys.length}项参数覆盖]
                      </span>
                    )}
                  </div>
                )}

                <div className="mobile-card-metrics" onClick={() => onSelectJob(job.job_id)}>
                  <div>
                    <div className="kpi-label">总收益</div>
                    <div className={`mono mobile-metric-val ${toneClass(run?.total_return_pct)}`}>
                      {fmtPct(run?.total_return_pct)}
                    </div>
                  </div>
                  <div>
                    <div className="kpi-label">超额收益</div>
                    <div className={`mono mobile-metric-val ${toneClass(run?.excess_return_pct)}`}>
                      {fmtPct(run?.excess_return_pct)}
                    </div>
                  </div>
                  <div>
                    <div className="kpi-label">最大回撤</div>
                    <div className={`mono mobile-metric-val ${run?.max_drawdown_pct != null ? 'text-down' : 'text-muted'}`}>
                      {run?.max_drawdown_pct != null ? `${run.max_drawdown_pct.toFixed(2)}%` : '—'}
                    </div>
                  </div>
                </div>

                <div className="mobile-card-meta mono">
                  <span className="mobile-card-strat">{stratShort}</span>
                  <span>{job.start_date.slice(2)} ~ {job.end_date.slice(2)}</span>
                  <span>
                    {job.author}
                    {run?.elapsed_seconds ? ` · ${run.elapsed_seconds.toFixed(0)}s` : ''}
                  </span>
                </div>

                <div className="mobile-card-actions">
                  <button type="button" className="btn btn-primary" onClick={() => onSelectJob(job.job_id)}>
                    {job.status === 'running' ? '实时监控' : '查看详情'}
                  </button>
                  {canCancel && (
                    <button
                      type="button"
                      className="btn btn-danger"
                      disabled={job.cancel_requested}
                      onClick={() => onCancelJob(job.job_id)}
                    >
                      {job.cancel_requested ? '取消中' : '终止任务'}
                    </button>
                  )}
                  {isDone && (
                    <button
                      type="button"
                      className={`btn ${checked ? 'btn-selected-outline' : ''}`}
                      disabled={!checked && selectedCompareIds.length >= 4}
                      onClick={() => onToggleCompare(job.job_id)}
                    >
                      {checked ? '✓ 已选对比' : '加入对比'}
                    </button>
                  )}
                  <button type="button" className="btn" onClick={() => onCloneJob(job)}>
                    复制对照
                  </button>
                </div>
              </article>
            );
          })}
        </div>

        {/* Pagination Footer */}
        <div className="pagination-footer">
          <span className="mono">
            显示 {rangeStart}–{rangeEnd} / 共 {totalJobs} 条
          </span>
          <div className="pagination-btns">
            <button
              type="button"
              className="btn btn-sm"
              disabled={filters.page <= 1}
              onClick={() => onChangeFilters({ ...filters, page: Math.max(1, filters.page - 1) })}
            >
              <ChevronLeft size={14} /> 上一页
            </button>
            <span className="mono">
              {filters.page} / {totalPages}
            </span>
            <button
              type="button"
              className="btn btn-sm"
              disabled={filters.page >= totalPages}
              onClick={() => onChangeFilters({ ...filters, page: Math.min(totalPages, filters.page + 1) })}
            >
              下一页 <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </section>

      {/* Mobile Floating Compare Action Bar when >=1 job is checked */}
      {selectedCompareIds.length > 0 && (
        <div className="mobile-compare-fab" role="region" aria-label="已选对比任务快捷栏">
          <span className="mono" style={{ fontSize: 12.5 }}>
            已选 <strong className="text-brand">{selectedCompareIds.length}</strong> / 4 项
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {onClearCompare && (
              <button type="button" className="btn btn-sm" onClick={onClearCompare}>
                清空
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={selectedCompareIds.length < 2}
              onClick={onOpenCompare}
            >
              <GitCompare size={14} />
              {selectedCompareIds.length < 2 ? '再选 1 项对比' : '开始 A/B 对比'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
