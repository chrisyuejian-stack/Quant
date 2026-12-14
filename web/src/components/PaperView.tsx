import { useCallback, useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  ClipboardList,
  HeartPulse,
  Pause,
  Pencil,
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
  NextOpenPreview,
  PaperDataIndependence,
  PaperHealthReport,
  PaperHolding,
  PaperPortfolio,
  RunnerStatus,
  StrategiesResponse,
} from '../types';
import { EChartBox } from './EChartBox';
import { RealAccountReconciler } from './RealAccountReconciler';
import { MarketRegimeRadar } from './MarketRegimeRadar';

interface PaperViewProps {
  runner: RunnerStatus | null;
  strategiesData: StrategiesResponse;
  onActivePortfolioChange?: (pid: string | null) => void;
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
  return v > 0 ? 'text-up' : 'text-down';
}

function healthNumber(value: number | null | undefined, digits = 2): string {
  return value == null || !Number.isFinite(value) ? '—' : value.toFixed(digits);
}

function crowdingLevelMeta(pct: number | null | undefined): { cls: string; text: string } {
  if (pct == null || !Number.isFinite(pct)) return { cls: 'unknown', text: '待计算' };
  if (pct >= 85) return { cls: 'hot', text: '拥挤过热' };
  if (pct >= 70) return { cls: 'warm', text: '温和偏热' };
  return { cls: 'cool', text: '平稳' };
}

function healthStatusMeta(status?: string): { cls: string; dot: string; label: string } {
  if (status === 'red') return { cls: 'red', dot: '🔴', label: '异常' };
  if (status === 'yellow') return { cls: 'yellow', dot: '🟡', label: '警戒' };
  if (status === 'green') return { cls: 'green', dot: '🟢', label: '健康' };
  return { cls: 'unknown', dot: '⚪', label: '待体检' };
}

