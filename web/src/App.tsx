import { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, GitCompare, LayoutList, Plus } from 'lucide-react';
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
import { CompareView } from './components/CompareView';
import { JobDetailView } from './components/JobDetailView';
import { JobsView, type JobFilterState } from './components/JobsView';
import { NewJobModal } from './components/NewJobModal';
import { TopBar, type PageView } from './components/TopBar';
import type { JobRecord, JobSpec, JobWithRun, OverviewResponse, StrategiesResponse } from './types';

const PAGE_SIZE = 50;

export function App() {
  const [view, setView] = useState<PageView>('jobs');
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [jobs, setJobs] = useState<JobWithRun[]>([]);
  const [totalJobs, setTotalJobs] = useState<number>(0);
  const [donePool, setDonePool] = useState<JobWithRun[]>([]);
  const [knownAuthors, setKnownAuthors] = useState<string[]>([]);
  const [filters, setFilters] = useState<JobFilterState>({
    status: 'all',
    author: 'all',
    q: '',
    page: 1,
  });

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [detailItem, setDetailItem] = useState<JobWithRun | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [strategiesData, setStrategiesData] = useState<StrategiesResponse>({ strategies: [], presets: [] });

  const [newModalOpen, setNewModalOpen] = useState(false);
  const [cloneSource, setCloneSource] = useState<JobRecord | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [demo] = useState(() => isDemoMode());
  const [apiError, setApiError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const offset = Math.max(0, (filters.page - 1) * PAGE_SIZE);
      const [ov, pageRes, doneRes] = await Promise.all([
        getOverview(),
        getJobsPage({
          status: filters.status !== 'all' ? filters.status : undefined,
          author: filters.author !== 'all' ? filters.author : undefined,
          q: filters.q.trim() || undefined,
          limit: PAGE_SIZE,
          offset,
        }),
        getJobs({ status: 'done', limit: 200, offset: 0 }),
      ]);
      setOverview(ov);
      setJobs(pageRes.items);
      setTotalJobs(pageRes.total);
      setDonePool(doneRes);
      setKnownAuthors((prev) => {
        const s = new Set(prev);
        ov.recent_jobs.forEach((x) => s.add(x.job.author));
        pageRes.items.forEach((x) => s.add(x.job.author));
        doneRes.forEach((x) => s.add(x.job.author));
        return Array.from(s).sort();
      });
      setApiError(null);
      setActiveJobId((prev) => prev || ov.active_job?.job.job_id || pageRes.items[0]?.job.job_id || null);
    } catch (err) {
      setApiError((err as Error).message || '请求后端 API 失败');
    }
  }, [filters]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    getStrategies()
      .then(setStrategiesData)
      .catch((err) => setApiError((prev) => prev || (err as Error).message || '读取策略列表失败'));
  }, []);

  // Background adaptive polling: 2.5s when a job is running, 15s when idle
  useEffect(() => {
    const hasRunning = Boolean(overview?.active_job);
    const intervalMs = hasRunning ? 2500 : 15000;
    const timer = window.setInterval(() => {
      refreshAll();
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [overview?.active_job, refreshAll]);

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
  }, [activeJobId, jobs]);

  const doneJobs = useMemo(() => {
    const byId = new Map<string, JobWithRun>();
    donePool.forEach((x) => byId.set(x.job.job_id, x));
    jobs.filter((x) => x.job.status === 'done').forEach((x) => byId.set(x.job.job_id, x));
    return Array.from(byId.values());
  }, [donePool, jobs]);

  function handleSelectJob(jobId: string) {
    setActiveJobId(jobId);
    setView('detail');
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
      await refreshAll();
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

  return (
    <div className="app-shell">
      <TopBar
        view={view}
        onChangeView={setView}
        runner={overview?.runner || null}
        compareCount={compareIds.length}
        syncing={syncing}
        onSync={handleSync}
        onNewJob={() => openNewModal(null)}
        demoMode={demo}
        apiError={apiError}
        onRetry={refreshAll}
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
            onToggleCompare={handleToggleCompare}
            onOpenCompare={() => setView('compare')}
            onSelectJob={handleSelectJob}
            onCloneJob={(j) => openNewModal(j)}
            onCancelJob={handleCancelJob}
          />
        )}

        {view === 'detail' && (
          <JobDetailView
            item={detailItem}
            runner={overview?.runner || null}
            onBack={() => setView('jobs')}
            onClone={(j) => openNewModal(j)}
            onCancel={handleCancelJob}
          />
        )}

        {view === 'compare' && (
          <CompareView
            allDoneJobs={doneJobs}
            selectedIds={compareIds}
            onChangeSelected={setCompareIds}
          />
        )}
      </main>

      <nav className="mobile-nav" aria-label="移动端导航">
        <button type="button" className={view === 'jobs' ? 'active' : ''} onClick={() => setView('jobs')}>
          <LayoutList size={18} />
          <span>队列</span>
        </button>
        <button type="button" className={view === 'detail' ? 'active' : ''} onClick={() => setView('detail')}>
          <Activity size={18} />
          <span>详情</span>
        </button>
        <button type="button" className={view === 'compare' ? 'active' : ''} onClick={() => setView('compare')}>
          <GitCompare size={18} />
          <span>对比</span>
        </button>
        <button type="button" onClick={() => openNewModal(null)}>
          <Plus size={18} />
          <span>新建</span>
        </button>
      </nav>

      <NewJobModal
        open={newModalOpen}
        onClose={() => setNewModalOpen(false)}
        strategiesData={strategiesData}
        cloneSource={cloneSource}
        onSubmit={handleCreateJob}
      />
    </div>
  );
}
