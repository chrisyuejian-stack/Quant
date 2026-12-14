import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calculator,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  ClipboardList,
  Download,
  Plus,
  RotateCcw,
  Trash2,
} from 'lucide-react';
import type { LiveQuote, NextOpenPreview, PaperPortfolio } from '../types';
import {
  computeRealAccountReconcile,
  formatLotsLabel,
  normalizeEtfCode,
  type ReconcileHoldingInput,
  type ReconcilePriceInfo,
} from '../utils/reconcile';

interface PersistedRealAccount {
  availableCash: string;
  holdings: Array<{ code: string; shares: string; manualPrice?: string; name?: string }>;
  weightMode: 'strategy' | 'simulated';
  minTradeYuan: number;
  cashReservePct: number;
}

interface RealAccountReconcilerProps {
  portfolio: PaperPortfolio;
  nextPreview: NextOpenPreview | null;
  quotes: Record<string, LiveQuote>;
  copyBlocked: boolean;
  blockReasons: string[];
  draftStage: string;
  onExtraCodesChange?: (codes: string[]) => void;
}

const STORAGE_PREFIX = 'quant_real_reconcile_v1:';

function fmtMoney(v: number): string {
  if (!Number.isFinite(v)) return '—';
  return `¥${v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function loadSaved(portfolioId: string): PersistedRealAccount | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(`${STORAGE_PREFIX}${portfolioId}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedRealAccount>;
    if (!parsed || typeof parsed !== 'object') return null;
    return {
      availableCash: typeof parsed.availableCash === 'string' ? parsed.availableCash : '',
      holdings: Array.isArray(parsed.holdings) ? parsed.holdings : [],
      weightMode: parsed.weightMode === 'simulated' ? 'simulated' : 'strategy',
      minTradeYuan: Number.isFinite(Number(parsed.minTradeYuan)) ? Number(parsed.minTradeYuan) : 1000,
      cashReservePct: Number.isFinite(Number(parsed.cashReservePct)) ? Number(parsed.cashReservePct) : 0.5,
    };
  } catch {
    return null;
  }
}

