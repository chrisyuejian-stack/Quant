import { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, GitCompare, LayoutList, Plus } from 'lucide-react';
import {
  cancelJob,
  createJob,
  getJobDetail,
  getJobs,
  getOverview,
  getStrategies,
  isDemoMode,
  triggerSync,
} from './api/client';
import { CompareView } from './components/CompareView';
import { JobDetailView } from './components/JobDetailView';
import { JobsView } from './components/JobsView';
import { NewJobModal } from './components/NewJobModal';
import { TopBar, type PageView } from './components/TopBar';
import type { JobRecord, JobSpec, JobWithRun, OverviewResponse, StrategiesResponse } from './types';

export function App() {
  const [view, setView] = useState<PageView>('jobs');
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [jobs, setJobs] = useState<JobWithRun[]>([]);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [detailItem, setDetailItem] = useState<JobWithRun | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [strategiesData, setStrategiesData] = useState<StrategiesResponse>({ strategies: [], presets: [] });

  const [newModalOpen, setNewModalOpen] = useState(false);
  const [cloneSource, setCloneSource] = useState<JobRecord | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [demo, setDemo] = useState(false);

  const refreshAll = useCallback(async () => {
    const [ov, list] = await Promise.all([getOverview(), getJobs()]);
    setOverview(ov);
    setJobs(list);
    setDemo(isDemoMode());
    if (!activeJobId && list.length > 0) {
      setActiveJobId(ov.active_job?.job.job_id || list[0].job.job_id);
    }
  }, [activeJobId]);

  useEffect(() => {
    refreshAll();
    getStrategies().then(setStrategiesData);
  }, [refreshAll]);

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
    getJobDetail(activeJobId).then((res) => {
      if (alive) setDetailItem(res);
    });
    return () => {
      alive = false;
    };
  }, [activeJobId, jobs]);

  const doneJobs = useMemo(() => jobs.filter((x) => x.job.status === 'done'), [jobs]);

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
    } finally {
      setSyncing(false);
    }
  }

  async function handleCreateJob(spec: Omit<JobSpec, 'job_id'> & { job_id?: string }) {
    const res = await createJob(spec);
    await refreshAll();
    setActiveJobId(res.job.job_id);
    setView('detail');
  }

  async function handleCancelJob(jobId: string) {
    await cancelJob(jobId);
    await refreshAll();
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
      />

      <main className="main-content">
        {view === 'jobs' && (
          <JobsView
            overview={overview}
            jobs={jobs}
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
