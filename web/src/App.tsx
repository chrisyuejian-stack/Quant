import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Activity, GitCompare, LayoutList, Plus, Radio, TrendingUp } from 'lucide-react';
import {
  cancelJob,
  createJob,
  getJobDetail,
  getJobs,
  getJobsPage,
  getOverview,
  getStrategies,
  isDemoMode,
  triggerSync,
} from './api/client';
import { JobsView, type JobFilterState } from './components/JobsView';
import { PwaInstallBanner, usePwaInstall } from './components/PwaInstallBanner';
import { TopBar, type PageView } from './components/TopBar';
import type { JobRecord, JobSpec, JobWithRun, OverviewResponse, StrategiesResponse } from './types';

const JobDetailView = lazy(() =>
  import('./components/JobDetailView').then((m) => ({ default: m.JobDetailView })),
);
const CompareView = lazy(() =>
  import('./components/CompareView').then((m) => ({ default: m.CompareView })),
);
const PaperView = lazy(() =>
  import('./components/PaperView').then((m) => ({ default: m.PaperView })),
);
const TodayMarketView = lazy(() =>
  import('./components/TodayMarketView').then((m) => ({ default: m.TodayMarketView })),
);
const NewJobModal = lazy(() =>
  import('./components/NewJobModal').then((m) => ({ default: m.NewJobModal })),
);
const CopilotDrawer = lazy(() =>
  import('./components/CopilotDrawer').then((m) => ({ default: m.CopilotDrawer })),
);

const PAGE_SIZE = 50;

