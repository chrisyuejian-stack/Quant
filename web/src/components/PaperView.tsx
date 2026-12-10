import { useCallback, useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import {
  Activity,
  AlertTriangle,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  ShieldCheck,
  Sliders,
  Trash2,
  TrendingUp,
  Wallet,
  X,
} from 'lucide-react';
import {
  createPaperPortfolio,
  deletePaperPortfolio,
  getLivePaperQuotes,
  getPaperPortfolio,
  getPaperPortfolios,
  refreshPaperPortfolio,
  updatePaperPortfolio,
} from '../api/client';
import type {
  LiveQuote,
  PaperHolding,
  PaperPortfolio,
  RunnerStatus,
  StrategiesResponse,
} from '../types';
import { EChartBox } from './EChartBox';

interface PaperViewProps {
  runner: RunnerStatus | null;
  strategiesData: StrategiesResponse;
}

const PARAM_LABELS: Record<string, string> = {
  w_core: 'Core 稳健腿权重',
  w_tsmom: 'TSMOM 趋势腿权重',
  w_sector: 'Sector 轮动腿权重',
  portfolio_max_single_etf: '单票硬顶上限',
  portfolio_drift_trim_buffer: '漂移修剪缓冲',
  qdii_soft_cap: 'QDII 溢价软阈值(%)',
  qdii_hard_halt: 'QDII 溢价熔断(%)',
  qdii_missing_mult: 'QDII 缺数降权倍数',
  cost_stress_mult: '费用压力倍数',
  core_max_long_bond: 'Core 长债上限',
  core_max_credit_bond: 'Core 信用债上限',
  core_max_total_bond: 'Core 总债上限',
  core_cov_window: 'Core 协方差窗口(日)',
  core_abs_band: 'Core 绝对免调仓带',
  core_rel_band: 'Core 相对免调仓带',
  core_bond_bear_guard: 'Core 债熊护盾',
  tsmom_lookbacks: 'TSMOM 动量回看(日)',
  tsmom_target_vol: 'TSMOM 目标年化波动',
  tsmom_rebalance_weekday: 'TSMOM 周频调仓日',
  sector_top_k: 'Sector 持仓只数',
  sector_rebalance_days: 'Sector 调仓周期(日)',
};

const PRIORITY_PARAM_KEYS = [
  'w_core',
  'w_tsmom',
  'w_sector',
  'portfolio_max_single_etf',
  'portfolio_drift_trim_buffer',
  'qdii_soft_cap',
  'qdii_hard_halt',
  'core_max_total_bond',
  'core_bond_bear_guard',
  'tsmom_target_vol',
  'sector_top_k',
];

function fmtMoney(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—';
  return `¥${v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtPct(v: number | null | undefined, signed = true, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return '—';
  const sign = signed && v > 0 ? '+' : '';
  return `${sign}${v.toFixed(digits)}%`;
}

function fmtParamVal(key: string, val: unknown): string {
  if (val === null || val === undefined) return '—';
  if (typeof val === 'boolean') return val ? '开启' : '关闭';
  if (typeof val === 'number') {
    if (
      key.startsWith('w_') ||
      key.includes('max_single') ||
      key.includes('max_long') ||
      key.includes('max_credit') ||
      key.includes('max_total') ||
      key.includes('band') ||
      key.includes('buffer') ||
      key.includes('target_vol')
    ) {
      return `${(val * 100).toFixed(1)}%`;
    }
    return Number.isInteger(val) ? String(val) : val.toFixed(3).replace(/0+$/, '').replace(/\.$/, '');
  }
  if (Array.isArray(val)) return val.join(', ');
  if (typeof val === 'object') return JSON.stringify(val);
  return String(val);
}

function toneClass(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v) || Math.abs(v) < 1e-9) return '';
  return v > 0 ? 'pos' : 'neg';
}

export function PaperView({ runner, strategiesData }: PaperViewProps) {
  const [list, setList] = useState<PaperPortfolio[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<PaperPortfolio | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  const [liveMode, setLiveMode] = useState(true);
  const [quotes, setQuotes] = useState<Record<string, LiveQuote>>({});
  const [quoteTime, setQuoteTime] = useState<string | null>(null);
  const [quoteLoading, setQuoteLoading] = useState(false);

  const [refreshing, setRefreshing] = useState(false);
  const [showAllParams, setShowAllParams] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);

  // Create modal state
  const [formName, setFormName] = useState('TriLeg V1.2.1 Agg 实盘影子');
  const [formStrategy, setFormStrategy] = useState(
    'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
  );
  const [formStartDate, setFormStartDate] = useState('2026-01-05');
  const [formInitialCash, setFormInitialCash] = useState('250000');
  const [formBenchmark, setFormBenchmark] = useState('000300.XSHG');
  const [formParamsText, setFormParamsText] = useState('{}');
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [formErr, setFormErr] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    try {
      const items = await getPaperPortfolios();
      setList(items);
      setErr(null);
      setSelectedId((prev) => {
        if (prev && items.some((x) => x.portfolio_id === prev)) return prev;
        return items[0]?.portfolio_id ?? null;
      });
    } catch (e) {
      setErr((e as Error).message || '加载模拟盘列表失败');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadDetail = useCallback(async (pid: string) => {
    try {
      const p = await getPaperPortfolio(pid);
      setDetail(p);
      setErr(null);
    } catch (e) {
      setErr((e as Error).message || '加载模拟盘详情失败');
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    void loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  // Auto-poll while refresh_requested is pending (so user sees Mac mini finish within ~5s)
  const isPendingSettlement = Boolean(
    detail && (!detail.last_trade_date || detail.meta?.refresh_requested === true),
  );
  useEffect(() => {
    if (!selectedId || !isPendingSettlement) return;
    const timer = window.setInterval(() => {
      void loadDetail(selectedId);
      void loadList();
    }, 3500);
    return () => window.clearInterval(timer);
  }, [selectedId, isPendingSettlement, loadDetail, loadList]);

  // Live intraday ETF quote overlay (polls every 30s when liveMode is ON)
  const holdingCodes = useMemo(
    () => (detail?.holdings || []).map((h) => h.code).filter(Boolean),
    [detail?.holdings],
  );

  const fetchQuotesNow = useCallback(async () => {
    if (!holdingCodes.length) {
      setQuotes({});
      return;
    }
    setQuoteLoading(true);
    try {
      const res = await getLivePaperQuotes(holdingCodes);
      setQuotes(res.quotes || {});
      setQuoteTime(res.fetched_at);
    } catch {
      // Keep last known quotes silently on network hiccup
    } finally {
      setQuoteLoading(false);
    }
  }, [holdingCodes]);

  useEffect(() => {
    if (!liveMode || !holdingCodes.length) return;
    void fetchQuotesNow();
    const timer = window.setInterval(() => {
      if (typeof document === 'undefined' || !document.hidden) {
        void fetchQuotesNow();
      }
    }, 30000);
    return () => window.clearInterval(timer);
  }, [liveMode, holdingCodes, fetchQuotesNow]);

  // Compute live-overlaid holdings & valuation metrics
  const hardCapPct = Number(detail?.meta?.hard_cap_pct ?? 28.0);
  const computed = useMemo(() => {
    if (!detail) return null;
    const cash = detail.cash ?? 0;
    const hasQuotes = liveMode && Object.keys(quotes).length > 0;
    const baseTotal = detail.total_value ?? detail.initial_cash;

    const rawRows = detail.holdings.map((h) => {
      const q = hasQuotes ? quotes[h.code] : undefined;
      const curPrice = q && q.price > 0 ? q.price : h.last_price;
      const mv = Number((curPrice * h.shares).toFixed(2));
      const pnl = Number(((curPrice - h.avg_cost) * h.shares).toFixed(2));
      const costBasis = h.avg_cost * h.shares;
      const pnlPct = costBasis > 1e-6 ? Number(((pnl / costBasis) * 100).toFixed(2)) : h.pnl_pct;
      const intradayChgPct = q ? q.change_pct : null;
      const intradayPnl = q ? Number(((q.price - q.prev_close) * h.shares).toFixed(2)) : 0;
      return {
        ...h,
        display_price: curPrice,
        display_mv: mv,
        display_pnl: pnl,
        display_pnl_pct: pnlPct,
        intraday_chg_pct: intradayChgPct,
        intraday_pnl: intradayPnl,
        quote_time: q?.quote_time || null,
      };
    });

    const invested = rawRows.reduce((acc, r) => acc + r.display_mv, 0);
    const liveTotal = hasQuotes ? Number((invested + cash).toFixed(2)) : baseTotal;
    const rows = rawRows
      .map((r) => {
        const wt = liveTotal > 0 ? Number(((r.display_mv / liveTotal) * 100).toFixed(2)) : r.weight_pct;
        return {
          ...r,
          display_weight_pct: wt,
          display_over_cap: !r.exempt && wt > hardCapPct + 0.05,
        };
      })
      .sort((a, b) => b.display_weight_pct - a.display_weight_pct);

    const liveTotalRetPct =
      detail.initial_cash > 0
        ? Number((((liveTotal / detail.initial_cash) - 1) * 100).toFixed(2))
        : detail.total_return_pct;
    const intradayPnlTotal = rawRows.reduce((acc, r) => acc + r.intraday_pnl, 0);
    const prevVal = liveTotal - intradayPnlTotal;
    const intradayRetPct =
      hasQuotes && prevVal > 0 ? Number(((intradayPnlTotal / prevVal) * 100).toFixed(2)) : null;

    const nonExemptMax = rows
      .filter((r) => !r.exempt)
      .reduce((m, r) => Math.max(m, r.display_weight_pct), 0);

    return {
      hasQuotes,
      liveTotal,
      cash,
      invested,
      investedPct: liveTotal > 0 ? Number(((invested / liveTotal) * 100).toFixed(1)) : 0,
      cashPct: liveTotal > 0 ? Number(((cash / liveTotal) * 100).toFixed(1)) : 0,
      liveTotalRetPct,
      intradayPnlTotal,
      intradayRetPct,
      maxSingleWtPct: Number(nonExemptMax.toFixed(2)),
      rows,
    };
  }, [detail, liveMode, quotes, hardCapPct]);

  // ECharts option for equity + drawdown
  const chartOption = useMemo<EChartsOption | null>(() => {
    if (!detail || !detail.curve.length) return null;
    const dates = detail.curve.map((c) => c[0]);
    const strat = detail.curve.map((c) => Number(c[2].toFixed(2)));
    const bench = detail.curve.map((c) => Number(c[3].toFixed(2)));
    const dd = detail.curve.map((c) => Number(c[4].toFixed(2)));

    return {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(9, 14, 24, 0.96)',
        borderColor: 'rgba(148, 163, 184, 0.25)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
        valueFormatter: (val) => (typeof val === 'number' ? `${val.toFixed(2)}%` : String(val ?? '—')),
      },
      legend: {
        top: 2,
        left: 8,
        textStyle: { color: '#94a3b8', fontSize: 11 },
        data: ['模拟盘收益', `基准 (${detail.benchmark})`, '动态回撤'],
      },
      grid: [
        { left: 52, right: 20, top: 34, height: '56%' },
        { left: 52, right: 20, top: '74%', height: '18%' },
      ],
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      xAxis: [
        {
          type: 'category',
          data: dates,
          gridIndex: 0,
          axisLine: { lineStyle: { color: 'rgba(148,163,184,0.22)' } },
          axisLabel: { show: false },
        },
        {
          type: 'category',
          data: dates,
          gridIndex: 1,
          axisLine: { lineStyle: { color: 'rgba(148,163,184,0.22)' } },
          axisLabel: { color: '#94a3b8', fontSize: 10 },
        },
      ],
      yAxis: [
        {
          type: 'value',
          gridIndex: 0,
          splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
          axisLabel: { color: '#94a3b8', fontSize: 10, formatter: '{value}%' },
        },
        {
          type: 'value',
          gridIndex: 1,
          max: 0,
          splitNumber: 2,
          splitLine: { lineStyle: { color: 'rgba(148,163,184,0.08)' } },
          axisLabel: { color: '#94a3b8', fontSize: 10, formatter: '{value}%' },
        },
      ],
      series: [
        {
          name: '模拟盘收益',
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: strat,
          showSymbol: false,
          smooth: false,
          lineStyle: { width: 2.2, color: '#22d3ee' },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(34, 211, 238, 0.22)' },
                { offset: 1, color: 'rgba(34, 211, 238, 0.01)' },
              ],
            },
          },
        },
        {
          name: `基准 (${detail.benchmark})`,
          type: 'line',
          xAxisIndex: 0,
          yAxisIndex: 0,
          data: bench,
          showSymbol: false,
          lineStyle: { width: 1.5, type: 'dashed', color: '#94a3b8' },
        },
        {
          name: '动态回撤',
          type: 'line',
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: dd,
          showSymbol: false,
          lineStyle: { width: 1.2, color: '#f87171' },
          areaStyle: { color: 'rgba(248, 113, 113, 0.22)' },
        },
      ],
    };
  }, [detail]);

  async function handleRefresh() {
    if (!detail) return;
    setRefreshing(true);
    try {
      await refreshPaperPortfolio(detail.portfolio_id);
      await loadDetail(detail.portfolio_id);
    } catch (e) {
      setErr((e as Error).message || '触发刷新失败');
    } finally {
      setRefreshing(false);
    }
  }

  async function handleTogglePause() {
    if (!detail) return;
    const nextStatus = detail.status === 'active' ? 'paused' : 'active';
    try {
      const updated = await updatePaperPortfolio(detail.portfolio_id, { status: nextStatus });
      setDetail(updated);
      await loadList();
    } catch (e) {
      setErr((e as Error).message || '更新状态失败');
    }
  }

  async function handleDelete() {
    if (!detail) return;
    if (!window.confirm(`确认删除模拟盘「${detail.name}」？此操作不可撤销。`)) return;
    try {
      await deletePaperPortfolio(detail.portfolio_id);
      setDetail(null);
      setSelectedId(null);
      await loadList();
    } catch (e) {
      setErr((e as Error).message || '删除失败');
    }
  }

  async function handleCreateSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormErr(null);
    let parsedParams: Record<string, unknown> = {};
    try {
      const raw = formParamsText.trim();
      parsedParams = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
    } catch {
      setFormErr('覆盖参数必须是合法 JSON 对象（例如 {} 或 {"w_tsmom": 0.6}）');
      return;
    }
    const cashNum = Number(formInitialCash);
    if (!Number.isFinite(cashNum) || cashNum < 10000) {
      setFormErr('初始资金不能低于 10,000');
      return;
    }
    setFormSubmitting(true);
    try {
      const created = await createPaperPortfolio({
        name: formName.trim(),
        strategy: formStrategy.trim(),
        benchmark: formBenchmark.trim() || '000300.XSHG',
        start_date: formStartDate,
        initial_cash: cashNum,
        params: parsedParams,
      });
      setCreateOpen(false);
      await loadList();
      setSelectedId(created.portfolio_id);
      setDetail(created);
    } catch (ex) {
      setFormErr((ex as Error).message || '创建模拟盘失败');
    } finally {
      setFormSubmitting(false);
    }
  }

  const paramEntries = useMemo(() => {
    if (!detail) return [];
    const entries = Object.entries(detail.params || {}).filter(([k]) => k !== 'version');
    entries.sort(([a], [b]) => {
      const ia = PRIORITY_PARAM_KEYS.indexOf(a);
      const ib = PRIORITY_PARAM_KEYS.indexOf(b);
      if (ia >= 0 && ib >= 0) return ia - ib;
      if (ia >= 0) return -1;
      if (ib >= 0) return 1;
      return a.localeCompare(b);
    });
    return entries;
  }, [detail]);

  const visibleParams = showAllParams ? paramEntries : paramEntries.slice(0, 12);

  return (
    <div className="paper-view">
      {/* Top header + portfolio selector cards */}
      <div className="panel" style={{ marginBottom: 14 }}>
        <div className="panel-header" style={{ flexWrap: 'wrap', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Radio size={15} className="text-accent" />
            <span className="panel-title">LIVE SHADOW // 实时影子模拟盘</span>
            <span className="badge mono" style={{ fontSize: 11 }}>
              每日 16:45 自动收盘结算 + 盘中实时估值
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              className={`btn btn-sm ${liveMode ? 'btn-primary' : ''}`}
              onClick={() => setLiveMode((v) => !v)}
              title="开启后每 30 秒拉取场内 ETF 实时报价，叠加展示盘中估值与动态权重"
            >
              <Activity size={13} />
              盘中实时估值 {liveMode ? 'ON' : 'OFF'}
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => setCreateOpen(true)}
            >
              <Plus size={14} />
              新建模拟盘
            </button>
          </div>
        </div>

        <div className="panel-body">
          {err && (
            <div className="error-banner" style={{ marginBottom: 12, borderRadius: 6 }}>
              <AlertTriangle size={14} />
              <span>{err}</span>
            </div>
          )}

          {loading ? (
            <div className="text-muted mono" style={{ padding: 24, textAlign: 'center' }}>
              LOADING // 正在拉取模拟盘账本...
            </div>
          ) : list.length === 0 ? (
            <div className="paper-empty">
              <Wallet size={28} style={{ opacity: 0.55, marginBottom: 8 }} />
              <div style={{ fontWeight: 600, marginBottom: 6 }}>暂无运行中的影子模拟盘</div>
              <div className="text-muted" style={{ fontSize: 12.5, maxWidth: 520, margin: '0 auto 14px' }}>
                点击「新建模拟盘」立即从本地数据库回放并跟踪您的实盘策略（例如 TriLeg V1.2.1 Agg / Safe）。
                Mac mini 在线时会在 5 秒内自动完成首次结算，并在每日 16:45 收盘同步后自动更新。
              </div>
              <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
                <Plus size={14} />
                创建第一个模拟盘
              </button>
            </div>
          ) : (
            <div className="paper-selector-grid">
              {list.map((p) => {
                const active = p.portfolio_id === selectedId;
                return (
                  <button
                    key={p.portfolio_id}
                    type="button"
                    className={`paper-card ${active ? 'active' : ''}`}
                    onClick={() => setSelectedId(p.portfolio_id)}
                  >
                    <div className="paper-card-top">
                      <span className="paper-card-name">{p.name}</span>
                      <span className={`badge ${p.status === 'active' ? 'status-done' : 'status-cancelled'}`}>
                        {p.status === 'active' ? '运行中' : '已暂停'}
                      </span>
                    </div>
                    <div className="paper-card-metrics mono">
                      <span className={`paper-card-ret ${toneClass(p.total_return_pct)}`}>
                        {fmtPct(p.total_return_pct)}
                      </span>
                      <span className="text-muted">{fmtMoney(p.total_value)}</span>
                    </div>
                    <div className="paper-card-foot mono text-muted">
                      <span>起始 {p.start_date}</span>
                      <span>{p.last_trade_date ? `截至 ${p.last_trade_date}` : '等待结算...'}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Selected portfolio live dashboard */}
      {detail && computed && (
        <>
          {/* Control Strip */}
          <div className="panel" style={{ marginBottom: 14 }}>
            <div className="panel-body paper-control-bar">
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>{detail.name}</h2>
                  <span className="badge mono">{detail.strategy_version || detail.strategy}</span>
                  {isPendingSettlement && (
                    <span className="badge status-running mono">
                      <RefreshCw size={11} className="spin" style={{ marginRight: 4 }} />
                      等待 Mac mini 结算中...
                    </span>
                  )}
                  {computed.hasQuotes && (
                    <span className="badge status-done mono">
                      LIVE 盘中行情 {quoteTime ? quoteTime.slice(11, 19) : ''}
                    </span>
                  )}
                </div>
                <div className="text-muted mono" style={{ fontSize: 11.5, marginTop: 4 }}>
                  策略: {detail.strategy} · 基准: {detail.benchmark} · 区间: {detail.start_date} →{' '}
                  {detail.last_trade_date || '待结算'} · 初始资金 {fmtMoney(detail.initial_cash)}
                  {!runner?.online && ' · ⚠️ Mac mini 当前离线（展示最近一次云端结算快照）'}
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                {liveMode && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => void fetchQuotesNow()}
                    disabled={quoteLoading}
                  >
                    <RefreshCw size={13} className={quoteLoading ? 'spin' : ''} />
                    刷盘中价
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void handleRefresh()}
                  disabled={refreshing}
                  title="通知 Mac mini 立刻按本地最新数据库重新结算此模拟盘"
                >
                  <RefreshCw size={13} className={refreshing || isPendingSettlement ? 'spin' : ''} />
                  立即重算结算
                </button>
                <button type="button" className="btn btn-sm" onClick={() => void handleTogglePause()}>
                  {detail.status === 'active' ? <Pause size={13} /> : <Play size={13} />}
                  {detail.status === 'active' ? '暂停' : '恢复'}
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void handleDelete()}
                  title="删除模拟盘"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            </div>
          </div>

          {/* KPI Grid */}
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">
                {computed.hasQuotes ? '总资产 (盘中实时估值)' : '总资产 (最新收盘)'}
              </div>
              <div className="kpi-value mono">{fmtMoney(computed.liveTotal)}</div>
              <div className="kpi-sub mono">
                持仓 {computed.investedPct}% · 现金 {fmtMoney(computed.cash)}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">累计收益率</div>
              <div className={`kpi-value mono ${toneClass(computed.liveTotalRetPct)}`}>
                {fmtPct(computed.liveTotalRetPct)}
              </div>
              <div className="kpi-sub mono">
                基准 {fmtPct(detail.benchmark_return_pct)} · 超额 {fmtPct(detail.excess_return_pct)}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                {computed.intradayRetPct !== null ? '今日盘中预估涨跌' : '最新交易日涨跌'}
              </div>
              <div
                className={`kpi-value mono ${toneClass(
                  computed.intradayRetPct !== null ? computed.intradayRetPct : detail.daily_return_pct,
                )}`}
              >
                {fmtPct(
                  computed.intradayRetPct !== null ? computed.intradayRetPct : detail.daily_return_pct,
                )}
              </div>
              <div className="kpi-sub mono">
                {computed.intradayRetPct !== null
                  ? `今日预估盈亏 ${computed.intradayPnlTotal >= 0 ? '+' : ''}${fmtMoney(computed.intradayPnlTotal)}`
                  : `收盘结算日 ${detail.last_trade_date || '—'}`}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">最大回撤 / Sharpe</div>
              <div className="kpi-value mono neg">{fmtPct(detail.max_drawdown_pct, false)}</div>
              <div className="kpi-sub mono">
                Shp0 {detail.sharpe_rf0?.toFixed(2) ?? '—'} · Shp4 {detail.sharpe_rf04?.toFixed(2) ?? '—'}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">单票最大权重 vs 硬顶</div>
              <div
                className={`kpi-value mono ${
                  computed.maxSingleWtPct > hardCapPct + 0.05 ? 'neg' : 'pos'
                }`}
              >
                {computed.maxSingleWtPct.toFixed(2)}%
              </div>
              <div className="kpi-sub mono">
                硬顶 {hardCapPct.toFixed(0)}% ·{' '}
                {computed.maxSingleWtPct > hardCapPct + 0.05 ? '⚠️ 触发修剪区' : '✅ 铁律安全'}
              </div>
            </div>
          </div>

          {/* Equity & Drawdown Chart */}
          <div className="panel" style={{ marginBottom: 14 }}>
            <div className="panel-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <TrendingUp size={15} className="text-accent" />
                <span className="panel-title">净值与动态回撤曲线</span>
              </div>
              <span className="text-muted mono" style={{ fontSize: 11.5 }}>
                共 {detail.curve.length} 个交易日 · 累计成交 {detail.trade_count} 笔
              </span>
            </div>
            <div className="panel-body">
              {chartOption ? (
                <EChartBox option={chartOption} height={320} />
              ) : (
                <div className="text-muted mono" style={{ padding: 36, textAlign: 'center' }}>
                  等待 Mac mini 上传首次净值曲线...
                </div>
              )}
            </div>
          </div>

          {/* Current Holdings Table (with 28% Hard-Cap Visual Bar + Live Intraday Overlay) */}
          <div className="panel" style={{ marginBottom: 14 }}>
            <div className="panel-header" style={{ flexWrap: 'wrap', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <ShieldCheck size={15} className="text-accent" />
                <span className="panel-title">当前实时持仓 ({computed.rows.length} 只标的)</span>
              </div>
              <span className="text-muted mono" style={{ fontSize: 11.5 }}>
                红线标识 {hardCapPct.toFixed(0)}% 单票硬顶 · 货币/国债安全垫自动豁免
              </span>
            </div>
            <div className="panel-body" style={{ padding: 0 }}>
              {computed.rows.length === 0 ? (
                <div className="text-muted mono" style={{ padding: 28, textAlign: 'center' }}>
                  当前空仓（100% 现金）或等待首次结算
                </div>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>标的</th>
                        <th style={{ textAlign: 'right' }}>持仓/可用</th>
                        <th style={{ textAlign: 'right' }}>成本价</th>
                        <th style={{ textAlign: 'right' }}>
                          {computed.hasQuotes ? '盘中现价' : '收盘价'}
                        </th>
                        <th style={{ textAlign: 'right' }}>市值</th>
                        <th style={{ textAlign: 'right' }}>持仓浮盈</th>
                        <th style={{ minWidth: 165 }}>权重 / {hardCapPct.toFixed(0)}%硬顶</th>
                      </tr>
                    </thead>
                    <tbody>
                      {computed.rows.map((h: PaperHolding & {
                        display_price: number;
                        display_mv: number;
                        display_pnl: number;
                        display_pnl_pct: number;
                        display_weight_pct: number;
                        display_over_cap: boolean;
                        intraday_chg_pct: number | null;
                      }) => {
                        const barWidth = Math.min(100, (h.display_weight_pct / 35) * 100);
                        const capMarkerLeft = Math.min(100, (hardCapPct / 35) * 100);
                        return (
                          <tr key={h.code}>
                            <td>
                              <div style={{ fontWeight: 600 }}>{h.name}</div>
                              <div className="mono text-muted" style={{ fontSize: 11 }}>
                                {h.code}
                                {h.exempt && (
                                  <span className="badge" style={{ marginLeft: 6, fontSize: 10 }}>
                                    豁免垫
                                  </span>
                                )}
                              </div>
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              <div>{h.shares.toLocaleString()}</div>
                              <div className="text-muted" style={{ fontSize: 11 }}>
                                可卖 {h.closeable_shares.toLocaleString()}
                              </div>
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              {h.avg_cost.toFixed(3)}
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              <div>{h.display_price.toFixed(3)}</div>
                              {h.intraday_chg_pct !== null && (
                                <div
                                  className={toneClass(h.intraday_chg_pct)}
                                  style={{ fontSize: 11 }}
                                >
                                  {fmtPct(h.intraday_chg_pct)}
                                </div>
                              )}
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              {fmtMoney(h.display_mv)}
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              <div className={toneClass(h.display_pnl)}>
                                {h.display_pnl >= 0 ? '+' : ''}
                                {fmtMoney(h.display_pnl)}
                              </div>
                              <div className={toneClass(h.display_pnl_pct)} style={{ fontSize: 11 }}>
                                {fmtPct(h.display_pnl_pct)}
                              </div>
                            </td>
                            <td>
                              <div
                                style={{
                                  display: 'flex',
                                  justifyContent: 'space-between',
                                  fontSize: 11.5,
                                  marginBottom: 4,
                                }}
                                className="mono"
                              >
                                <span className={h.display_over_cap ? 'neg' : ''}>
                                  {h.display_weight_pct.toFixed(2)}%
                                </span>
                                {h.display_over_cap && (
                                  <span className="neg" style={{ fontSize: 10.5 }}>
                                    超限
                                  </span>
                                )}
                              </div>
                              <div className="paper-cap-track">
                                <div
                                  className={`paper-cap-fill ${
                                    h.display_over_cap
                                      ? 'over'
                                      : h.exempt
                                        ? 'exempt'
                                        : 'normal'
                                  }`}
                                  style={{ width: `${barWidth}%` }}
                                />
                                {!h.exempt && (
                                  <div
                                    className="paper-cap-marker"
                                    style={{ left: `${capMarkerLeft}%` }}
                                    title={`${hardCapPct}% 单票硬顶`}
                                  />
                                )}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                      <tr className="paper-cash-row">
                        <td>
                          <div style={{ fontWeight: 600 }}>可用现金</div>
                          <div className="mono text-muted" style={{ fontSize: 11 }}>
                            CASH_CNY
                          </div>
                        </td>
                        <td colSpan={3} className="text-muted" style={{ textAlign: 'right', fontSize: 12 }}>
                          含待调仓流动资金
                        </td>
                        <td className="mono" style={{ textAlign: 'right', fontWeight: 600 }}>
                          {fmtMoney(computed.cash)}
                        </td>
                        <td style={{ textAlign: 'right' }} className="text-muted mono">
                          —
                        </td>
                        <td className="mono">{computed.cashPct.toFixed(1)}%</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          {/* Lower Two-Column Grid: Parameters & Recent Trades */}
          <div className="paper-lower-grid">
            {/* Strategy Runtime Parameters */}
            <div className="panel">
              <div className="panel-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Sliders size={15} className="text-accent" />
                  <span className="panel-title">当前策略参数 ({paramEntries.length})</span>
                </div>
                {paramEntries.length > 12 && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setShowAllParams((v) => !v)}
                  >
                    {showAllParams ? '收起' : `展开全部 (${paramEntries.length})`}
                  </button>
                )}
              </div>
              <div className="panel-body">
                {visibleParams.length === 0 ? (
                  <div className="text-muted mono" style={{ fontSize: 12 }}>
                    默认策略参数（等待首次结算自动提取）
                  </div>
                ) : (
                  <div className="paper-params-grid">
                    {visibleParams.map(([k, v]) => (
                      <div key={k} className="paper-param-item">
                        <div className="paper-param-label">{PARAM_LABELS[k] || k}</div>
                        <div className="paper-param-val mono">{fmtParamVal(k, v)}</div>
                        <div className="paper-param-key mono text-muted">{k}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Recent Trades Ledger */}
            <div className="panel">
              <div className="panel-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Activity size={15} className="text-accent" />
                  <span className="panel-title">最近调仓成交 ({detail.recent_trades.length})</span>
                </div>
                <span className="text-muted mono" style={{ fontSize: 11.5 }}>
                  按时间倒序 · 最新在前
                </span>
              </div>
              <div className="panel-body" style={{ padding: 0 }}>
                {detail.recent_trades.length === 0 ? (
                  <div className="text-muted mono" style={{ padding: 24, textAlign: 'center' }}>
                    暂无成交记录
                  </div>
                ) : (
                  <div className="table-wrap" style={{ maxHeight: 380, overflowY: 'auto' }}>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>日期</th>
                          <th>方向</th>
                          <th>标的</th>
                          <th style={{ textAlign: 'right' }}>数量</th>
                          <th style={{ textAlign: 'right' }}>均价</th>
                          <th style={{ textAlign: 'right' }}>成交额</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.recent_trades.map((t, idx) => (
                          <tr key={`${t.date}_${t.code}_${idx}`}>
                            <td className="mono" style={{ whiteSpace: 'nowrap', fontSize: 11.5 }}>
                              {t.date}
                            </td>
                            <td>
                              <span
                                className={`badge ${t.side === 'buy' ? 'status-done' : 'status-failed'}`}
                                style={{ fontSize: 10.5 }}
                              >
                                {t.side === 'buy' ? '买入' : '卖出'}
                              </span>
                            </td>
                            <td>
                              <div style={{ fontSize: 12 }}>{t.name || t.code}</div>
                              <div className="mono text-muted" style={{ fontSize: 10.5 }}>
                                {t.code}
                              </div>
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              {t.shares.toLocaleString()}
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              {t.price.toFixed(3)}
                            </td>
                            <td className="mono" style={{ textAlign: 'right' }}>
                              {fmtMoney(t.amount)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}

      {/* Create Paper Portfolio Modal */}
      {createOpen && (
        <div className="modal-backdrop" onClick={() => setCreateOpen(false)}>
          <div className="drawer" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 520 }}>
            <div className="drawer-header">
              <div>
                <div className="panel-title">新建影子模拟盘</div>
                <div className="text-muted" style={{ fontSize: 12 }}>
                  基于 Mac mini 每日追更数据库自动跟踪净值、持仓与调仓
                </div>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setCreateOpen(false)}>
                <X size={15} />
              </button>
            </div>
            <form className="drawer-body" onSubmit={handleCreateSubmit}>
              <div style={{ display: 'flex', gap: 8, marginBottom: 14, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => {
                    setFormName('TriLeg V1.2.1 Agg 激进实盘影子');
                    setFormStrategy(
                      'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
                    );
                    setFormBenchmark('000300.XSHG');
                    setFormInitialCash('250000');
                  }}
                >
                  快填：V1.2.1 Agg 激进
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => {
                    setFormName('TriLeg V1.2.1 Safe 保守实盘影子');
                    setFormStrategy(
                      'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py',
                    );
                    setFormBenchmark('000300.XSHG');
                    setFormInitialCash('250000');
                  }}
                >
                  快填：V1.2.1 Safe 保守
                </button>
              </div>

              {formErr && (
                <div className="error-banner" style={{ marginBottom: 12, borderRadius: 6 }}>
                  <AlertTriangle size={14} />
                  <span>{formErr}</span>
                </div>
              )}

              <div className="form-group">
                <label>模拟盘名称</label>
                <input
                  className="input"
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  required
                />
              </div>

              <div className="form-group">
                <label>跟踪策略文件</label>
                <select
                  className="select"
                  value={formStrategy}
                  onChange={(e) => setFormStrategy(e.target.value)}
                >
                  <option value="track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py">
                    TriLeg V1.2.1 Agg (激进 10/60/30 · 实盘推荐)
                  </option>
                  <option value="track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py">
                    TriLeg V1.2.1 Safe (保守 35/45/20 · 实盘推荐)
                  </option>
                  {strategiesData.strategies
                    .filter(
                      (s) =>
                        s.path !==
                          'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py' &&
                        s.path !==
                          'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py',
                    )
                    .map((s) => (
                      <option key={s.path} value={s.path}>
                        {s.label || s.path}
                      </option>
                    ))}
                </select>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div className="form-group">
                  <label>实盘起始日期</label>
                  <input
                    className="input mono"
                    type="date"
                    value={formStartDate}
                    onChange={(e) => setFormStartDate(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>初始资金 (元)</label>
                  <input
                    className="input mono"
                    type="number"
                    min={10000}
                    step={10000}
                    value={formInitialCash}
                    onChange={(e) => setFormInitialCash(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="form-group">
                <label>对比基准</label>
                <input
                  className="input mono"
                  value={formBenchmark}
                  onChange={(e) => setFormBenchmark(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label>参数覆盖 (可选 JSON，默认留空使用策略内置参数)</label>
                <textarea
                  className="input mono"
                  rows={3}
                  value={formParamsText}
                  onChange={(e) => setFormParamsText(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
                <button type="button" className="btn" onClick={() => setCreateOpen(false)}>
                  取消
                </button>
                <button type="submit" className="btn btn-primary" disabled={formSubmitting}>
                  {formSubmitting ? '创建中...' : '创建并立即结算'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