export function RealAccountReconciler({
  portfolio,
  nextPreview,
  quotes,
  copyBlocked,
  blockReasons,
  draftStage,
  onExtraCodesChange,
}: RealAccountReconcilerProps) {
  const pid = portfolio.portfolio_id;
  const savedInit = useMemo(() => loadSaved(pid), [pid]);

  const [expanded, setExpanded] = useState<boolean>(() =>
    Boolean(savedInit && (Number(savedInit.availableCash) > 0 || savedInit.holdings.length > 0)),
  );
  const [availableCash, setAvailableCash] = useState<string>(savedInit?.availableCash ?? '');
  const [holdings, setHoldings] = useState<
    Array<{ code: string; shares: string; manualPrice?: string; name?: string }>
  >(savedInit?.holdings ?? []);
  const [weightMode, setWeightMode] = useState<'strategy' | 'simulated'>(
    savedInit?.weightMode ?? 'strategy',
  );
  const [minTradeYuan, setMinTradeYuan] = useState<number>(savedInit?.minTradeYuan ?? 1000);
  const [cashReservePct, setCashReservePct] = useState<number>(savedInit?.cashReservePct ?? 0.5);

  const [newCode, setNewCode] = useState('');
  const [newShares, setNewShares] = useState('');
  const [showHoldRows, setShowHoldRows] = useState(false);
  const [copied, setCopied] = useState(false);

  // Reload persisted real holdings when switching between Safe / Agg portfolios
  useEffect(() => {
    const s = loadSaved(pid);
    setAvailableCash(s?.availableCash ?? '');
    setHoldings(s?.holdings ?? []);
    setWeightMode(s?.weightMode ?? 'strategy');
    setMinTradeYuan(s?.minTradeYuan ?? 1000);
    setCashReservePct(s?.cashReservePct ?? 0.5);
    setExpanded(Boolean(s && (Number(s.availableCash) > 0 || s.holdings.length > 0)));
    setCopied(false);
  }, [pid]);

  // Persist changes to localStorage
  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      const payload: PersistedRealAccount = {
        availableCash,
        holdings,
        weightMode,
        minTradeYuan,
        cashReservePct,
      };
      window.localStorage.setItem(`${STORAGE_PREFIX}${pid}`, JSON.stringify(payload));
    } catch {
      // Ignore storage quota errors
    }
  }, [pid, availableCash, holdings, weightMode, minTradeYuan, cashReservePct]);

  // Notify parent PaperView about extra codes so Tencent live quotes fetch them too
  useEffect(() => {
    if (!onExtraCodesChange) return;
    const extra = new Set<string>();
    for (const h of holdings) {
      const c = normalizeEtfCode(h.code);
      if (c) extra.add(c);
    }
    for (const c of Object.keys(nextPreview?.strategy_target_weights || {})) {
      const nc = normalizeEtfCode(c);
      if (nc) extra.add(nc);
    }
    for (const c of Object.keys(nextPreview?.target_weights || {})) {
      const nc = normalizeEtfCode(c);
      if (nc) extra.add(nc);
    }
    onExtraCodesChange(Array.from(extra));
  }, [holdings, nextPreview, onExtraCodesChange]);

  // Build target weights map
  const hasStrategyTargets = Boolean(
    nextPreview?.strategy_target_weights && Object.keys(nextPreview.strategy_target_weights).length > 0,
  );
  const hasSimTargets = Boolean(
    nextPreview?.target_weights && Object.keys(nextPreview.target_weights).length > 0,
  );

  const effectiveTargetWeights = useMemo<Record<string, number>>(() => {
    if (weightMode === 'strategy' && hasStrategyTargets) {
      return nextPreview!.strategy_target_weights!;
    }
    if (weightMode === 'simulated' && hasSimTargets) {
      return nextPreview!.target_weights!;
    }
    if (hasStrategyTargets) return nextPreview!.strategy_target_weights!;
    if (hasSimTargets) return nextPreview!.target_weights!;
    const fallback: Record<string, number> = {};
    for (const h of portfolio.holdings || []) {
      if (h.weight_pct > 0) fallback[h.code] = h.weight_pct;
    }
    return fallback;
  }, [weightMode, hasStrategyTargets, hasSimTargets, nextPreview, portfolio.holdings]);

  // Build unified price & name lookup (live Tencent quote > preview order ref_price > shadow holding close > manual)
  const priceMap = useMemo<Record<string, ReconcilePriceInfo>>(() => {
    const map: Record<string, ReconcilePriceInfo> = {};
    for (const h of portfolio.holdings || []) {
      const c = normalizeEtfCode(h.code);
      if (c && h.last_price > 0) {
        map[c] = { price: h.last_price, name: h.name, source: 'close' };
      }
    }
    for (const o of nextPreview?.orders || []) {
      const c = normalizeEtfCode(o.code);
      if (c && o.ref_price > 0 && !map[c]) {
        map[c] = { price: o.ref_price, name: o.name, source: 'close' };
      }
    }
    for (const [rawCode, q] of Object.entries(quotes || {})) {
      const c = normalizeEtfCode(rawCode);
      if (c && q && Number.isFinite(q.price) && q.price > 0) {
        map[c] = {
          price: q.price,
          name: q.name || map[c]?.name || c,
          source: 'live',
        };
      }
    }
    for (const h of holdings) {
      const c = normalizeEtfCode(h.code);
      const mp = Number(h.manualPrice);
      if (c && Number.isFinite(mp) && mp > 0 && !map[c]) {
        map[c] = { price: mp, name: h.name || c, source: 'manual' };
      }
    }
    return map;
  }, [portfolio.holdings, nextPreview?.orders, quotes, holdings]);

  const parsedInputs = useMemo<ReconcileHoldingInput[]>(
    () =>
      holdings
        .map((h) => ({
          code: normalizeEtfCode(h.code),
          name: h.name,
          shares: Math.max(0, Math.round(Number(h.shares) || 0)),
          manualPrice: Number(h.manualPrice) > 0 ? Number(h.manualPrice) : undefined,
        }))
        .filter((h) => Boolean(h.code)),
    [holdings],
  );

  const parsedCash = Math.max(0, Number(availableCash) || 0);
  const hasRealInput = parsedCash > 0 || parsedInputs.some((h) => h.shares > 0);

  const result = useMemo(
    () =>
      computeRealAccountReconcile({
        availableCash: parsedCash,
        actualHoldings: parsedInputs,
        targetWeightsPct: effectiveTargetWeights,
        priceMap,
        minTradeYuan,
        cashReservePct,
      }),
    [parsedCash, parsedInputs, effectiveTargetWeights, priceMap, minTradeYuan, cashReservePct],
  );

  function importFromShadow(scaleToCapital?: number) {
    const shadowTotal = Math.max(1, portfolio.total_value || portfolio.initial_cash || 100000);
    const ratio = scaleToCapital && scaleToCapital > 0 ? scaleToCapital / shadowTotal : 1.0;
    const imported = (portfolio.holdings || []).map((h) => {
      const scaledShares =
        ratio === 1.0 ? Math.round(h.shares) : Math.floor((h.shares * ratio) / 100) * 100;
      return {
        code: h.code,
        name: h.name,
        shares: String(scaledShares),
      };
    });
    // Ensure target codes also appear as editable 0-share rows if not held yet? Keep imported clean to held codes!
    const importedVal = imported.reduce((acc, item) => {
      const p = priceMap[item.code]?.price ?? 0;
      return acc + (Number(item.shares) || 0) * p;
    }, 0);
    const nextCash =
      scaleToCapital && scaleToCapital > 0
        ? Math.max(0, Math.round(scaleToCapital - importedVal))
        : Math.max(0, Math.round(portfolio.cash || 0));
    setHoldings(imported);
    setAvailableCash(String(nextCash));
    setExpanded(true);
  }

  function handleAddHolding() {
    const code = normalizeEtfCode(newCode);
    const sharesNum = Math.max(0, Math.round(Number(newShares) || 0));
    if (!code) return;
    setHoldings((prev) => {
      const idx = prev.findIndex((x) => normalizeEtfCode(x.code) === code);
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = { ...next[idx], shares: String(sharesNum) };
        return next;
      }
      return [...prev, { code, shares: String(sharesNum), name: priceMap[code]?.name }];
    });
    setNewCode('');
    setNewShares('');
  }

  function handleUpdateRow(code: string, field: 'shares' | 'manualPrice', value: string) {
    setHoldings((prev) => {
      const idx = prev.findIndex((x) => normalizeEtfCode(x.code) === code);
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = { ...next[idx], [field]: value };
        return next;
      }
      return [
        ...prev,
        {
          code,
          shares: field === 'shares' ? value : '0',
          manualPrice: field === 'manualPrice' ? value : undefined,
          name: priceMap[code]?.name,
        },
      ];
    });
  }

  function handleRemoveHolding(code: string) {
    setHoldings((prev) => prev.filter((x) => normalizeEtfCode(x.code) !== code));
  }

  function handleReset() {
    setAvailableCash('');
    setHoldings([]);
    setCopied(false);
  }

  function handleCopyTicket() {
    if (copyBlocked || !result.actionableOrders.length) return;
    const modeLabel = weightMode === 'strategy' ? '策略理论目标权重' : '模拟盘成交后权重';
    const stageTxt =
      draftStage === 'final_t_nav' ? '21:30终稿' : '16:45初稿(待21:30终稿复核)';
    const lines = [
      `[${portfolio.name} · 实盘差额下单单] ${nextPreview?.next_trade_date || ''} 09:30 (${stageTxt} · 对齐${modeLabel})`,
      `实盘总资产 ${fmtMoney(result.totalEquity)}（现金 ${fmtMoney(result.actualCash)} + 持仓 ${fmtMoney(result.actualHoldingsValue)}）| 最小下单额 ¥${minTradeYuan} | 安全垫 ${cashReservePct}%`,
      ...result.actionableOrders.map((o, idx) => {
        const sideTxt = o.action === 'sell' ? (o.isFullExit ? '清仓卖出' : '卖出') : '买入';
        const absSh = Math.abs(o.deltaShares);
        const pxTxt = o.price !== null ? `${o.price.toFixed(3)}(${o.priceSource === 'live' ? '实' : o.priceSource === 'manual' ? '手' : '收'})` : '—';
        return `${idx + 1}. ${sideTxt} ${o.name}(${o.code}) ${absSh}股(${formatLotsLabel(absSh)}) 约 ${fmtMoney(o.estAmount)} @${pxTxt} [${o.actualWeightPct.toFixed(1)}% -> ${o.postWeightPct.toFixed(1)}%, 目标${o.targetWeightPct.toFixed(1)}%]`;
      }),
      `预计总卖出 ${fmtMoney(result.estSellTotal)} | 预计总买入 ${fmtMoney(result.estBuyTotal)} | 调后预估现金 ${fmtMoney(result.estEndingCash)} (${result.estEndingCashPct.toFixed(1)}%)`,
      '执行顺序：先全部卖出回笼资金，再按顺序买入；09:30 若开盘跳空，按 [目标差额÷实际开盘价] 向下取整 100 股下单。',
    ];
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      void navigator.clipboard.writeText(lines.join('\n')).then(() => {
        setCopied(true);
        window.setTimeout(() => setCopied(false), 2000);
      });
    }
  }

  // Build union rows for editable holdings editor: all user-held codes + target codes
  const editableCodes = useMemo(() => {
    const s = new Set<string>();
    for (const h of holdings) {
      const c = normalizeEtfCode(h.code);
      if (c) s.add(c);
    }
    for (const c of Object.keys(effectiveTargetWeights)) {
      const nc = normalizeEtfCode(c);
      if (nc) s.add(nc);
    }
    return Array.from(s).sort((a, b) => (effectiveTargetWeights[b] || 0) - (effectiveTargetWeights[a] || 0));
  }, [holdings, effectiveTargetWeights]);

  const holdingInputLookup = useMemo(() => {
    const m = new Map<string, { shares: string; manualPrice?: string }>();
    for (const h of holdings) {
      const c = normalizeEtfCode(h.code);
      if (c) m.set(c, { shares: h.shares, manualPrice: h.manualPrice });
    }
    return m;
  }, [holdings]);

  const displayedRows = showHoldRows
    ? result.rows
    : result.rows.filter((r) => r.action !== 'hold');

  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <div
        className="panel-header"
        style={{ cursor: 'pointer', flexWrap: 'wrap', gap: 8 }}
        onClick={() => setExpanded((v) => !v)}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          {expanded ? <ChevronDown size={15} className="text-muted" /> : <ChevronRight size={15} className="text-muted" />}
          <Calculator size={15} className="text-accent" />
          <span className="panel-title">实盘持仓对账 / 差额下单器</span>
          {hasRealInput ? (
            <>
              <span className="badge mono" style={{ fontSize: 10.5 }}>
                实盘总资产 {fmtMoney(result.totalEquity)}
              </span>
              <span
                className={`badge mono ${result.oneWayDriftPct > 5 ? 'badge-failed' : 'badge-done'}`}
                style={{ fontSize: 10.5 }}
              >
                单边偏离 {result.oneWayDriftPct.toFixed(1)}%
              </span>
              <span className="badge mono" style={{ fontSize: 10.5 }}>
                {result.actionableOrders.length > 0
                  ? `${result.actionableOrders.length} 笔差额单`
                  : '无需调仓 (HOLD)'}
              </span>
            </>
          ) : (
            <span className="text-muted mono" style={{ fontSize: 11 }}>
              输入你的券商可用现金与实持股数，自动算 100 股整手先卖后买差额单（仅存本机浏览器）
            </span>
          )}
        </div>
        <span className="text-muted mono" style={{ fontSize: 11 }}>
          {expanded ? '收起' : '展开配置'}
        </span>
      </div>

      {expanded && (
        <div className="panel-body">
          {/* Quick toolbar */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: 8,
              marginBottom: 12,
              paddingBottom: 10,
              borderBottom: '1px solid var(--border-subtle, rgba(148,163,184,0.14))',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => importFromShadow()}
                title="按 1:1 复制当前影子模拟盘的现金和持仓股数作为起点"
              >
                <Download size={12} />
                导入模拟盘持仓
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  setHoldings([]);
                  if (!availableCash || Number(availableCash) <= 0) setAvailableCash('250000');
                }}
                title="清空持仓，仅按可用现金生成首日建仓清单"
              >
                空仓新开建仓
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={handleReset}
                title="清空本机保存的该模拟盘实盘持仓记录"
              >
                <RotateCcw size={12} />
                清空
              </button>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', fontSize: 11.5 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <span className="text-muted">对齐基准:</span>
                <select
                  value={weightMode}
                  onChange={(e) => setWeightMode(e.target.value as 'strategy' | 'simulated')}
                  style={{
                    background: 'var(--bg-elevated, #0f172a)',
                    color: 'var(--text-primary, #e2e8f0)',
                    border: '1px solid var(--border-subtle, rgba(148,163,184,0.25))',
                    borderRadius: 4,
                    padding: '3px 6px',
                    fontSize: 11.5,
                  }}
                >
                  <option value="strategy" disabled={!hasStrategyTargets}>
                    策略理论目标权重（推荐）
                  </option>
                  <option value="simulated" disabled={!hasSimTargets}>
                    模拟盘成交后权重
                  </option>
                </select>
              </label>

              <label style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <span className="text-muted">防碎片门槛:</span>
                <select
                  value={minTradeYuan}
                  onChange={(e) => setMinTradeYuan(Number(e.target.value))}
                  style={{
                    background: 'var(--bg-elevated, #0f172a)',
                    color: 'var(--text-primary, #e2e8f0)',
                    border: '1px solid var(--border-subtle, rgba(148,163,184,0.25))',
                    borderRadius: 4,
                    padding: '3px 6px',
                    fontSize: 11.5,
                  }}
                >
                  <option value={0}>¥0（不跳过）</option>
                  <option value={1000}>¥1,000（推荐）</option>
                  <option value={3000}>¥3,000（低换手）</option>
                </select>
              </label>

              <label style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <span className="text-muted">开盘安全垫:</span>
                <select
                  value={cashReservePct}
                  onChange={(e) => setCashReservePct(Number(e.target.value))}
                  style={{
                    background: 'var(--bg-elevated, #0f172a)',
                    color: 'var(--text-primary, #e2e8f0)',
                    border: '1px solid var(--border-subtle, rgba(148,163,184,0.25))',
                    borderRadius: 4,
                    padding: '3px 6px',
                    fontSize: 11.5,
                  }}
                >
                  <option value={0}>0%</option>
                  <option value={0.5}>0.5%（推荐）</option>
                  <option value={1.0}>1.0%</option>
                </select>
              </label>
            </div>
          </div>

          {/* Input Area: Available Cash + Editable Holdings */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
              gap: 10,
              marginBottom: 12,
            }}
          >
            <div
              style={{
                padding: '10px 12px',
                borderRadius: 6,
                background: 'rgba(15, 23, 42, 0.45)',
                border: '1px solid var(--border-subtle, rgba(148,163,184,0.16))',
              }}
            >
              <div className="text-muted" style={{ fontSize: 11, marginBottom: 4 }}>
                券商账户当前可用现金（元）
              </div>
              <input
                type="number"
                min={0}
                step={1000}
                placeholder="如 100000 或 250000"
                value={availableCash}
                onChange={(e) => setAvailableCash(e.target.value)}
                className="mono"
                style={{
                  width: '100%',
                  background: 'var(--bg-surface, #020617)',
                  color: 'var(--text-primary, #f8fafc)',
                  border: '1px solid var(--border-subtle, rgba(148,163,184,0.3))',
                  borderRadius: 4,
                  padding: '6px 8px',
                  fontSize: 13.5,
                  fontWeight: 600,
                }}
              />
            </div>

            <div
              style={{
                padding: '10px 12px',
                borderRadius: 6,
                background: 'rgba(15, 23, 42, 0.45)',
                border: '1px solid var(--border-subtle, rgba(148,163,184,0.16))',
              }}
            >
              <div className="text-muted" style={{ fontSize: 11, marginBottom: 4 }}>
                添加券商已有其他 ETF（策略外持仓将自动提示清仓）
              </div>
              <div style={{ display: 'flex', gap: 6 }}>
                <input
                  type="text"
                  placeholder="代码 如 513100"
                  value={newCode}
                  onChange={(e) => setNewCode(e.target.value)}
                  className="mono"
                  style={{
                    flex: 1,
                    minWidth: 90,
                    background: 'var(--bg-surface, #020617)',
                    color: 'var(--text-primary, #f8fafc)',
                    border: '1px solid var(--border-subtle, rgba(148,163,184,0.3))',
                    borderRadius: 4,
                    padding: '5px 8px',
                    fontSize: 12.5,
                  }}
                />
                <input
                  type="number"
                  min={0}
                  step={100}
                  placeholder="股数"
                  value={newShares}
                  onChange={(e) => setNewShares(e.target.value)}
                  className="mono"
                  style={{
                    width: 84,
                    background: 'var(--bg-surface, #020617)',
                    color: 'var(--text-primary, #f8fafc)',
                    border: '1px solid var(--border-subtle, rgba(148,163,184,0.3))',
                    borderRadius: 4,
                    padding: '5px 8px',
                    fontSize: 12.5,
                  }}
                />
                <button type="button" className="btn btn-sm" onClick={handleAddHolding}>
                  <Plus size={12} />
                  添加
                </button>
              </div>
            </div>
          </div>

          {/* Compact editable real-shares grid */}
          {editableCodes.length > 0 && (
            <div style={{ marginBottom: 14 }}>
              <div className="text-muted" style={{ fontSize: 11.5, marginBottom: 6 }}>
                填入你当前券商实际持仓股数（空或 0 表示未持有）：
              </div>
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))',
                  gap: 6,
                }}
              >
                {editableCodes.map((code) => {
                  const inp = holdingInputLookup.get(code);
                  const pInfo = priceMap[code];
                  const tgtWt = effectiveTargetWeights[code] ?? 0;
                  const isExtraHolding = tgtWt <= 0.001;
                  return (
                    <div
                      key={code}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 6,
                        padding: '6px 8px',
                        borderRadius: 5,
                        background: isExtraHolding
                          ? 'rgba(239, 68, 68, 0.08)'
                          : 'rgba(15, 23, 42, 0.35)',
                        border: isExtraHolding
                          ? '1px solid rgba(239, 68, 68, 0.28)'
                          : '1px solid var(--border-subtle, rgba(148,163,184,0.14))',
                      }}
                    >
                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div style={{ fontSize: 12, fontWeight: 500, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                          {pInfo?.name && pInfo.name !== code ? pInfo.name : code}
                          {isExtraHolding && (
                            <span style={{ color: '#f87171', fontSize: 10, marginLeft: 4 }}>策略外</span>
                          )}
                        </div>
                        <div className="text-muted mono" style={{ fontSize: 10.5 }}>
                          {code.split('.')[0]} · 目标 {tgtWt.toFixed(1)}% ·{' '}
                          {pInfo ? `${pInfo.price.toFixed(3)}` : '缺价'}
                        </div>
                      </div>
                      <input
                        type="number"
                        min={0}
                        step={100}
                        placeholder="0股"
                        value={inp?.shares ?? ''}
                        onChange={(e) => handleUpdateRow(code, 'shares', e.target.value)}
                        className="mono"
                        style={{
                          width: 78,
                          textAlign: 'right',
                          background: 'var(--bg-surface, #020617)',
                          color: 'var(--text-primary, #f8fafc)',
                          border: '1px solid var(--border-subtle, rgba(148,163,184,0.28))',
                          borderRadius: 4,
                          padding: '4px 6px',
                          fontSize: 12,
                        }}
                      />
                      {!pInfo && (
                        <input
                          type="number"
                          min={0}
                          step={0.01}
                          placeholder="价"
                          value={inp?.manualPrice ?? ''}
                          onChange={(e) => handleUpdateRow(code, 'manualPrice', e.target.value)}
                          className="mono"
                          title="未获取到行情价，请手动填入参考价（元）"
                          style={{
                            width: 60,
                            textAlign: 'right',
                            background: 'var(--bg-surface, #020617)',
                            color: '#fbbf24',
                            border: '1px solid rgba(245, 158, 11, 0.45)',
                            borderRadius: 4,
                            padding: '4px 5px',
                            fontSize: 11.5,
                          }}
                        />
                      )}
                      {isExtraHolding && (
                        <button
                          type="button"
                          className="btn btn-sm"
                          style={{ padding: '2px 5px' }}
                          title="移除此行"
                          onClick={() => handleRemoveHolding(code)}
                        >
                          <Trash2 size={11} />
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Summary KPI strip + Actionable Delta Order Ticket */}
          {hasRealInput && (
            <>
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))',
                  gap: 8,
                  marginBottom: 12,
                }}
              >
                <div className="metric-card" style={{ padding: '8px 10px' }}>
                  <div className="text-muted" style={{ fontSize: 10.5 }}>实盘总资产</div>
                  <div className="mono" style={{ fontSize: 14, fontWeight: 600 }}>{fmtMoney(result.totalEquity)}</div>
                  <div className="text-muted mono" style={{ fontSize: 10 }}>
                    持仓 {fmtMoney(result.actualHoldingsValue)}
                  </div>
                </div>
                <div className="metric-card" style={{ padding: '8px 10px' }}>
                  <div className="text-muted" style={{ fontSize: 10.5 }}>预计先卖出 / 后买入</div>
                  <div className="mono" style={{ fontSize: 13, fontWeight: 600 }}>
                    <span style={{ color: 'var(--trade-sell)' }}>卖 {fmtMoney(result.estSellTotal)}</span>
                  </div>
                  <div className="mono" style={{ fontSize: 11.5, color: 'var(--trade-buy)' }}>
                    买 {fmtMoney(result.estBuyTotal)}
                  </div>
                </div>
                <div className="metric-card" style={{ padding: '8px 10px' }}>
                  <div className="text-muted" style={{ fontSize: 10.5 }}>调仓后预估现金</div>
                  <div className="mono" style={{ fontSize: 14, fontWeight: 600 }}>{fmtMoney(result.estEndingCash)}</div>
                  <div className="text-muted mono" style={{ fontSize: 10 }}>
                    占比 {result.estEndingCashPct.toFixed(1)}%（目标现金 {result.targetCashPct.toFixed(1)}%）
                  </div>
                </div>
                <div className="metric-card" style={{ padding: '8px 10px' }}>
                  <div className="text-muted" style={{ fontSize: 10.5 }}>当前偏离度（单边）</div>
                  <div
                    className="mono"
                    style={{
                      fontSize: 14,
                      fontWeight: 600,
                      color: result.oneWayDriftPct > 5 ? '#fbbf24' : '#34d399',
                    }}
                  >
                    {result.oneWayDriftPct.toFixed(2)}%
                  </div>
                  <div className="text-muted mono" style={{ fontSize: 10 }}>
                    单券最大偏离 {result.maxAbsDriftPct.toFixed(1)}%
                  </div>
                </div>
              </div>

              {result.missingPriceCodes.length > 0 && (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    padding: '8px 10px',
                    marginBottom: 10,
                    borderRadius: 6,
                    background: 'rgba(245, 158, 11, 0.12)',
                    border: '1px solid rgba(245, 158, 11, 0.35)',
                    color: '#fbbf24',
                    fontSize: 12,
                  }}
                >
                  <AlertTriangle size={14} style={{ flexShrink: 0 }} />
                  <span>
                    以下标的暂无行情价（已跳过计算），请在上方手动填入当前参考价：{result.missingPriceCodes.join(', ')}
                  </span>
                </div>
              )}

              {result.cashConstrained && (
                <div
                  className="text-muted mono"
                  style={{
                    padding: '6px 10px',
                    marginBottom: 10,
                    borderRadius: 5,
                    background: 'rgba(56, 189, 248, 0.08)',
                    border: '1px solid rgba(56, 189, 248, 0.24)',
                    fontSize: 11.5,
                  }}
                >
                  已自动按「先卖后买可用现金 - {cashReservePct}% 安全垫」等比缩减买入股数，确保券商下单不会触发资金不足拒单。
                </div>
              )}

              {/* Action bar */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: 8,
                  marginBottom: 8,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: 12.5, fontWeight: 600 }}>
                    实盘差额执行单（先卖后买 · 100股整手）
                  </span>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setShowHoldRows((v) => !v)}
                  >
                    {showHoldRows
                      ? '仅看需调仓项'
                      : `展开全部标的 (${result.rows.length})`}
                  </button>
                </div>

                {result.actionableOrders.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    disabled={copyBlocked}
                    title={
                      copyBlocked
                        ? `已拦截复制：${blockReasons.join('；')}`
                        : '复制针对你真实账户的先卖后买差额下单清单'
                    }
                    onClick={handleCopyTicket}
                  >
                    {copied ? <ClipboardCheck size={13} /> : <ClipboardList size={13} />}
                    {copyBlocked ? '数据源异常已拦截' : copied ? '已复制实盘差额单' : '复制实盘差额单'}
                  </button>
                )}
              </div>

              {displayedRows.length === 0 ? (
                <div
                  className="mono"
                  style={{
                    padding: '16px 12px',
                    textAlign: 'center',
                    borderRadius: 6,
                    background: 'rgba(16, 185, 129, 0.08)',
                    border: '1px solid rgba(16, 185, 129, 0.25)',
                    color: '#34d399',
                    fontSize: 12.5,
                  }}
                >
                  ✅ 你的实盘持仓与策略目标权重已高度对齐（所有差额均低于 ¥{minTradeYuan} 碎片门槛或不足 1 手），今日无需操作（HOLD）。
                </div>
              ) : (
                <div style={{ overflowX: 'auto' }}>
                  <table className="data-table mono" style={{ width: '100%', fontSize: 12 }}>
                    <thead>
                      <tr>
                        <th style={{ textAlign: 'left' }}>动作</th>
                        <th style={{ textAlign: 'left' }}>标的</th>
                        <th style={{ textAlign: 'right' }}>参考价</th>
                        <th style={{ textAlign: 'right' }}>现持 → 调后</th>
                        <th style={{ textAlign: 'right' }}>差额股数(手)</th>
                        <th style={{ textAlign: 'right' }}>预估金额</th>
                        <th style={{ textAlign: 'right' }}>实持% → 调后% (目标%)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {displayedRows.map((r) => {
                        const badgeColor =
                          r.action === 'sell'
                            ? 'var(--trade-sell)'
                            : r.action === 'buy'
                              ? 'var(--trade-buy)'
                              : r.action === 'missing_price'
                                ? '#fbbf24'
                                : '#94a3b8';
                        const badgeLabel =
                          r.action === 'sell'
                            ? r.isFullExit
                              ? '清仓卖'
                              : '卖出'
                            : r.action === 'buy'
                              ? '买入'
                              : r.action === 'missing_price'
                                ? '缺价'
                                : '不动';
                        return (
                          <tr key={r.code}>
                            <td>
                              <span
                                style={{
                                  display: 'inline-block',
                                  padding: '2px 6px',
                                  borderRadius: 4,
                                  fontWeight: 600,
                                  fontSize: 11,
                                  color: badgeColor,
                                  background:
                                    r.action === 'sell'
                                      ? 'var(--trade-sell-bg)'
                                      : r.action === 'buy'
                                        ? 'var(--trade-buy-bg)'
                                        : 'rgba(148, 163, 184, 0.12)',
                                }}
                              >
                                {badgeLabel}
                              </span>
                            </td>
                            <td>
                              <div style={{ fontWeight: 500 }}>{r.name}</div>
                              <div className="text-muted" style={{ fontSize: 10.5 }}>
                                {r.code}
                                {r.note ? ` · ${r.note}` : ''}
                              </div>
                            </td>
                            <td style={{ textAlign: 'right' }}>
                              {r.price !== null ? (
                                <>
                                  {r.price.toFixed(3)}
                                  <span className="text-muted" style={{ fontSize: 10, marginLeft: 3 }}>
                                    {r.priceSource === 'live' ? '实' : r.priceSource === 'manual' ? '手' : '收'}
                                  </span>
                                </>
                              ) : (
                                '—'
                              )}
                            </td>
                            <td style={{ textAlign: 'right' }}>
                              {r.actualShares} → {r.postShares}
                            </td>
                            <td style={{ textAlign: 'right', fontWeight: 600, color: badgeColor }}>
                              {r.deltaShares === 0
                                ? '—'
                                : `${r.deltaShares > 0 ? '+' : ''}${r.deltaShares} (${formatLotsLabel(r.deltaShares)})`}
                            </td>
                            <td style={{ textAlign: 'right', fontWeight: 600 }}>
                              {r.estAmount > 0 ? fmtMoney(r.estAmount) : '—'}
                            </td>
                            <td style={{ textAlign: 'right' }}>
                              {r.actualWeightPct.toFixed(1)}% → {r.postWeightPct.toFixed(1)}%{' '}
                              <span className="text-muted">({r.targetWeightPct.toFixed(1)}%)</span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
