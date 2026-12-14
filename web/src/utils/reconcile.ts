export interface ReconcileHoldingInput {
  code: string;
  name?: string;
  shares: number;
  manualPrice?: number;
}

export interface ReconcilePriceInfo {
  price: number;
  name?: string;
  source: 'live' | 'close' | 'manual';
}

export interface ReconcileOptions {
  availableCash: number;
  actualHoldings: ReconcileHoldingInput[];
  targetWeightsPct: Record<string, number>;
  priceMap: Record<string, ReconcilePriceInfo>;
  minTradeYuan?: number;
  cashReservePct?: number;
  commissionRate?: number;
}

export type ReconcileAction = 'sell' | 'buy' | 'hold' | 'missing_price';

export interface ReconcileRow {
  code: string;
  name: string;
  price: number | null;
  priceSource: 'live' | 'close' | 'manual' | 'none';
  actualShares: number;
  actualValue: number;
  actualWeightPct: number;
  targetWeightPct: number;
  targetValue: number;
  driftPct: number; // actualWeightPct - targetWeightPct
  action: ReconcileAction;
  deltaShares: number; // negative for sell, positive for buy, 0 for hold
  estAmount: number; // positive yuan amount of trade
  postShares: number;
  postWeightPct: number;
  isFullExit: boolean;
  note?: string;
}

export interface ReconcileResult {
  totalEquity: number;
  actualCash: number;
  actualHoldingsValue: number;
  targetInvestedPct: number;
  targetCashPct: number;
  estSellTotal: number;
  estBuyTotal: number;
  estEndingCash: number;
  estEndingCashPct: number;
  oneWayDriftPct: number;
  maxAbsDriftPct: number;
  cashConstrained: boolean;
  missingPriceCodes: string[];
  rows: ReconcileRow[];
  actionableOrders: ReconcileRow[];
}

export function normalizeEtfCode(raw: string): string {
  const s = String(raw || '').trim().toUpperCase();
  if (!s) return '';
  if (s.endsWith('.SH')) return `${s.slice(0, -3)}.XSHG`;
  if (s.endsWith('.SZ')) return `${s.slice(0, -3)}.XSHE`;
  if (s.includes('.')) return s;
  if (/^\d{6}$/.test(s)) {
    if (s.startsWith('5') || s.startsWith('6') || s.startsWith('11')) {
      return `${s}.XSHG`;
    }
    if (s.startsWith('15') || s.startsWith('16') || s.startsWith('12') || s.startsWith('0') || s.startsWith('3')) {
      return `${s}.XSHE`;
    }
  }
  return s;
}

export function formatLotsLabel(shares: number): string {
  const abs = Math.max(0, Math.round(Math.abs(shares)));
  const lots = Math.floor(abs / 100);
  const rem = abs % 100;
  if (abs === 0) return '0股';
  return rem === 0 ? `${lots}手` : `${lots}手+${rem}零股`;
}