export function PaperView({ runner, strategiesData, onActivePortfolioChange }: PaperViewProps) {
  const [list, setList] = useState<PaperPortfolio[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<PaperPortfolio | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    onActivePortfolioChange?.(selectedId);
  }, [selectedId, onActivePortfolioChange]);

  const [liveMode, setLiveMode] = useState(true);
  const [quotes, setQuotes] = useState<Record<string, LiveQuote>>({});
  const [quoteTime, setQuoteTime] = useState<string | null>(null);
  const [quoteLoading, setQuoteLoading] = useState(false);

  const [refreshing, setRefreshing] = useState(false);
  const [showAllParams, setShowAllParams] = useState(false);
  const [showPreviewLogs, setShowPreviewLogs] = useState(false);
  const [copiedTicket, setCopiedTicket] = useState(false);

  // Unified Create / Edit modal state
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formName, setFormName] = useState('TriLeg V1.2.1 Agg 激进实盘影子 (10万)');
  const [formStrategy, setFormStrategy] = useState(
    'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
  );
  const [formStartDate, setFormStartDate] = useState('2026-01-05');
  const [formInitialCash, setFormInitialCash] = useState('100000');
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
  const [extraQuoteCodes, setExtraQuoteCodes] = useState<string[]>([]);
  const handleExtraCodesChange = useCallback((codes: string[]) => {
    const next = Array.from(new Set(codes.filter(Boolean))).sort();
    setExtraQuoteCodes((prev) =>
      prev.length === next.length && prev.every((v, i) => v === next[i]) ? prev : next,
    );
  }, []);
  const holdingCodes = useMemo(() => {
    const merged = new Set<string>();
    for (const h of detail?.holdings || []) {
      if (h.code) merged.add(h.code);
    }
    for (const c of extraQuoteCodes) {
      if (c) merged.add(c);
    }
    return Array.from(merged).sort();
  }, [detail?.holdings, extraQuoteCodes]);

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

  function openCreateModal() {
    setFormErr(null);
    setEditingId(null);
    setFormName('TriLeg V1.2.1 Agg 激进实盘影子 (10万)');
    setFormStrategy(
      'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
    );
    setFormStartDate('2026-01-05');
    setFormInitialCash('100000');
    setFormBenchmark('000300.XSHG');
    setFormParamsText('{}');
    setModalMode('create');
  }

  function openEditModal(target: PaperPortfolio) {
    setFormErr(null);
    setEditingId(target.portfolio_id);
    setFormName(target.name);
    setFormStrategy(target.strategy);
    setFormStartDate(target.start_date);
    setFormInitialCash(String(Math.round(target.initial_cash || 100000)));
    setFormBenchmark(target.benchmark || '000300.XSHG');
    // Keep params clean without auto-extracted 'version' noise when editing
    const cleanParams = Object.fromEntries(
      Object.entries(target.params || {}).filter(([k]) => k !== 'version'),
    );
    setFormParamsText(
      Object.keys(cleanParams).length ? JSON.stringify(cleanParams, null, 2) : '{}',
    );
    setModalMode('edit');
  }

  // Compute live-overlaid holdings & valuation metrics
  const hardCapPct = Number(detail?.meta?.hard_cap_pct ?? 28.0);
  const health: PaperHealthReport | null = (detail?.meta?.health as PaperHealthReport | undefined) ?? null;
  const nextPreview: NextOpenPreview | null =
    (detail?.meta?.next_open_preview as NextOpenPreview | undefined) ?? null;
  const dataIndep: PaperDataIndependence | null =
    (detail?.meta?.data_independence as PaperDataIndependence | undefined) ?? null;

  const fmtSharesLots = (shares: number): string => {
    const abs = Math.max(0, Math.round(shares));
    const lots = Math.floor(abs / 100);
    const rem = abs % 100;
    return rem === 0 ? `${lots}手` : `${lots}手+${rem}零股`;
  };

  const previewGuard = useMemo(() => {
    const isCalendarUnverified = nextPreview?.calendar_verified === false;
    const sigDate = nextPreview?.signal_based_on || '';
    const verifiedDate = dataIndep?.latest_verified_date || '';
    let isPreviewStale = false;
    let staleReason = '';
    if (sigDate && verifiedDate && sigDate < verifiedDate) {
      isPreviewStale = true;
      staleReason = `信号基准日 (${sigDate}) 早于本地最新日线 (${verifiedDate})，请点击「重算结算」`;
    } else if (sigDate) {
      const parsed = Date.parse(`${sigDate}T15:00:00+08:00`);
      if (Number.isFinite(parsed)) {
        const lagDays = (Date.now() - parsed) / (86400 * 1000);
        if (lagDays > 11) {
          isPreviewStale = true;
          staleReason = `信号基准日 (${sigDate}) 距今已超 ${Math.floor(lagDays)} 天，数据可能过期`;
        }
      }
    }
    const isDataDegraded = Boolean(dataIndep?.status && dataIndep.status !== 'healthy');
    const rejectedCount = nextPreview?.rejected_order_count ?? 0;
    const hasRejectedOrders = rejectedCount > 0;
    const copyBlocked = Boolean(
      nextPreview?.error || isCalendarUnverified || isPreviewStale || isDataDegraded,
    );
    const blockReasons: string[] = [];
    if (isCalendarUnverified) blockReasons.push('交易所节假日日历未核验');
    if (isPreviewStale) blockReasons.push(staleReason || '信号数据过期');
    if (isDataDegraded) {
      const qn = (dataIndep?.quarantined_symbol_count ?? 0) + (dataIndep?.nav_quarantined_count ?? 0) + (dataIndep?.nav_unverified_count ?? 0);
      blockReasons.push(`公网数据源降级（异常/未核验 ${qn} 项）`);
    }
    const draftStage = dataIndep?.nav_draft_stage || 'unknown';
    return {
      isCalendarUnverified,
      isPreviewStale,
      isDataDegraded,
      hasRejectedOrders,
      rejectedCount,
      copyBlocked,
      blockReasons,
      draftStage,
    };
  }, [nextPreview, dataIndep]);

  const computed = useMemo(() => {
    if (!detail) return null;
    const cash = detail.cash ?? 0;
    const hasQuotes = liveMode && Object.keys(quotes).length > 0;
    const baseTotal = detail.total_value ?? detail.initial_cash;
    const crowdLookup = new Map<string, number>();
    (health?.holding_crowding || []).forEach((item) => {
      crowdLookup.set(item.code, item.crowding_pct);
    });

    const rawRows = detail.holdings.map((h) => {
      const q = hasQuotes ? quotes[h.code] : undefined;
      const curPrice = q && q.price > 0 ? q.price : h.last_price;
      const mv = Number((curPrice * h.shares).toFixed(2));
      const pnl = Number(((curPrice - h.avg_cost) * h.shares).toFixed(2));
      const costBasis = h.avg_cost * h.shares;
      const pnlPct = costBasis > 1e-6 ? Number(((pnl / costBasis) * 100).toFixed(2)) : h.pnl_pct;
      const intradayChgPct = q ? q.change_pct : null;
      const intradayPnl = q ? Number(((q.price - q.prev_close) * h.shares).toFixed(2)) : 0;
      const cPct = h.crowding_pct ?? crowdLookup.get(h.code) ?? null;
      return {
        ...h,
        display_price: curPrice,
        display_mv: mv,
        display_pnl: pnl,
        display_pnl_pct: pnlPct,
        intraday_chg_pct: intradayChgPct,
        intraday_pnl: intradayPnl,
        quote_time: q?.quote_time || null,
        display_crowding_pct: cPct,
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
  }, [detail, liveMode, quotes, hardCapPct, health]);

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
          lineStyle: { width: 1.2, color: '#2ebd85' },
          areaStyle: { color: 'rgba(46, 189, 133, 0.22)' },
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

  async function handleDelete(target?: PaperPortfolio) {
    const p = target || detail;
    if (!p) return;
    if (!window.confirm(`确认删除模拟盘「${p.name}」？此操作不可撤销。`)) return;
    try {
      await deletePaperPortfolio(p.portfolio_id);
      if (selectedId === p.portfolio_id) {
        setDetail(null);
        setSelectedId(null);
      }
      await loadList();
    } catch (e) {
      setErr((e as Error).message || '删除失败');
    }
  }

  async function handleModalSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormErr(null);
    let parsedParams: Record<string, unknown> = {};
    try {
      const raw = formParamsText.trim();
      parsedParams = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
      if (typeof parsedParams !== 'object' || parsedParams === null || Array.isArray(parsedParams)) {
        throw new Error('not object');
      }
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
      if (modalMode === 'edit' && editingId) {
        const updated = await updatePaperPortfolio(editingId, {
          name: formName.trim(),
          strategy: formStrategy.trim(),
          benchmark: formBenchmark.trim() || '000300.XSHG',
          start_date: formStartDate,
          initial_cash: cashNum,
          params: parsedParams,
        });
        setModalMode(null);
        setEditingId(null);
        setDetail(updated);
        await loadList();
      } else {
        const created = await createPaperPortfolio({
          name: formName.trim(),
          strategy: formStrategy.trim(),
          benchmark: formBenchmark.trim() || '000300.XSHG',
          start_date: formStartDate,
          initial_cash: cashNum,
          params: parsedParams,
        });
        setModalMode(null);
        await loadList();
        setSelectedId(created.portfolio_id);
        setDetail(created);
      }
    } catch (ex) {
      setFormErr((ex as Error).message || (modalMode === 'edit' ? '保存修改失败' : '创建模拟盘失败'));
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
  const hMeta = healthStatusMeta(health?.status);

  return (
    <div className="paper-view">
      {/* Top header + portfolio selector cards */}
      <div className="panel" style={{ marginBottom: 14 }}>
        <div className="panel-header" style={{ flexWrap: 'wrap', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <Radio size={15} className="text-accent" />
            <span className="panel-title">LIVE SHADOW // 实时影子模拟盘</span>
            <span className="badge mono" style={{ fontSize: 11 }}>
              每日 16:45 收盘结算 · 盘中实时估值 · 健康/拥挤度监测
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
              onClick={openCreateModal}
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
                点击「新建模拟盘」立即从本地数据库回放并跟踪您的实盘策略（默认 10 万本金，支持随时编辑资金、起止日期和参数）。
              </div>
              <button type="button" className="btn btn-primary" onClick={openCreateModal}>
                <Plus size={14} />
                创建第一个模拟盘
              </button>
            </div>
          ) : (
            <div className="paper-selector-grid">
              {list.map((p) => {
                const active = p.portfolio_id === selectedId;
                const pHealth = (p.meta?.health as PaperHealthReport | undefined) ?? null;
                const pHMeta = healthStatusMeta(pHealth?.status);
                return (
                  <div
                    key={p.portfolio_id}
                    role="button"
                    tabIndex={0}
                    className={`paper-card ${active ? 'active' : ''}`}
                    onClick={() => setSelectedId(p.portfolio_id)}
                    onKeyDown={(ev) => {
                      if (ev.key === 'Enter' || ev.key === ' ') {
                        ev.preventDefault();
                        setSelectedId(p.portfolio_id);
                      }
                    }}
                  >
                    <div className="paper-card-top">
                      <span className="paper-card-name">{p.name}</span>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexShrink: 0 }}>
                        {pHealth && (
                          <span
                            className={`paper-health-pill is-${pHMeta.cls} mono`}
                            title={`健康度 ${pHealth.score}/100 · 拥挤度 ${pHealth.portfolio_crowding_pct ?? '—'}%`}
                          >
                            {pHMeta.dot} {pHealth.score}
                          </span>
                        )}
                        <span className={`badge ${p.status === 'active' ? 'badge-done' : 'badge-cancelled'}`}>
                          {p.status === 'active' ? '运行中' : '已暂停'}
                        </span>
                      </div>
                    </div>
                    <div className="paper-card-metrics mono">
                      <span className={`paper-card-ret ${toneClass(p.total_return_pct)}`}>
                        {fmtPct(p.total_return_pct)}
                      </span>
                      <span className="text-muted">{fmtMoney(p.total_value)}</span>
                    </div>
                    <div className="paper-card-foot mono text-muted">
                      <span>本金 {Math.round((p.initial_cash || 100000) / 10000)}万 · 起始 {p.start_date}</span>
                      <span>{p.last_trade_date ? `截至 ${p.last_trade_date}` : '等待结算...'}</span>
                    </div>
                  </div>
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
              <div className="paper-control-info">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', minWidth: 0 }}>
                  <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>{detail.name}</h2>
                  <span
                    className="badge mono paper-version-badge"
                    title={detail.strategy_version || detail.strategy}
                  >
                    {detail.strategy_version || detail.strategy}
                  </span>
                  {health && (
                    <span className={`paper-health-pill is-${hMeta.cls} mono`}>
                      {hMeta.dot} {hMeta.label} {health.score}分
                    </span>
                  )}
                  {isPendingSettlement && (
                    <span className="badge badge-running mono">
                      <RefreshCw size={11} className="spin" style={{ marginRight: 4 }} />
                      等待 Mac mini 结算中...
                    </span>
                  )}
                  {computed.hasQuotes && (
                    <span className="badge badge-done mono">
                      LIVE 盘中行情 {quoteTime ? quoteTime.slice(11, 19) : ''}
                    </span>
                  )}
                </div>
                <div className="text-muted mono paper-meta-line" style={{ fontSize: 11.5, marginTop: 4 }}>
                  策略: {detail.strategy} · 基准: {detail.benchmark} · 区间: {detail.start_date} →{' '}
                  {detail.last_trade_date || '待结算'} · 初始本金 {fmtMoney(detail.initial_cash)}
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
                  重算结算
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => openEditModal(detail)}
                  title="编辑名称、初始本金、起始日期、跟踪策略或参数"
                >
                  <Pencil size={13} />
                  编辑
                </button>
                <button type="button" className="btn btn-sm" onClick={() => void handleTogglePause()}>
                  {detail.status === 'active' ? <Pause size={13} /> : <Play size={13} />}
                  {detail.status === 'active' ? '暂停' : '恢复'}
                </button>
                <button
                  type="button"
                  className="btn btn-sm paper-btn-danger"
                  onClick={() => void handleDelete(detail)}
                  title="删除模拟盘"
                >
                  <Trash2 size={13} />
                  删除
                </button>
              </div>
            </div>
          </div>

          {/* KPI Grid */}
          <div className="kpi-grid paper-kpi-grid">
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
              <div className="kpi-value mono text-down">{fmtPct(detail.max_drawdown_pct, false)}</div>
              <div className="kpi-sub mono">
                Shp0 {detail.sharpe_rf0?.toFixed(2) ?? '—'} · Shp4 {detail.sharpe_rf04?.toFixed(2) ?? '—'}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">单票最大权重 vs 硬顶</div>
              <div
                className={`kpi-value mono ${
                  computed.maxSingleWtPct > hardCapPct + 0.05 ? 'text-err' : 'text-ok'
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

          {/* Strategy Health & Crowding Monitor Panel */}
          <div className="panel" style={{ marginBottom: 14 }}>
            <div className="panel-header" style={{ flexWrap: 'wrap', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <HeartPulse size={15} className="text-accent" />
                <span className="panel-title">策略健康度与拥挤度监测</span>
              </div>
              <span className="text-muted mono" style={{ fontSize: 11.5 }}>
                运维风控与市场状态分开评估 · 市场指标仅展示，不影响健康灯或分数
              </span>
            </div>
            <div className="panel-body">
              {!health ? (
                <div className="text-muted mono" style={{ padding: 14, textAlign: 'center', fontSize: 12 }}>
                  点击上方「重算结算」后，Mac mini 将自动生成最新健康度与拥挤度体检报告。
                </div>
              ) : (
                <>
                  <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap', marginBottom: 12 }}>
                    <span className={`paper-health-pill is-${hMeta.cls}`}>
                      {hMeta.dot} 运维风控状态：{hMeta.label} · {health.score ?? '—'}/100
                    </span>
                    <span className={`paper-health-pill is-${health.regime_level === 'hot' ? 'red' : health.regime_level === 'warm' ? 'yellow' : 'green'}`}>
                      市场状态：{health.regime_label ?? '待重算'}
                    </span>
                    <span className="text-muted mono">体检基准日 {health.as_of || detail.last_trade_date || '—'}</span>
                  </div>
                  <MarketRegimeRadar
                    holdings={computed.rows.map((r) => ({
                      code: r.code,
                      name: r.name,
                      weight_pct: r.display_weight_pct,
                    }))}
                    cashPct={computed.cashPct}
                    health={health}
                    nextPreview={nextPreview}
                  />
                  <div className="paper-health-grid">
                    <div className={`paper-health-summary is-${hMeta.cls}`}>
                      <div style={{ fontWeight: 700 }}>运维与风控</div>
                      <ul className="paper-health-reasons">
                        {(health.ops_reasons?.length ? health.ops_reasons : health.reasons ?? []).map((r, idx) => <li key={idx}>{r}</li>)}
                      </ul>
                      {!!health.advisory_notes?.length && <>
                        <div className="text-muted">观察提示（不扣分）</div>
                        <ul className="paper-health-reasons">{health.advisory_notes.map((r, i) => <li key={i}>{r}</li>)}</ul>
                      </>}
                      <div style={{ fontWeight: 700, marginTop: 12 }}>市场观察（不影响健康灯）</div>
                      <ul className="paper-health-reasons">
                        {(health.regime_notes?.length ? health.regime_notes : ['暂无市场升温提示；缺值指标请等待样本积累']).map((r, i) => <li key={i}>{r}</li>)}
                      </ul>
                    </div>
                    <div className="paper-health-metrics">
                      <div className="paper-health-tile">
                        <div className="paper-health-tile-head">回撤预算 / 水下天数</div>
                        <div className="paper-health-tile-val mono">{healthNumber(health.dd_headroom_ratio)}x</div>
                        <div className="text-muted mono">当前 {healthNumber(health.current_dd_pct)}% / 参考 {healthNumber(health.ref_max_dd_pct)}%</div>
                        <div className="text-muted">连续水下 {health.current_uw_days ?? '—'} 交易日</div>
                      </div>
                      <div className="paper-health-tile">
                        <div className="paper-health-tile-head">实现波动率 / 参考波动率</div>
                        <div className="paper-health-tile-val mono">{healthNumber(health.vol_ratio)}x</div>
                        <div className="text-muted mono">60D {healthNumber(health.realized_60d_vol_pct)}% / 参考 {healthNumber(health.ref_ann_vol_pct)}%</div>
                      </div>
                      <div className="paper-health-tile">
                        <div className="paper-health-tile-head">加权分散度比 DR</div>
                        <div className="paper-health-tile-val mono">{healthNumber(health.diversification_ratio)}</div>
                        <div className="text-muted mono">自身历史分位 {healthNumber(health.dr_percentile, 1)}%</div>
                      </div>
                      <div className="paper-health-tile">
                        <div className="paper-health-tile-head">场内溢价暴露</div>
                        <div className="paper-health-tile-val mono">{healthNumber(health.weighted_premium_pct)}%</div>
                        <div className="text-muted mono">最高 {healthNumber(health.max_premium_pct)}% · {health.max_premium_code ?? '—'}</div>
                        <div className="text-muted">持仓覆盖 {healthNumber(health.premium_coverage_pct, 0)}%</div>
                      </div>
                      <div className="paper-health-tile">
                        <div className="paper-health-tile-head">自身成交额倍率（20d / 252d）</div>
                        <div className="paper-health-tile-val mono">{healthNumber(health.portfolio_vol_multiple)}x</div>
                        <div className="text-muted mono">单券最高 {healthNumber(health.max_vol_multiple)}x</div>
                        <div className="text-muted">持仓覆盖 {healthNumber(health.volume_coverage_pct, 0)}%</div>
                      </div>
                      <div className="paper-health-tile">
                        <div className="paper-health-tile-head">CUSUM / 滚动夏普</div>
                        <div style={{ fontWeight: 600, marginTop: 8 }}>
                          {health.cusum_available
                            ? `${health.cusum_alert ? '⚠️ 下行漂移' : '未触发漂移'} (${healthNumber(health.cusum_downward)})`
                            : '样本不足 (需≥60交易日)'}
                        </div>
                        <div className="text-muted">{health.cusum_available ? (health.cusum_mode === 'prior' ? '策略先验模式' : '双半样本模式') : '待样本积累后计算'}</div>
                        <div className="text-muted mono">60D Shp {healthNumber(health.rolling_60d_sharpe)} / 1Y Shp {healthNumber(health.rolling_1y_sharpe)}</div>
                      </div>
                    </div>
                  </div>
                  <div className="text-muted mono" style={{ fontSize: 11, marginTop: 10 }}>
                    旧篮子拥挤度 {healthNumber(health.portfolio_crowding_pct, 1)}% · 70%偏热 / 85%过热（仅展示） ·
                    相关性 {healthNumber(health.mean_pairwise_corr)}{health.corr_is_fallback ? '（参考篮子回退）' : ''} ·
                    吸收率 {healthNumber(health.absorption_ratio)} / Z {healthNumber(health.absorption_zscore)}
                  </div>
                  {!!health.holding_volumes?.length && <div className="text-muted mono" style={{ marginTop: 8, fontSize: 11 }}>
                    {health.holding_volumes.map(h => `${h.code} ${healthNumber(h.vol_multiple_20d_252d)}x`).join(' · ')}
                  </div>}

                  {/* Per-Holding Crowding Chips */}
                  {health.holding_crowding && health.holding_crowding.length > 0 && (
                    <div className="paper-crowd-holdings">
                      <div className="text-muted mono" style={{ fontSize: 11, marginBottom: 6 }}>
                        各持仓 504日成交额拥挤度分位（≥85% 过热，70–85% 偏热，&lt;70% 平稳；仅展示）：
                      </div>
                      <div className="paper-crowd-chips">
                        {health.holding_crowding.map((item) => (
                          <div key={item.code} className={`paper-crowd-chip is-${item.level}`}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                              <span style={{ fontWeight: 600, fontSize: 12 }}>{item.name}</span>
                              <span className={`mono crowd-text is-${item.level}`} style={{ fontWeight: 700, fontSize: 12 }}>
                                {item.crowding_pct.toFixed(1)}%
                              </span>
                            </div>
                            <div className="paper-crowd-track" style={{ marginTop: 4 }}>
                              <div
                                className={`paper-crowd-fill is-${item.level}`}
                                style={{ width: `${Math.min(100, Math.max(0, item.crowding_pct))}%` }}
                              />
                            </div>
                            <div className="text-muted mono" style={{ fontSize: 10, marginTop: 3 }}>
                              {item.code} · 仓位 {item.weight_pct.toFixed(1)}%
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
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

          {/* Next-Trading-Day 09:30 Rebalance Order Ticket (100% JoinQuant-Independent Live Execution) */}
          <div
            className="panel"
            style={{
              marginBottom: 14,
              borderColor:
                previewGuard.copyBlocked || previewGuard.hasRejectedOrders
                  ? 'rgba(245, 158, 11, 0.45)'
                  : undefined,
            }}
          >
            <div className="panel-header" style={{ flexWrap: 'wrap', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <ClipboardList size={15} className="text-accent" />
                <span className="panel-title">
                  下个交易日 09:30 预估调仓指令单
                  {nextPreview?.next_trade_date ? ` (${nextPreview.next_trade_date})` : ''}
                </span>
                {nextPreview?.calendar_verified === true && (
                  <span
                    className="badge badge-done mono"
                    style={{ fontSize: 10.5 }}
                    title={`交易日历来源：${nextPreview.calendar_source || 'official_sse'}`}
                  >
                    已核验节假日
                  </span>
                )}
                {previewGuard.isCalendarUnverified && (
                  <span className="badge badge-failed mono" style={{ fontSize: 10.5 }}>
                    未校验节假日
                  </span>
                )}
                {previewGuard.draftStage === 'final_t_nav' && (
                  <span
                    className="badge badge-done mono"
                    style={{ fontSize: 10.5 }}
                    title={`境内ETF净值截至 ${dataIndep?.oldest_domestic_nav_date || dataIndep?.latest_domestic_nav_date || '—'}（最旧）；QDII净值截至 ${dataIndep?.oldest_qdii_nav_date || dataIndep?.latest_qdii_nav_date || '—'}（T-1/T-2属正常跨时区滞后）`}
                  >
                    21:30 终稿 · 境内净值 {dataIndep?.oldest_domestic_nav_date || dataIndep?.latest_nav_date}
                    {dataIndep?.oldest_qdii_nav_date ? ` / QDII ${dataIndep.oldest_qdii_nav_date}` : ''}
                  </span>
                )}
                {previewGuard.draftStage === 'preliminary_t1_nav' && (
                  <span
                    className="badge mono"
                    style={{
                      fontSize: 10.5,
                      background: 'rgba(245, 158, 11, 0.14)',
                      color: '#fbbf24',
                      border: '1px solid rgba(245, 158, 11, 0.35)',
                    }}
                    title={`16:45 初稿使用 T-1 官方净值；待 21:30 晚间自动同步最新净值后刷新为终稿。境内最旧：${dataIndep?.oldest_domestic_nav_date || '—'}，QDII最旧：${dataIndep?.oldest_qdii_nav_date || '—'}`}
                  >
                    16:45 初稿 (T-1净值) · 最旧 {dataIndep?.oldest_nav_date || dataIndep?.latest_nav_date || '—'}
                  </span>
                )}
                {previewGuard.isDataDegraded && (
                  <span
                    className="badge badge-failed mono"
                    style={{ fontSize: 10.5 }}
                    title={`data_health.status = ${dataIndep?.status}`}
                  >
                    数据源降级
                  </span>
                )}
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                {nextPreview?.signal_logs && nextPreview.signal_logs.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setShowPreviewLogs((v) => !v)}
                  >
                    {showPreviewLogs ? '隐藏信号日志' : `信号日志 (${nextPreview.signal_logs.length})`}
                  </button>
                )}
                {nextPreview && nextPreview.orders.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    disabled={previewGuard.copyBlocked}
                    title={
                      previewGuard.copyBlocked
                        ? `已拦截复制：${previewGuard.blockReasons.join('；')}`
                        : '复制先卖后买调仓指令单（含跳空重算与停牌/除权核对提示）'
                    }
                    onClick={() => {
                      if (previewGuard.copyBlocked) return;
                      const stageTxt =
                        previewGuard.draftStage === 'final_t_nav'
                          ? '21:30终稿(含T日境内净值)'
                          : '16:45初稿(T-1净值,待21:30刷新)';
                      const lines = [
                        `[${detail.name}] ${nextPreview.next_trade_date || ''} 09:30 预估调仓单（${stageTxt} · 基于 ${nextPreview.signal_based_on || ''} 收盘）`,
                        ...nextPreview.orders.map((o, idx) => {
                          const riskTag =
                            o.risk_flags && o.risk_flags.length > 0
                              ? ` [⚠️ ${o.risk_flags.join(',')}]`
                              : '';
                          return `${idx + 1}. ${o.side === 'sell' ? '卖出' : '买入'} ${o.name}(${o.code}) 目标金额 ${fmtMoney(o.est_amount)} | 参考 ${o.shares}股(${fmtSharesLots(o.shares)}) @T收${o.ref_price.toFixed(3)} [${o.cur_weight_pct.toFixed(1)}% -> ${o.target_weight_pct.toFixed(1)}%]${riskTag}`;
                        }),
                        `提示：${nextPreview.execution_disclaimer || '参考价为T日收盘价，09:30若开盘跳空请按[目标金额÷实际开盘价]向下取整100股下单；开盘前请复核停复牌、涨跌停及除权公告。'}`,
                      ];
                      if (typeof navigator !== 'undefined' && navigator.clipboard) {
                        void navigator.clipboard.writeText(lines.join('\n')).then(() => {
                          setCopiedTicket(true);
                          window.setTimeout(() => setCopiedTicket(false), 2000);
                        });
                      }
                    }}
                  >
                    {copiedTicket ? <ClipboardCheck size={13} /> : <ClipboardList size={13} />}
                    {previewGuard.copyBlocked
                      ? '已拦截复制'
                      : copiedTicket
                        ? '已复制指令单'
                        : '复制调仓清单'}
                  </button>
                )}
              </div>
            </div>
            <div className="panel-body">
              {previewGuard.blockReasons.length > 0 && (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 8,
                    padding: '9px 12px',
                    marginBottom: 10,
                    borderRadius: 6,
                    background: 'rgba(245, 158, 11, 0.12)',
                    border: '1px solid rgba(245, 158, 11, 0.35)',
                    color: '#fbbf24',
                    fontSize: 12,
                  }}
                >
                  <AlertTriangle size={15} style={{ flexShrink: 0, marginTop: 1 }} />
                  <div>
                    <strong>实盘防呆警示（已禁用一键复制）：</strong>
                    {previewGuard.blockReasons.join('；')}
                  </div>
                </div>
              )}

              {nextPreview?.warnings && nextPreview.warnings.length > 0 && (
                <div
                  className="mono"
                  style={{
                    padding: '8px 12px',
                    marginBottom: 10,
                    borderRadius: 6,
                    background: 'rgba(245, 158, 11, 0.08)',
                    border: '1px solid rgba(245, 158, 11, 0.25)',
                    color: '#fcd34d',
                    fontSize: 11.5,
                    lineHeight: 1.55,
                  }}
                >
                  {nextPreview.warnings.map((w, i) => (
                    <div key={i}>⚠ {w}</div>
                  ))}
                </div>
              )}

              {!nextPreview ? (
                <div className="text-muted mono" style={{ fontSize: 12, textAlign: 'center', padding: 12 }}>
                  点击上方「重算结算」（或待每日 16:45 / 21:30 自动结算）后，自动生成下一交易日 09:30 精确调仓指令单。
                </div>
              ) : nextPreview.error ? (
                <div className="error-banner" style={{ borderRadius: 6 }}>
                  <AlertTriangle size={14} />
                  <span>预演异常：{nextPreview.error}</span>
                </div>
              ) : nextPreview.orders.length === 0 && previewGuard.hasRejectedOrders ? (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    flexWrap: 'wrap',
                    gap: 10,
                    padding: '10px 14px',
                    borderRadius: 8,
                    background: 'rgba(245, 158, 11, 0.10)',
                    border: '1px solid rgba(245, 158, 11, 0.38)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                    <AlertTriangle size={16} style={{ color: '#fbbf24', flexShrink: 0, marginTop: 2 }} />
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 13.5, color: '#fbbf24' }}>
                        有 {previewGuard.rejectedCount} 笔委托在预演中被拦截（非正常零交易）
                      </div>
                      <div className="text-muted mono" style={{ fontSize: 11.5, marginTop: 3 }}>
                        {(nextPreview.rejected_orders || [])
                          .map((r) => `${r.name}(${r.code}) ${r.side}:${r.reason}`)
                          .join(' · ') || '请展开信号日志核查停牌/涨跌停/资金受限原因'}
                      </div>
                    </div>
                  </div>
                  <span className="badge badge-failed mono">BLOCKED // 需人工复核</span>
                </div>
              ) : nextPreview.orders.length === 0 ? (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    flexWrap: 'wrap',
                    gap: 10,
                    padding: '10px 14px',
                    borderRadius: 8,
                    background: previewGuard.copyBlocked
                      ? 'rgba(245, 158, 11, 0.08)'
                      : 'rgba(16, 185, 129, 0.08)',
                    border: previewGuard.copyBlocked
                      ? '1px solid rgba(245, 158, 11, 0.32)'
                      : '1px solid rgba(52, 211, 153, 0.28)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    {previewGuard.copyBlocked ? (
                      <AlertTriangle size={16} style={{ color: '#fbbf24', flexShrink: 0 }} />
                    ) : (
                      <CheckCircle2 size={16} style={{ color: '#34d399', flexShrink: 0 }} />
                    )}
                    <div>
                      <div
                        style={{
                          fontWeight: 700,
                          fontSize: 13.5,
                          color: previewGuard.copyBlocked ? '#fbbf24' : '#34d399',
                        }}
                      >
                        下个交易日 ({nextPreview.next_trade_date} 09:30) 预计无需调仓
                      </div>
                      <div className="text-muted mono" style={{ fontSize: 11.5, marginTop: 2 }}>
                        基于 {nextPreview.signal_based_on} 收盘信号，保持当前 {computed.rows.length} 只持仓不变（开盘仍需复核临时停牌/分红公告）
                      </div>
                    </div>
                  </div>
                  <span className={`badge ${previewGuard.copyBlocked ? 'badge-failed' : 'badge-done'} mono`}>
                    {previewGuard.copyBlocked ? 'STALE // 请先刷新' : 'HOLD // 零交易'}
                  </span>
                </div>
              ) : (
                <>
                  <div
                    className="text-muted mono"
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: 8,
                      fontSize: 11.5,
                      marginBottom: 10,
                    }}
                  >
                    <span>
                      {nextPreview.execution_disclaimer ||
                        `信号基准日 ${nextPreview.signal_based_on} 收盘 · 按「先卖后买」排序；若次日开盘跳空，请以「目标金额 ÷ 实际开盘价」重算手数`}
                    </span>
                    <span>
                      预计卖出 <strong style={{ color: 'var(--trade-sell)' }}>{fmtMoney(nextPreview.est_sell_amount)}</strong> · 预计买入{' '}
                      <strong style={{ color: 'var(--trade-buy)' }}>{fmtMoney(nextPreview.est_buy_amount)}</strong>
                    </span>
                  </div>
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>顺序</th>
                          <th>方向</th>
                          <th>标的</th>
                          <th style={{ textAlign: 'right' }}>预估金额 (优先)</th>
                          <th style={{ textAlign: 'right' }}>参考股数 (按T日收盘)</th>
                          <th style={{ textAlign: 'right' }}>T日收盘参考价</th>
                          <th style={{ textAlign: 'right' }}>现权重 → 成交后权重</th>
                        </tr>
                      </thead>
                      <tbody>
                        {nextPreview.orders.map((o, idx) => {
                          const postWt = o.post_trade_weight_pct ?? o.target_weight_pct;
                          const stratWt = o.strategy_target_weight_pct;
                          const showStratDiff =
                            typeof stratWt === 'number' && Math.abs(stratWt - postWt) >= 0.6;
                          return (
                            <tr key={`${o.side}_${o.code}_${idx}`}>
                              <td className="mono text-muted">#{idx + 1}</td>
                              <td>
                                <span
                                  className={`badge ${o.side === 'buy' ? 'badge-buy' : 'badge-sell'}`}
                                  style={{ fontSize: 11 }}
                                >
                                  {o.side === 'buy' ? '买入' : '卖出'}
                                </span>
                              </td>
                              <td>
                                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
                                  <span>{o.name}</span>
                                  {(o.risk_flags || []).map((rf) => (
                                    <span
                                      key={rf}
                                      className="badge mono"
                                      style={{
                                        fontSize: 9.5,
                                        padding: '1px 5px',
                                        background: 'rgba(245, 158, 11, 0.16)',
                                        color: '#fbbf24',
                                        border: '1px solid rgba(245, 158, 11, 0.35)',
                                      }}
                                    >
                                      {rf === 't_day_limit_up'
                                        ? 'T日涨停·开盘复核'
                                        : rf === 't_day_limit_down'
                                          ? 'T日跌停·开盘复核'
                                          : rf === 't_day_paused'
                                            ? 'T日停牌·开盘复核'
                                            : rf === 'odd_lot_shares'
                                              ? '含零股'
                                              : rf}
                                    </span>
                                  ))}
                                </div>
                                <div className="mono text-muted" style={{ fontSize: 11 }}>
                                  {o.code}
                                </div>
                              </td>
                              <td className="mono" style={{ textAlign: 'right', fontWeight: 700 }}>
                                {fmtMoney(o.est_amount)}
                              </td>
                              <td className="mono" style={{ textAlign: 'right', fontWeight: 600 }}>
                                {o.shares.toLocaleString()}{' '}
                                <span className="text-muted" style={{ fontWeight: 400 }}>
                                  ({fmtSharesLots(o.shares)})
                                </span>
                              </td>
                              <td className="mono" style={{ textAlign: 'right' }}>
                                {o.ref_price.toFixed(3)}
                              </td>
                              <td className="mono" style={{ textAlign: 'right' }}>
                                <span className="text-muted">{o.cur_weight_pct.toFixed(1)}%</span> →{' '}
                                <span className="text-accent" style={{ fontWeight: 600 }}>
                                  {postWt.toFixed(1)}%
                                </span>
                                {showStratDiff && (
                                  <div className="text-muted" style={{ fontSize: 10 }}>
                                    策略理论目标 {stratWt.toFixed(1)}%
                                  </div>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </>
              )}

              {showPreviewLogs && nextPreview?.signal_logs && nextPreview.signal_logs.length > 0 && (
                <pre
                  className="mono"
                  style={{
                    marginTop: 10,
                    marginBottom: 0,
                    padding: '10px 12px',
                    borderRadius: 6,
                    background: 'rgba(5, 9, 17, 0.85)',
                    border: '1px solid var(--border)',
                    fontSize: 11,
                    lineHeight: 1.5,
                    color: '#cbd5e1',
                    maxHeight: 200,
                    overflow: 'auto',
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  {nextPreview.signal_logs.join('\n')}
                </pre>
              )}
            </div>
          </div>

          {/* Real Brokerage Account Reconciler & 100-Share Delta Order Calculator */}
          <RealAccountReconciler
            portfolio={detail}
            nextPreview={nextPreview}
            quotes={quotes}
            copyBlocked={previewGuard.copyBlocked}
            blockReasons={previewGuard.blockReasons}
            draftStage={previewGuard.draftStage}
            onExtraCodesChange={handleExtraCodesChange}
          />

          {/* Current Holdings Table (with 28% Hard-Cap Visual Bar + Crowding + Live Intraday Overlay) */}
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
                        <th style={{ textAlign: 'right' }}>拥挤度</th>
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
                        display_crowding_pct: number | null;
                      }) => {
                        const barWidth = Math.min(100, (h.display_weight_pct / 35) * 100);
                        const capMarkerLeft = Math.min(100, (hardCapPct / 35) * 100);
                        const rowCrowd = crowdingLevelMeta(h.display_crowding_pct);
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
                            <td className="mono" style={{ textAlign: 'right' }}>
                              {h.display_crowding_pct != null ? (
                                <span className={`crowd-text is-${rowCrowd.cls}`}>
                                  {h.display_crowding_pct.toFixed(0)}%
                                </span>
                              ) : (
                                <span className="text-muted">—</span>
                              )}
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
                                <span className={h.display_over_cap ? 'text-err' : ''}>
                                  {h.display_weight_pct.toFixed(2)}%
                                </span>
                                {h.display_over_cap && (
                                  <span className="text-err" style={{ fontSize: 10.5 }}>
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
                <div style={{ display: 'flex', gap: 6 }}>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => openEditModal(detail)}
                  >
                    <Pencil size={12} />
                    修改参数
                  </button>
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
                                className={`badge ${t.side === 'buy' ? 'badge-buy' : 'badge-sell'}`}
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

      {/* Unified Create / Edit Paper Portfolio Drawer */}
      {modalMode && (
        <div className="modal-backdrop" onClick={() => setModalMode(null)}>
          <div className="drawer" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 520 }}>
            <div className="drawer-header">
              <div>
                <div className="panel-title">
                  {modalMode === 'edit' ? '编辑模拟盘配置' : '新建影子模拟盘'}
                </div>
                <div className="text-muted" style={{ fontSize: 12 }}>
                  {modalMode === 'edit'
                    ? '修改本金、起始日期、策略或参数后，保存即自动触发 Mac mini 秒级重算结算'
                    : '基于 Mac mini 每日追更数据库自动跟踪净值、持仓与健康/拥挤度'}
                </div>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setModalMode(null)}>
                <X size={15} />
              </button>
            </div>
            <form className="drawer-body" onSubmit={handleModalSubmit}>
              {modalMode === 'create' && (
                <div style={{ display: 'flex', gap: 8, marginBottom: 14, flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => {
                      setFormName('TriLeg V1.2.1 Agg 激进实盘影子 (10万)');
                      setFormStrategy(
                        'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_agg_jq_standalone.py',
                      );
                      setFormBenchmark('000300.XSHG');
                      setFormInitialCash('100000');
                    }}
                  >
                    快填：V1.2.1 Agg (10万)
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => {
                      setFormName('TriLeg V1.2.1 Safe 保守实盘影子 (10万)');
                      setFormStrategy(
                        'track2_research/ideas/006_trileg_etf_live/trileg_etf_v1.2.1_safe_jq_standalone.py',
                      );
                      setFormBenchmark('000300.XSHG');
                      setFormInitialCash('100000');
                    }}
                  >
                    快填：V1.2.1 Safe (10万)
                  </button>
                </div>
              )}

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
                  <div style={{ display: 'flex', gap: 5, marginTop: 6, flexWrap: 'wrap' }}>
                    {[50000, 100000, 200000, 250000, 500000].map((amt) => (
                      <button
                        key={amt}
                        type="button"
                        className={`btn btn-sm mono ${Number(formInitialCash) === amt ? 'btn-primary' : ''}`}
                        style={{ padding: '2px 7px', fontSize: 11, minHeight: 24 }}
                        onClick={() => setFormInitialCash(String(amt))}
                      >
                        {amt / 10000}万
                      </button>
                    ))}
                  </div>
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
                  rows={4}
                  value={formParamsText}
                  onChange={(e) => setFormParamsText(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 16 }}>
                <button type="button" className="btn" onClick={() => setModalMode(null)}>
                  取消
                </button>
                <button type="submit" className="btn btn-primary" disabled={formSubmitting}>
                  {formSubmitting
                    ? '提交中...'
                    : modalMode === 'edit'
                      ? '保存并触发重算'
                      : '创建并立即结算'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
