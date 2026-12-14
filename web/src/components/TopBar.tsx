import { Activity, AlertTriangle, Download, GitCompare, LayoutList, Plus, Radio, RefreshCw, Sparkles, Terminal, TrendingUp } from 'lucide-react';
import type { RunnerStatus } from '../types';

export type PageView = 'jobs' | 'detail' | 'compare' | 'paper' | 'today';

interface TopBarProps {
  view: PageView;
  onChangeView: (v: PageView) => void;
  runner: RunnerStatus | null;
  compareCount: number;
  syncing: boolean;
  onSync: () => void;
  onNewJob: () => void;
  onOpenCopilot?: () => void;
  copilotOpen?: boolean;
  demoMode: boolean;
  apiError?: string | null;
  onRetry?: () => void;
  canInstallPwa?: boolean;
  onInstallPwa?: () => void;
}

export function TopBar({
  view,
  onChangeView,
  runner,
  compareCount,
  syncing,
  onSync,
  onNewJob,
  onOpenCopilot,
  copilotOpen,
  demoMode,
  apiError,
  onRetry,
  canInstallPwa,
  onInstallPwa,
}: TopBarProps) {
  const dotClass = !runner || !runner.online ? 'offline' : runner.status === 'running' ? 'running' : 'online';
  const shaSuffix = runner?.code_sha ? ` · #${runner.code_sha.slice(0, 7)}` : '';
  const runnerLabelFull =
    !runner || !runner.online
      ? 'MAC-MINI // OFFLINE'
      : runner.status === 'running'
        ? `MAC-MINI // EXEC${shaSuffix}`
        : `MAC-MINI // ONLINE${shaSuffix}`;
  const runnerLabelShort =
    !runner || !runner.online ? 'OFFLINE' : runner.status === 'running' ? 'EXEC' : 'ONLINE';

  return (
    <header className="topbar">
      {apiError && (
        <div className="error-banner" role="alert">
          <AlertTriangle size={14} style={{ flexShrink: 0 }} />
          <span>后端接口异常：{apiError}</span>
          {onRetry && (
            <button type="button" className="btn btn-sm" onClick={onRetry}>
              重试
            </button>
          )}
        </div>
      )}
      {demoMode && (
        <div className="demo-banner">
          演示夹具模式（<span className="mono">?demo=1</span>）· 静态样例非本地实测结果
        </div>
      )}
      <div className="topbar-inner">
        <div className="brand" onClick={() => onChangeView('jobs')}>
          <div className="brand-mark">Q//</div>
          <div className="brand-text-wrap">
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
          <button
            id="nav-paper"
            type="button"
            className={`nav-tab ${view === 'paper' ? 'active' : ''}`}
            onClick={() => onChangeView('paper')}
          >
            <Radio size={14} />
            模拟盘
          </button>
          <button
            id="nav-today"
            type="button"
            className={`nav-tab ${view === 'today' ? 'active' : ''}`}
            onClick={() => onChangeView('today')}
          >
            <TrendingUp size={14} />
            今日市场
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
            <Terminal size={12} className="hide-mobile" />
            <span className="runner-label-full">{runnerLabelFull}</span>
            <span className="runner-label-short">{runnerLabelShort}</span>
          </div>

          {canInstallPwa && onInstallPwa && (
            <button
              id="btn-install-pwa"
              type="button"
              className="btn btn-sm topbar-icon-btn"
              onClick={onInstallPwa}
              title="安装 QuantLab 到桌面 / 主屏幕"
              aria-label="安装应用"
            >
              <Download size={14} />
              <span className="hide-mobile">安装 App</span>
            </button>
          )}

          {onOpenCopilot && (
            <button
              id="btn-open-copilot"
              type="button"
              className={`btn btn-sm topbar-copilot-btn ${copilotOpen ? 'active' : ''}`}
              onClick={onOpenCopilot}
              title="打开 DeepSeek V4-Pro 量化副驾 (⌘K / Ctrl+K)"
              aria-label="打开 DeepSeek 副驾"
            >
              <Sparkles size={14} />
              <span className="copilot-btn-label">DeepSeek</span>
            </button>
          )}

          <button
            id="btn-sync-github"
            type="button"
            className="btn btn-sm topbar-icon-btn"
            onClick={onSync}
            disabled={syncing}
            title="同步 GitHub 任务与结果"
            aria-label="同步 GitHub"
          >
            <RefreshCw size={14} className={syncing ? 'spin' : ''} />
            <span className="hide-mobile">同步</span>
          </button>

          <button
            id="btn-new-backtest"
            type="button"
            className="btn btn-primary btn-sm hide-mobile-flex"
            onClick={onNewJob}
          >
            <Plus size={14} />
            新建回测
          </button>
        </div>
      </div>
    </header>
  );
}