export function computeRealAccountReconcile(opts: ReconcileOptions): ReconcileResult {
  const availableCash = Number.isFinite(opts.availableCash) ? Math.max(0, opts.availableCash) : 0;
  const minTradeYuan = Number.isFinite(opts.minTradeYuan) ? Math.max(0, opts.minTradeYuan ?? 1000) : 1000;
  const cashReservePct = Number.isFinite(opts.cashReservePct) ? Math.max(0, Math.min(20, opts.cashReservePct ?? 0.5)) : 0.5;
  const commissionRate = Number.isFinite(opts.commissionRate) ? Math.max(0, opts.commissionRate ?? 0.0001) : 0.0001;

  // Consolidate duplicate codes in actualHoldings
  const holdingMap = new Map<string, { shares: number; name?: string; manualPrice?: number }>();
  for (const h of opts.actualHoldings) {
    const code = normalizeEtfCode(h.code);
    if (!code) continue;
    const shares = Number.isFinite(h.shares) ? Math.max(0, Math.round(h.shares)) : 0;
    const prev = holdingMap.get(code);
    if (prev) {
      prev.shares += shares;
      if (!prev.name && h.name) prev.name = h.name;
      if (!prev.manualPrice && h.manualPrice && h.manualPrice > 0) prev.manualPrice = h.manualPrice;
    } else {
      holdingMap.set(code, {
        shares,
        name: h.name,
        manualPrice: h.manualPrice && h.manualPrice > 0 ? h.manualPrice : undefined,
      });
    }
  }

  // Normalize target weights map
  const targetMap = new Map<string, number>();
  let targetInvestedPct = 0;
  for (const [rawCode, rawWt] of Object.entries(opts.targetWeightsPct || {})) {
    const code = normalizeEtfCode(rawCode);
    const wt = Number(rawWt);
    if (!code || !Number.isFinite(wt) || wt <= 0.001) continue;
    targetMap.set(code, wt);
    targetInvestedPct += wt;
  }

  const allCodes = Array.from(new Set<string>([...holdingMap.keys(), ...targetMap.keys()]));

  // Resolve price per code & total equity
  const resolvedPrice = new Map<string, { price: number | null; source: 'live' | 'close' | 'manual' | 'none'; name: string }>();
  const missingPriceCodes: string[] = [];
  let actualHoldingsValue = 0;

  for (const code of allCodes) {
    const h = holdingMap.get(code);
    const pm = opts.priceMap[code];
    let price: number | null = null;
    let source: 'live' | 'close' | 'manual' | 'none' = 'none';
    const name = pm?.name || h?.name || code;

    if (pm && Number.isFinite(pm.price) && pm.price > 0) {
      price = pm.price;
      source = pm.source;
    } else if (h?.manualPrice && Number.isFinite(h.manualPrice) && h.manualPrice > 0) {
      price = h.manualPrice;
      source = 'manual';
    } else {
      missingPriceCodes.push(code);
    }

    resolvedPrice.set(code, { price, source, name });
    if (h && h.shares > 0 && price !== null) {
      actualHoldingsValue += h.shares * price;
    }
  }

  const totalEquity = availableCash + actualHoldingsValue;

  // First pass: compute raw sell / buy deltas (strict 100-share lots except full exit)
  const draftRows: ReconcileRow[] = [];
  let estSellTotal = 0;

  for (const code of allCodes) {
    const h = holdingMap.get(code);
    const actualShares = h?.shares ?? 0;
    const rp = resolvedPrice.get(code)!;
    const targetWeightPct = targetMap.get(code) ?? 0;
    const actualValue = rp.price !== null ? actualShares * rp.price : 0;
    const actualWeightPct = totalEquity > 0 ? (actualValue / totalEquity) * 100 : 0;
    const targetValue = totalEquity * (targetWeightPct / 100);
    const driftPct = actualWeightPct - targetWeightPct;

    if (rp.price === null || rp.price <= 0) {
      draftRows.push({
        code,
        name: rp.name,
        price: null,
        priceSource: 'none',
        actualShares,
        actualValue: 0,
        actualWeightPct: 0,
        targetWeightPct,
        targetValue,
        driftPct: -targetWeightPct,
        action: 'missing_price',
        deltaShares: 0,
        estAmount: 0,
        postShares: actualShares,
        postWeightPct: 0,
        isFullExit: false,
        note: '缺参考价，请在右侧手动填入当前价',
      });
      continue;
    }

    const price = rp.price;
    const rawDeltaYuan = targetValue - actualValue;
    let action: ReconcileAction = 'hold';
    let deltaShares = 0;
    let estAmount = 0;
    let isFullExit = false;
    let note: string | undefined;

    if (targetWeightPct <= 0.001 && actualShares > 0) {
      // Full liquidation: always sell exact held shares (including odd lots), bypass minTradeYuan
      action = 'sell';
      deltaShares = -actualShares;
      estAmount = actualShares * price;
      isFullExit = true;
      estSellTotal += estAmount;
      note = actualShares % 100 !== 0 ? '清仓（含零股一次性卖出）' : '策略已清仓';
    } else if (rawDeltaYuan < 0 && actualShares > 0) {
      const wantSellLots = Math.floor(Math.abs(rawDeltaYuan) / price / 100);
      const sellShares = Math.min(actualShares, wantSellLots * 100);
      const sellAmt = sellShares * price;
      if (sellShares > 0 && sellAmt >= minTradeYuan) {
        action = 'sell';
        deltaShares = -sellShares;
        estAmount = sellAmt;
        estSellTotal += sellAmt;
      } else if (Math.abs(rawDeltaYuan) >= minTradeYuan && sellShares === 0) {
        note = `偏离 ¥${Math.round(Math.abs(rawDeltaYuan))} 不足 1 手(¥${Math.round(price * 100)})，维持不动`;
      }
    } else if (rawDeltaYuan > 0 && totalEquity > 0) {
      const wantBuyLots = Math.floor(rawDeltaYuan / price / 100);
      const buyShares = wantBuyLots * 100;
      const buyAmt = buyShares * price;
      if (buyShares > 0 && buyAmt >= minTradeYuan) {
        action = 'buy';
        deltaShares = buyShares;
        estAmount = buyAmt;
      } else if (rawDeltaYuan >= minTradeYuan && buyShares === 0) {
        note = `目标增配 ¥${Math.round(rawDeltaYuan)} 不足 1 手(¥${Math.round(price * 100)})`;
      }
    }

    draftRows.push({
      code,
      name: rp.name,
      price,
      priceSource: rp.source,
      actualShares,
      actualValue,
      actualWeightPct,
      targetWeightPct,
      targetValue,
      driftPct,
      action,
      deltaShares,
      estAmount,
      postShares: actualShares + deltaShares,
      postWeightPct: 0,
      isFullExit,
      note,
    });
  }

  // Second pass: strict cash conservation (sells settle first; reserve safety cushion for 09:30 open gap)
  const estSellFee = estSellTotal * commissionRate;
  const cashAfterSells = availableCash + estSellTotal - estSellFee;
  const reserveYuan = totalEquity * (cashReservePct / 100);
  const spendableCash = Math.max(0, cashAfterSells - reserveYuan);

  let estBuyTotal = draftRows
    .filter((r) => r.action === 'buy')
    .reduce((acc, r) => acc + r.estAmount, 0);
  let cashConstrained = false;

  if (estBuyTotal > spendableCash && estBuyTotal > 0) {
    cashConstrained = true;
    const scale = spendableCash / estBuyTotal;
    // Scale down each buy in 100-share lots
    for (const r of draftRows) {
      if (r.action !== 'buy' || !r.price) continue;
      const scaledLots = Math.floor((r.deltaShares * scale) / 100);
      const newShares = Math.max(0, scaledLots * 100);
      const newAmt = newShares * r.price;
      if (newShares > 0 && newAmt >= minTradeYuan) {
        r.deltaShares = newShares;
        r.estAmount = newAmt;
        r.postShares = r.actualShares + newShares;
        r.note = r.note ? `${r.note}；按可用现金缩放` : '已按卖后可用现金及安全垫等比缩减';
      } else {
        r.action = 'hold';
        r.deltaShares = 0;
        r.estAmount = 0;
        r.postShares = r.actualShares;
        r.note = '可用现金不足 1 手或低于最小下单额，暂缓买入';
      }
    }

    // Final deterministic shave loop in case rounding still slightly exceeds spendableCash
    const getBuySum = () =>
      draftRows.filter((r) => r.action === 'buy').reduce((acc, r) => acc + r.estAmount, 0);
    let guard = 0;
    while (getBuySum() > spendableCash + 1e-6 && guard < 200) {
      guard += 1;
      const buyRows = draftRows
        .filter((r) => r.action === 'buy' && r.deltaShares >= 100 && r.price)
        .sort((a, b) => b.estAmount - a.estAmount);
      if (!buyRows.length) break;
      const top = buyRows[0];
      top.deltaShares -= 100;
      top.estAmount = top.deltaShares * (top.price || 0);
      top.postShares = top.actualShares + top.deltaShares;
      if (top.deltaShares <= 0 || top.estAmount < minTradeYuan) {
        top.action = 'hold';
        top.deltaShares = 0;
        top.estAmount = 0;
        top.postShares = top.actualShares;
      }
    }
    estBuyTotal = getBuySum();
  }

  // Finalize post-trade weights & drift stats
  const estBuyFee = estBuyTotal * commissionRate;
  const estEndingCash = Math.max(0, availableCash + estSellTotal - estBuyTotal - estSellFee - estBuyFee);
  const estEndingCashPct = totalEquity > 0 ? (estEndingCash / totalEquity) * 100 : 100;

  let sumAbsDrift = 0;
  let maxAbsDriftPct = 0;
  for (const r of draftRows) {
    r.postShares = r.actualShares + r.deltaShares;
    r.postWeightPct =
      totalEquity > 0 && r.price !== null ? ((r.postShares * r.price) / totalEquity) * 100 : 0;
    const ad = Math.abs(r.driftPct);
    sumAbsDrift += ad;
    if (ad > maxAbsDriftPct) maxAbsDriftPct = ad;
  }
  const actualCashPct = totalEquity > 0 ? (availableCash / totalEquity) * 100 : 100;
  const targetCashPct = Math.max(0, 100 - targetInvestedPct);
  sumAbsDrift += Math.abs(actualCashPct - targetCashPct);
  const oneWayDriftPct = sumAbsDrift / 2;

  // Sort: sell (largest first) -> buy (largest first) -> missing_price -> hold (largest target/actual first)
  const orderRank = (a: ReconcileAction): number => {
    if (a === 'sell') return 0;
    if (a === 'buy') return 1;
    if (a === 'missing_price') return 2;
    return 3;
  };
  draftRows.sort((a, b) => {
    const ra = orderRank(a.action);
    const rb = orderRank(b.action);
    if (ra !== rb) return ra - rb;
    if (a.action === 'sell' || a.action === 'buy') return b.estAmount - a.estAmount;
    return Math.max(b.targetWeightPct, b.actualWeightPct) - Math.max(a.targetWeightPct, a.actualWeightPct);
  });

  const actionableOrders = draftRows.filter((r) => r.action === 'sell' || r.action === 'buy');

  return {
    totalEquity,
    actualCash: availableCash,
    actualHoldingsValue,
    targetInvestedPct,
    targetCashPct,
    estSellTotal,
    estBuyTotal,
    estEndingCash,
    estEndingCashPct,
    oneWayDriftPct,
    maxAbsDriftPct,
    cashConstrained,
    missingPriceCodes,
    rows: draftRows,
    actionableOrders,
  };
}
