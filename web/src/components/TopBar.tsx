import { Activity, GitCompare, LayoutList, Plus, RefreshCw, Server } from 'lucide-react';
import type { RunnerStatus } from '../types';

export type PageView = 'jobs' | 'detail' | 'compare';

interface TopBarProps {
  view: PageView;
  onChangeView: (v: PageView) => void;
  runner: RunnerStatus | null;
  compareCount: number;
  syncing: boolean;
  onSync: () => void;
  onNewJob: () => void;
  demoMode: boolean;
}

export function TopBar({
  view,
  onChangeView,
  runner,
  compareCount,
  syncing,
  onSync,
  onNewJob,
  demoMode,
}: TopBarProps) {
  const dotClass = !runner || !runner.online ? 'offline' : runner.status === 'running' ? 'running' : 'online';
  const runnerLabel = !runner || !runner.online
    ? 'Mac mini 离线'
    : runner.status === 'running'
      ? `回测运行中 · ${runner.hostname || 'Mac mini'}`
      : `Mac mini 空闲在线`;

  return (
    <header className="topbar">
      {demoMode && (
        <div className="demo-banner">
          演示模式（Cloudflare Worker 尚未部署或本地离线预览）· 当前展示真实 Adaptive Satellite V2.19 回测数据与模拟实时流；Worker 上线后自动无缝切换真实数据。
        </div>
      )}
      <div className="topbar-inner">
        <div className="brand" onClick={() => onChangeView('jobs')}>
          <div className="brand-mark">Q</div>
          <div>
            <div className="brand-title">Quant Lab</div>
            <div className="brand-sub mono">quant.chrisyuejian.app · Mac mini 本地算力</div>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="主导航">
          <button
            type="button"
            className={`nav-tab ${view === 'jobs' ? 'active' : ''}`}
            onClick={() => onChangeView('jobs')}
          >
            <LayoutList size={15} />
            任务队列
          </button>
          <button
            type="button"
            className={`nav-tab ${view === 'detail' ? 'active' : ''}`}
            onClick={() => onChangeView('detail')}
          >
            <Activity size={15} />
            实时与详情
          </button>
          <button
            type="button"
            className={`nav-tab ${view === 'compare' ? 'active' : ''}`}
            onClick={() => onChangeView('compare')}
          >
            <GitCompare size={15} />
            A/B 对比{compareCount > 0 ? ` (${compareCount})` : ''}
          </button>
        </nav>

        <div className="topbar-right">
          <div className="runner-pill" title={runner?.last_seen_at ? `上次心跳: ${runner.last_seen_at}` : '暂无心跳'}>
            <span className={`dot ${dotClass}`} />
            <Server size={13} />
            <span>{runnerLabel}</span>
          </div>

          <button type="button" className="btn btn-sm" onClick={onSync} disabled={syncing} title="同步 GitHub 任务与结果">
            <RefreshCw size={13} className={syncing ? 'spin' : ''} />
            同步
          </button>

          <button type="button" className="btn btn-primary btn-sm" onClick={onNewJob}>
            <Plus size={14} />
            新建回测
          </button>
        </div>
      </div>
    </header>
  );
}
