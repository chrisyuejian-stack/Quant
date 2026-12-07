import { Activity, AlertTriangle, GitCompare, LayoutList, Plus, RefreshCw, Terminal } from 'lucide-react';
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
  apiError?: string | null;
  onRetry?: () => void;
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
  apiError,
  onRetry,
}: TopBarProps) {
  const dotClass = !runner || !runner.online ? 'offline' : runner.status === 'running' ? 'running' : 'online';
  const shaSuffix = runner?.code_sha ? ` · #${runner.code_sha.slice(0, 7)}` : '';
  const runnerLabel =
    !runner || !runner.online
      ? 'MAC-MINI // OFFLINE'
      : runner.status === 'running'
        ? `MAC-MINI // EXEC${shaSuffix}`
        : `MAC-MINI // ONLINE${shaSuffix}`;

  return (
    <header className="topbar">
      {apiError && (
        <div className="error-banner" role="alert">
          <AlertTriangle size={14} style={{ flexShrink: 0 }} />
          <span>后端接口请求异常：{apiError}（已保留上次有效数据，绝不回退演示假数据）</span>
          {onRetry && (
            <button type="button" className="btn btn-sm" onClick={onRetry} style={{ padding: '2px 8px' }}>
              立即重试
            </button>
          )}
        </div>
      )}
      {demoMode && (
        <div className="demo-banner">
          显式演示夹具模式（URL 含 <span className="mono">?demo=1</span>）· 当前展示静态样例（85.74% 为聚宽历史参考，非本地引擎实测结果）。移除 <span className="mono">?demo=1</span> 返回真实数据。
        </div>
      )}
      <div className="topbar-inner">
        <div className="brand" onClick={() => onChangeView('jobs')}>
          <div className="brand-mark">Q//LAB</div>
          <div>
            <div className="brand-title">QUANT.CONSOLE</div>
            <div className="brand-sub mono">quant.chrisyuejian.app · NODE://MAC-MINI</div>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="主导航">
          <button
            id="nav-jobs"
            type="button"
            className={`nav-tab ${view === 'jobs' ? 'active' : ''}`}
            onClick={() => onChangeView('jobs')}
          >
            <LayoutList size={14} />
            任务队列
          </button>
          <button
            id="nav-detail"
            type="button"
            className={`nav-tab ${view === 'detail' ? 'active' : ''}`}
            onClick={() => onChangeView('detail')}
          >
            <Activity size={14} />
            实时与详情
          </button>
          <button
            id="nav-compare"
            type="button"
            className={`nav-tab ${view === 'compare' ? 'active' : ''}`}
            onClick={() => onChangeView('compare')}
          >
            <GitCompare size={14} />
            A/B 对比{compareCount > 0 ? ` (${compareCount})` : ''}
          </button>
        </nav>

        <div className="topbar-right">
          <div
            className="runner-pill"
            title={
              runner?.last_seen_at
                ? `主机: ${runner.hostname || 'Mac mini'} · 上次心跳: ${runner.last_seen_at}`
                : '暂无心跳'
            }
          >
            <span className={`dot ${dotClass}`} />
            <Terminal size={12} />
            <span>{runnerLabel}</span>
          </div>

          <button
            id="btn-sync-github"
            type="button"
            className="btn btn-sm"
            onClick={onSync}
            disabled={syncing}
            title="同步 GitHub 任务与结果"
          >
            <RefreshCw size={13} className={syncing ? 'spin' : ''} />
            同步
          </button>

          <button id="btn-new-backtest" type="button" className="btn btn-primary btn-sm" onClick={onNewJob}>
            <Plus size={14} />
            新建回测
          </button>
        </div>
      </div>
    </header>
  );
}