export function App() {
  const [view, setView] = useState<PageView>(() => {
    if (typeof window === 'undefined') return 'jobs';
    const v = new URLSearchParams(window.location.search).get('view');
    return v === 'compare' || v === 'detail' || v === 'paper' || v === 'today' ? v : 'jobs';
  });
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [jobs, setJobs] = useState<JobWithRun[]>([]);
  const [totalJobs, setTotalJobs] = useState<number>(0);
  const [donePool, setDonePool] = useState<JobWithRun[]>([]);
  const [knownAuthors, setKnownAuthors] = useState<string[]>([]);
  const [filters, setFilters] = useState<JobFilterState>({
    track: 'all',
    status: 'all',
    author: 'all',
    q: '',
    page: 1,
  });

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [detailItem, setDetailItem] = useState<JobWithRun | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [strategiesData, setStrategiesData] = useState<StrategiesResponse>({ strategies: [], presets: [] });

  const [newModalOpen, setNewModalOpen] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return new URLSearchParams(window.location.search).get('action') === 'new';
  });
  const [copilotOpen, setCopilotOpen] = useState<boolean>(false);
  const [copilotMounted, setCopilotMounted] = useState<boolean>(false);
  const [activePortfolioId, setActivePortfolioId] = useState<string | null>(null);
  const [cloneSource, setCloneSource] = useState<JobRecord | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [demo] = useState(() => isDemoMode());
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    if (copilotOpen) setCopilotMounted(true);
  }, [copilotOpen]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCopilotOpen((o) => !o);
      } else if (e.key === 'Escape' && copilotOpen) {
        setCopilotOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [copilotOpen]);

  const pwa = usePwaInstall();
  const refreshInFlightRef = useRef(false);
  const lastDoneCountRef = useRef<number>(-1);

  const refreshDonePool = useCallback(async () => {
    try {
      const doneRes = await getJobs({ status: 'done', limit: 500, offset: 0 });
      setDonePool(doneRes);
      setKnownAuthors((prev) => {
        const s = new Set(prev);
        doneRes.forEach((x) => s.add(x.job.author));
        return Array.from(s).sort();
      });
    } catch {
      // Non-fatal background pool refresh
    }
  }, []);

  const refreshAll = useCallback(async (forceDonePool = false) => {
    if (refreshInFlightRef.current) return;
    refreshInFlightRef.current = true;
    try {
      const offset = Math.max(0, (filters.page - 1) * PAGE_SIZE);
      const [ov, pageRes] = await Promise.all([
        getOverview(),
        getJobsPage({
          track: filters.track !== 'all' ? filters.track : undefined,
          status: filters.status !== 'all' ? filters.status : undefined,
          author: filters.author !== 'all' ? filters.author : undefined,
          q: filters.q.trim() || undefined,
          limit: PAGE_SIZE,
          offset,
        }),
      ]);
      setOverview(ov);
      setJobs(pageRes.items);
      setTotalJobs(pageRes.total);
      setKnownAuthors((prev) => {
        const s = new Set(prev);
        ov.recent_jobs.forEach((x) => s.add(x.job.author));
        pageRes.items.forEach((x) => s.add(x.job.author));
        return Array.from(s).sort();
      });
      setApiError(null);
      setActiveJobId((prev) => prev || ov.active_job?.job.job_id || pageRes.items[0]?.job.job_id || null);

      const nextDoneCount = ov.stats?.done ?? 0;
      if (forceDonePool || lastDoneCountRef.current !== nextDoneCount) {
        lastDoneCountRef.current = nextDoneCount;
        void refreshDonePool();
      }
    } catch (err) {
      setApiError((err as Error).message || '请求后端 API 失败');
    } finally {
      refreshInFlightRef.current = false;
    }
  }, [filters, refreshDonePool]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    if (view === 'compare') {
      void refreshDonePool();
    }
  }, [view, refreshDonePool]);

  useEffect(() => {
    getStrategies()
      .then(setStrategiesData)
      .catch((err) => setApiError((prev) => prev || (err as Error).message || '读取策略列表失败'));
  }, []);

  // Non-overlapping visibility-aware adaptive polling: 3.5s when active/queued, 15s when idle
  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    const hasActivity = Boolean(overview?.active_job) || (overview?.stats?.queued ?? 0) > 0;
    const intervalMs = hasActivity ? 3500 : 15000;

    const schedule = () => {
      if (!alive) return;
      timer = window.setTimeout(async () => {
        if (!alive) return;
        if (typeof document === 'undefined' || !document.hidden) {
          await refreshAll();
        }
        schedule();
      }, intervalMs);
    };
    schedule();

    const onVisibility = () => {
      if (typeof document !== 'undefined' && !document.hidden) {
        void refreshAll();
      }
    };
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', onVisibility);
    }
    return () => {
      alive = false;
      if (timer !== undefined) window.clearTimeout(timer);
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', onVisibility);
      }
    };
  }, [overview?.active_job, overview?.stats?.queued, refreshAll]);

  const activeJobStamp = useMemo(() => {
    if (!activeJobId) return '';
    const match =
      jobs.find((x) => x.job.job_id === activeJobId) ||
      overview?.recent_jobs.find((x) => x.job.job_id === activeJobId) ||
      (overview?.active_job?.job.job_id === activeJobId ? overview.active_job : undefined);
    return match ? `${match.job.status}:${match.job.updated_at}:${match.run?.artifact_files?.length ?? 0}` : '';
  }, [activeJobId, jobs, overview]);

  useEffect(() => {
    if (!activeJobId) {
      setDetailItem(null);
      return;
    }
    let alive = true;
    getJobDetail(activeJobId)
      .then((res) => {
        if (alive) setDetailItem(res);
      })
      .catch((err) => {
        if (alive) setApiError((err as Error).message || '读取任务详情失败');
      });
    return () => {
      alive = false;
    };
  }, [activeJobId, activeJobStamp]);

  const doneJobs = useMemo(() => {
    const byId = new Map<string, JobWithRun>();
    donePool.forEach((x) => byId.set(x.job.job_id, x));
    jobs.filter((x) => x.job.status === 'done').forEach((x) => byId.set(x.job.job_id, x));
    return Array.from(byId.values());
  }, [donePool, jobs]);

  function handleChangeView(next: PageView) {
    setView(next);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function handleSelectJob(jobId: string) {
    setActiveJobId(jobId);
    setView('detail');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function handleToggleCompare(jobId: string) {
    setCompareIds((prev) =>
      prev.includes(jobId) ? prev.filter((x) => x !== jobId) : prev.length < 4 ? [...prev, jobId] : prev,
    );
  }

  async function handleSync() {
    setSyncing(true);
    try {
      await triggerSync();
      await refreshAll(true);
    } catch (err) {
      setApiError((err as Error).message || '手动同步失败');
    } finally {
      setSyncing(false);
    }
  }

  async function handleCreateJob(spec: Omit<JobSpec, 'job_id'> & { job_id?: string }) {
    const res = await createJob(spec);
    setFilters((prev) => ({ ...prev, page: 1 }));
    await refreshAll();
    setActiveJobId(res.job.job_id);
    setView('detail');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  async function handleCancelJob(jobId: string) {
    try {
      await cancelJob(jobId);
      await refreshAll();
    } catch (err) {
      setApiError((err as Error).message || '取消任务失败');
    }
  }

  function openNewModal(source: JobRecord | null = null) {
    setCloneSource(source);
    setNewModalOpen(true);
  }

  const hasActiveRun = Boolean(overview?.active_job);

  return (
    <div className="app-shell">
      <TopBar
        view={view}
        onChangeView={handleChangeView}
        runner={overview?.runner || null}
        compareCount={compareIds.length}
        syncing={syncing}
        onSync={handleSync}
        onNewJob={() => openNewModal(null)}
        onOpenCopilot={() => setCopilotOpen((o) => !o)}
        copilotOpen={copilotOpen}
        demoMode={demo}
        apiError={apiError}
        onRetry={refreshAll}
        canInstallPwa={pwa.canInstall}
        onInstallPwa={pwa.triggerInstall}
      />

      <PwaInstallBanner
        shouldShowBanner={pwa.shouldShowBanner}
        iosDevice={pwa.iosDevice}
        showIosGuide={pwa.showIosGuide}
        onCloseIosGuide={() => pwa.setShowIosGuide(false)}
        onInstall={pwa.triggerInstall}
        onDismiss={pwa.dismissBanner}
      />

      <main className="main-content">
        {view === 'jobs' && (
          <JobsView
            overview={overview}
            jobs={jobs}
            totalJobs={totalJobs}
            pageSize={PAGE_SIZE}
            filters={filters}
            authors={knownAuthors}
            onChangeFilters={setFilters}
            selectedCompareIds={compareIds}
            onClearCompare={() => setCompareIds([])}
            onToggleCompare={handleToggleCompare}
            onOpenCompare={() => handleChangeView('compare')}
            onSelectJob={handleSelectJob}
            onCloneJob={(j) => openNewModal(j)}
            onCancelJob={handleCancelJob}
          />
        )}

        {view === 'detail' && (
          <Suspense
            fallback={
              <div className="panel">
                <div className="panel-body text-muted mono" style={{ padding: 36, textAlign: 'center' }}>
                  LOADING // 正在按需加载图表模块...
                </div>
              </div>
            }
          >
            <JobDetailView
              item={detailItem}
              runner={overview?.runner || null}
              onBack={() => handleChangeView('jobs')}
              onClone={(j) => openNewModal(j)}
              onCancel={handleCancelJob}
            />
          </Suspense>
        )}

        {view === 'compare' && (
          <Suspense
            fallback={
              <div className="panel">
                <div className="panel-body text-muted mono" style={{ padding: 36, textAlign: 'center' }}>
                  LOADING // 正在按需加载对比图表模块...
                </div>
              </div>
            }
          >
            <CompareView
              allJobs={Array.from(
                new Map(
                  [...(overview?.recent_jobs || []), ...jobs, ...doneJobs].map((x) => [x.job.job_id, x]),
                ).values(),
              )}
              allDoneJobs={doneJobs}
              strategiesData={strategiesData}
              selectedIds={compareIds}
              onChangeSelected={setCompareIds}
              onSelectJob={handleSelectJob}
              onSweepCreated={refreshAll}
            />
          </Suspense>
        )}

        {view === 'paper' && (
          <Suspense
            fallback={
              <div className="panel">
                <div className="panel-body text-muted mono" style={{ padding: 36, textAlign: 'center' }}>
                  LOADING // 正在加载实时影子模拟盘看板...
                </div>
              </div>
            }
          >
            <PaperView
              runner={overview?.runner || null}
              strategiesData={strategiesData}
              onActivePortfolioChange={setActivePortfolioId}
            />
          </Suspense>
        )}

        {view === 'today' && (
          <Suspense
            fallback={
              <div className="panel">
                <div className="panel-body text-muted mono" style={{ padding: 36, textAlign: 'center' }}>
                  LOADING // 正在加载今日市场实时分时看板...
                </div>
              </div>
            }
          >
            <TodayMarketView
              onGoToPaper={() => handleChangeView('paper')}
              onActivePortfolioChange={setActivePortfolioId}
            />
          </Suspense>
        )}
      </main>

      <nav className="mobile-nav" aria-label="移动端底部主导航">
        <button
          id="mnav-jobs"
          type="button"
          className={view === 'jobs' ? 'active' : ''}
          onClick={() => handleChangeView('jobs')}
        >
          <span className="mnav-icon-wrap">
            <LayoutList size={18} />
          </span>
          <span>队列</span>
        </button>

        <button
          id="mnav-detail"
          type="button"
          className={view === 'detail' ? 'active' : ''}
          onClick={() => handleChangeView('detail')}
        >
          <span className="mnav-icon-wrap">
            <Activity size={18} />
            {hasActiveRun && <span className="mnav-dot-live" />}
          </span>
          <span>详情</span>
        </button>

        <button
          id="mnav-compare"
          type="button"
          className={view === 'compare' ? 'active' : ''}
          onClick={() => handleChangeView('compare')}
        >
          <span className="mnav-icon-wrap">
            <GitCompare size={18} />
            {compareIds.length > 0 && <span className="mnav-badge mono">{compareIds.length}</span>}
          </span>
          <span>对比</span>
        </button>

        <button
          id="mnav-paper"
          type="button"
          className={view === 'paper' ? 'active' : ''}
          onClick={() => handleChangeView('paper')}
        >
          <span className="mnav-icon-wrap">
            <Radio size={18} />
          </span>
          <span>模拟盘</span>
        </button>

        <button
          id="mnav-today"
          type="button"
          className={view === 'today' ? 'active' : ''}
          onClick={() => handleChangeView('today')}
        >
          <span className="mnav-icon-wrap">
            <TrendingUp size={18} />
          </span>
          <span>今日</span>
        </button>

        <button
          id="mnav-new"
          type="button"
          className="mnav-action-new"
          onClick={() => openNewModal(null)}
        >
          <span className="mnav-new-pill">
            <Plus size={17} />
          </span>
          <span>新建</span>
        </button>
      </nav>

      {newModalOpen && (
        <Suspense fallback={null}>
          <NewJobModal
            open={newModalOpen}
            onClose={() => setNewModalOpen(false)}
            strategiesData={strategiesData}
            cloneSource={cloneSource}
            onSubmit={handleCreateJob}
          />
        </Suspense>
      )}

      {copilotMounted && (
        <Suspense fallback={null}>
          <CopilotDrawer
            open={copilotOpen}
            onClose={() => setCopilotOpen(false)}
            pageContext={{
              view,
              portfolio_id: activePortfolioId,
              job_id: activeJobId,
              compare_ids: compareIds,
            }}
            demoMode={demo}
            onNavigateView={(nextView) => {
              handleChangeView(nextView);
              if (window.innerWidth <= 767) setCopilotOpen(false);
            }}
            onSelectJob={(jid) => {
              handleSelectJob(jid);
              if (window.innerWidth <= 767) setCopilotOpen(false);
            }}
            onDispatched={() => {
              void refreshAll(true);
            }}
          />
        </Suspense>
      )}
    </div>
  );
}
