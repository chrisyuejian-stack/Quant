import type {
  AlignedCurve,
  ConditionalCorrelationMatrix,
  CurveArtifact,
  DrawdownEpisode,
  HoldingExperience,
  MarketRegime,
  RollingWindowExperience,
  RollingWindowHistogramBin,
} from '../types';

const TRADING_DAYS_PER_YEAR = 244;

function round(v: number, digits = 2): number {
  if (!Number.isFinite(v)) return 0;
  const p = 10 ** digits;
  return Math.round(v * p) / p;
}

function percentile(sorted: number[], p: number): number {
  if (!sorted.length) return 0;
  const idx = (p / 100) * (sorted.length - 1);
  const lo = Math.floor(idx);
  const hi = Math.ceil(idx);
  if (lo === hi) return sorted[lo]!;
  return sorted[lo]! + (sorted[hi]! - sorted[lo]!) * (idx - lo);
}

function mean(arr: number[]): number {
  if (!arr.length) return 0;
  let s = 0;
  for (const x of arr) s += x;
  return s / arr.length;
}

function sampleStd(arr: number[]): number {
  if (arr.length < 2) return 0;
  const m = mean(arr);
  let s = 0;
  for (const x of arr) {
    const d = x - m;
    s += d * d;
  }
  return Math.sqrt(s / (arr.length - 1));
}

function sampleCov(a: number[], b: number[]): number {
  const n = Math.min(a.length, b.length);
  if (n < 2) return 0;
  const ma = mean(a.slice(0, n));
  const mb = mean(b.slice(0, n));
  let s = 0;
  for (let i = 0; i < n; i++) s += (a[i]! - ma) * (b[i]! - mb);
  return s / (n - 1);
}

function pearsonCorr(a: number[], b: number[], mask?: boolean[], minObs = 12): number | null {
  const xs: number[] = [];
  const ys: number[] = [];
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) {
    if (mask && !mask[i]) continue;
    const va = a[i];
    const vb = b[i];
    if (va !== undefined && vb !== undefined && Number.isFinite(va) && Number.isFinite(vb)) {
      xs.push(va);
      ys.push(vb);
    }
  }
  if (xs.length < minObs) return null;
  const sa = sampleStd(xs);
  const sb = sampleStd(ys);
  if (sa <= 1e-10 || sb <= 1e-10) return null;
  const c = sampleCov(xs, ys) / (sa * sb);
  if (!Number.isFinite(c)) return null;
  return round(Math.max(-1, Math.min(1, c)), 3);
}

function computeRollingWindowClient(
  dates: string[],
  eq: number[],
  windowDays: number,
  includeHistogram: boolean,
): RollingWindowExperience {
  if (eq.length <= windowDays) {
    return {
      window_days: windowDays,
      count: 0,
      win_rate_pct: null,
      median_pct: null,
      mean_pct: null,
      p05_pct: null,
      p25_pct: null,
      p75_pct: null,
      p95_pct: null,
      min_pct: null,
      min_start: null,
      min_end: null,
      max_pct: null,
      max_start: null,
      max_end: null,
      ...(includeHistogram ? { histogram: [] } : {}),
    };
  }

  const values: number[] = [];
  let minVal = Infinity;
  let maxVal = -Infinity;
  let minIdx = 0;
  let maxIdx = 0;
  let wins = 0;

  for (let i = 0; i < eq.length - windowDays; i++) {
    const startEq = eq[i]!;
    const endEq = eq[i + windowDays]!;
    if (!(startEq > 1e-12) || !Number.isFinite(endEq)) continue;
    const r = (endEq / startEq - 1) * 100;
    values.push(r);
    if (r > 0) wins += 1;
    if (r < minVal) {
      minVal = r;
      minIdx = i;
    }
    if (r > maxVal) {
      maxVal = r;
      maxIdx = i;
    }
  }

  if (!values.length) {
    return computeRollingWindowClient([], [], windowDays, includeHistogram);
  }

  const sorted = [...values].sort((a, b) => a - b);
  const out: RollingWindowExperience = {
    window_days: windowDays,
    count: values.length,
    win_rate_pct: round((wins / values.length) * 100, 2),
    median_pct: round(percentile(sorted, 50), 2),
    mean_pct: round(mean(values), 2),
    p05_pct: round(percentile(sorted, 5), 2),
    p25_pct: round(percentile(sorted, 25), 2),
    p75_pct: round(percentile(sorted, 75), 2),
    p95_pct: round(percentile(sorted, 95), 2),
    min_pct: round(minVal, 2),
    min_start: dates[minIdx] ?? null,
    min_end: dates[minIdx + windowDays] ?? null,
    max_pct: round(maxVal, 2),
    max_start: dates[maxIdx] ?? null,
    max_end: dates[maxIdx + windowDays] ?? null,
  };

  if (includeHistogram) {
    const bins: [string, number, number, boolean][] = [
      ['<-20%', -1e9, -20, true],
      ['-20~-10%', -20, -10, true],
      ['-10~0%', -10, 0, true],
      ['0~10%', 0, 10, false],
      ['10~20%', 10, 20, false],
      ['20~40%', 20, 40, false],
      ['>=40%', 40, 1e9, false],
    ];
    const hist: RollingWindowHistogramBin[] = bins.map(([label, lo, hi, negative]) => {
      let count = 0;
      for (const v of values) {
        if (hi >= 1e8 ? v >= lo : v >= lo && v < hi) count += 1;
      }
      return { label, count, negative };
    });
    out.histogram = hist;
  }
  return out;
}

function computeTopDrawdownsClient(dates: string[], eq: number[], topN = 5): DrawdownEpisode[] {
  if (eq.length < 2) return [];
  const episodes: DrawdownEpisode[] = [];
  let peakIdx = 0;
  let peakVal = eq[0]!;
  let inDd = false;
  let troughIdx = 0;
  let troughDd = 0;

  for (let i = 1; i < eq.length; i++) {
    const v = eq[i]!;
    if (v >= peakVal * (1 - 1e-9)) {
      if (inDd && troughDd <= -1.0) {
        episodes.push({
          peak_date: dates[peakIdx]!,
          trough_date: dates[troughIdx]!,
          recovery_date: dates[i]!,
          depth_pct: round(troughDd, 2),
          peak_to_trough_days: troughIdx - peakIdx,
          underwater_days: i - peakIdx,
          recovered: true,
        });
      }
      peakIdx = i;
      peakVal = v;
      inDd = false;
      troughIdx = i;
      troughDd = 0;
    } else {
      const dd = peakVal > 0 ? (v / peakVal - 1) * 100 : 0;
      if (!inDd) {
        inDd = true;
        troughIdx = i;
        troughDd = dd;
      } else if (dd < troughDd) {
        troughIdx = i;
        troughDd = dd;
      }
    }
  }
  if (inDd && troughDd <= -1.0) {
    episodes.push({
      peak_date: dates[peakIdx]!,
      trough_date: dates[troughIdx]!,
      recovery_date: null,
      depth_pct: round(troughDd, 2),
      peak_to_trough_days: troughIdx - peakIdx,
      underwater_days: eq.length - 1 - peakIdx,
      recovered: false,
    });
  }
  episodes.sort((a, b) => a.depth_pct - b.depth_pct);
  return episodes.slice(0, topN);
}

function computeDynamicRegimesClient(
  dates: string[],
  eq: number[],
  benchEq: number[],
  threshold = 0.15,
): MarketRegime[] {
  const n = dates.length;
  if (n < 2) return [];

  const pivots: number[] = [];
  let state = 0;
  let hiIdx = 0;
  let loIdx = 0;
  let hiVal = benchEq[0]!;
  let loVal = benchEq[0]!;

  for (let i = 1; i < n; i++) {
    const v = benchEq[i]!;
    if (!Number.isFinite(v) || v <= 0) continue;
    if (state === 0) {
      if (v > hiVal) {
        hiVal = v;
        hiIdx = i;
      }
      if (v < loVal) {
        loVal = v;
        loIdx = i;
      }
      if (loVal > 0 && v / loVal - 1 >= threshold) {
        state = 1;
        pivots.push(loIdx);
        hiVal = v;
        hiIdx = i;
      } else if (hiVal > 0 && v / hiVal - 1 <= -threshold) {
        state = -1;
        pivots.push(hiIdx);
        loVal = v;
        loIdx = i;
      }
    } else if (state === 1) {
      if (v >= hiVal) {
        hiVal = v;
        hiIdx = i;
      } else if (hiVal > 0 && v / hiVal - 1 <= -threshold) {
        pivots.push(hiIdx);
        state = -1;
        loVal = v;
        loIdx = i;
      }
    } else {
      if (v <= loVal) {
        loVal = v;
        loIdx = i;
      } else if (loVal > 0 && v / loVal - 1 >= threshold) {
        pivots.push(loIdx);
        state = 1;
        hiVal = v;
        hiIdx = i;
      }
    }
  }

  const cuts = [0];
  for (const p of pivots) {
    if (p > cuts[cuts.length - 1]! && p < n - 1) cuts.push(p);
  }
  if (cuts[cuts.length - 1] !== n - 1) cuts.push(n - 1);

  const merged: [number, number, 'bull' | 'bear'][] = [];
  for (let k = 0; k < cuts.length - 1; k++) {
    const a = cuts[k]!;
    const b = cuts[k + 1]!;
    if (b <= a) continue;
    const bRet = benchEq[a]! > 0 ? (benchEq[b]! / benchEq[a]! - 1) * 100 : 0;
    const kind: 'bull' | 'bear' = bRet >= 0 ? 'bull' : 'bear';
    if (merged.length && merged[merged.length - 1]![2] === kind) {
      merged[merged.length - 1]![1] = b;
    } else {
      merged.push([a, b, kind]);
    }
  }

  return merged.map(([a, b, kind]) => {
    const sRet = eq[a]! > 0 ? (eq[b]! / eq[a]! - 1) * 100 : 0;
    const bRet = benchEq[a]! > 0 ? (benchEq[b]! / benchEq[a]! - 1) * 100 : 0;
    let peak = eq[a]!;
    let worstDd = 0;
    for (let i = a; i <= b; i++) {
      const v = eq[i]!;
      if (v > peak) peak = v;
      const d = peak > 0 ? (v / peak - 1) * 100 : 0;
      if (d < worstDd) worstDd = d;
    }
    return {
      kind,
      start_date: dates[a]!,
      end_date: dates[b]!,
      trading_days: b - a + 1,
      strategy_pct: round(sRet, 2),
      benchmark_pct: round(bRet, 2),
      excess_pct: round(sRet - bRet, 2),
      strategy_max_dd_pct: round(worstDd, 2),
    };
  });
}

export function resolveHoldingExperience(curve: CurveArtifact): HoldingExperience {
  if (curve.experience) return curve.experience;
  const dates = curve.dates || [];
  const eq = (curve.strategy_ret || []).map((r) => 1 + r / 100);
  const benchEq = (curve.benchmark_ret || []).map((r) => 1 + r / 100);
  return {
    rolling_1y: computeRollingWindowClient(dates, eq, 244, true),
    rolling_6m: computeRollingWindowClient(dates, eq, 122, false),
    top_drawdowns: computeTopDrawdownsClient(dates, eq, 5),
    regimes: computeDynamicRegimesClient(dates, eq, benchEq, 0.15),
  };
}

// ===== Phase 2-3: Multi-Strategy Portfolio Blender =====

export type BlendWeightMode = 'inv_vol' | 'equal' | 'custom';
export type BlendRebalanceFreq = 'monthly' | 'quarterly' | 'none';

export interface BlendLegInput {
  job_id: string;
  label: string;
  color: string;
  curve: AlignedCurve | null;
}

export interface BlendComponentStat {
  job_id: string;
  label: string;
  color: string;
  weight_pct: number;
  total_return_pct: number;
  annualized_return_pct: number;
  max_drawdown_pct: number;
  ann_vol_pct: number;
  sharpe_rf04: number;
  return_contrib_pct: number;
  risk_contrib_pct: number;
}

export interface PortfolioBlendResult {
  common_days: number;
  dates: string[];
  blend_ret: number[];
  blend_drawdown: number[];
  benchmark_ret: (number | null)[];
  leg_rebased_ret: Record<string, number[]>;
  leg_rebased_dd: Record<string, number[]>;
  metrics: {
    total_return_pct: number;
    annualized_return_pct: number;
    max_drawdown_pct: number;
    calmar: number | null;
    sharpe_rf04: number;
    ann_vol_pct: number;
    max_underwater_days: number;
    est_annual_turnover_pct: number;
    est_cost_drag_pct: number;
    dd_compression_pp: number;
    sharpe_lift: number;
  };
  components: BlendComponentStat[];
  correlation: ConditionalCorrelationMatrix;
}

function carinoFactor(r: number): number {
  if (Math.abs(r) < 1e-8 || r <= -0.999999) return 1;
  return Math.log1p(r) / r;
}

function isRebalanceBoundary(prevDate: string, currDate: string, freq: BlendRebalanceFreq): boolean {
  if (freq === 'none') return false;
  if (freq === 'monthly') return prevDate.slice(0, 7) !== currDate.slice(0, 7);
  // quarterly
  const py = prevDate.slice(0, 4);
  const cy = currDate.slice(0, 4);
  const pq = Math.floor((Number(prevDate.slice(5, 7)) - 1) / 3);
  const cq = Math.floor((Number(currDate.slice(5, 7)) - 1) / 3);
  return py !== cy || pq !== cq;
}

export function runPortfolioBlend(
  allDates: string[],
  legs: BlendLegInput[],
  mode: BlendWeightMode,
  customWeights: Record<string, number>,
  rebalance: BlendRebalanceFreq,
  costBps = 5,
): PortfolioBlendResult | null {
  if (legs.length < 2 || allDates.length < 5) return null;

  // Keep only common overlapping trading dates where every leg has a finite strategy_ret
  const commonIndices: number[] = [];
  for (let i = 0; i < allDates.length; i++) {
    let ok = true;
    for (const leg of legs) {
      const v = leg.curve?.strategy_ret?.[i];
      if (v === null || v === undefined || !Number.isFinite(v)) {
        ok = false;
        break;
      }
    }
    if (ok) commonIndices.push(i);
  }
  if (commonIndices.length < 5) return null;

  const dates = commonIndices.map((idx) => allDates[idx]!);
  const n = dates.length;
  const k = legs.length;

  // Rebase each leg's equity to 1.0 on common day 0 and compute daily returns
  const legEq: number[][] = [];
  const legDailyRet: number[][] = [];
  const legVols: number[] = [];

  for (let j = 0; j < k; j++) {
    const raw = legs[j]!.curve!.strategy_ret!;
    const eq0 = 1 + raw[commonIndices[0]!]! / 100;
    const eqArr: number[] = new Array(n);
    const rArr: number[] = new Array(n - 1);
    for (let t = 0; t < n; t++) {
      const cur = 1 + raw[commonIndices[t]!]! / 100;
      eqArr[t] = eq0 > 1e-12 ? cur / eq0 : 1;
      if (t > 0) {
        rArr[t - 1] = eqArr[t - 1]! > 1e-12 ? eqArr[t]! / eqArr[t - 1]! - 1 : 0;
      }
    }
    legEq.push(eqArr);
    legDailyRet.push(rArr);
    legVols.push(sampleStd(rArr));
  }

  // Resolve target weights
  let targetW: number[] = new Array(k).fill(1 / k);
  if (mode === 'inv_vol') {
    const inv = legVols.map((v) => (v > 1e-8 ? 1 / v : 0));
    const sumInv = inv.reduce((a, b) => a + b, 0);
    if (sumInv > 0) {
      targetW = inv.map((x) => x / sumInv);
    }
  } else if (mode === 'custom') {
    const rawW = legs.map((l) => Math.max(0, Number(customWeights[l.job_id] ?? 0)));
    const sumW = rawW.reduce((a, b) => a + b, 0);
    if (sumW > 0) {
      targetW = rawW.map((x) => x / sumW);
    }
  }

  // Simulate portfolio equity with drift, periodic rebalancing, and turnover cost
  const blendEq: number[] = new Array(n);
  blendEq[0] = 1.0;
  let curW = [...targetW];
  const portDailyRet: number[] = new Array(n - 1);
  const legContribs: number[][] = Array.from({ length: k }, () => new Array(n - 1).fill(0));
  let totalOneWayTurnover = 0;
  let totalCostDrag = 0;

  for (let t = 1; t < n; t++) {
    let costFrac = 0;
    if (isRebalanceBoundary(dates[t - 1]!, dates[t]!, rebalance)) {
      let oneWay = 0;
      for (let j = 0; j < k; j++) oneWay += Math.abs(targetW[j]! - curW[j]!);
      oneWay *= 0.5;
      totalOneWayTurnover += oneWay;
      costFrac = oneWay * (costBps / 10000);
      totalCostDrag += costFrac;
      curW = [...targetW];
    }

    let portR = -costFrac;
    const grown: number[] = new Array(k);
    let sumGrown = 0;
    for (let j = 0; j < k; j++) {
      const rj = legDailyRet[j]![t - 1]!;
      const c = curW[j]! * rj;
      legContribs[j]![t - 1] = c;
      portR += c;
      const g = curW[j]! * (1 + rj);
      grown[j] = g;
      sumGrown += g;
    }
    portDailyRet[t - 1] = portR;
    blendEq[t] = blendEq[t - 1]! * (1 + portR);
    if (sumGrown > 1e-12) {
      for (let j = 0; j < k; j++) curW[j] = grown[j]! / sumGrown;
    }
  }

  // Drawdown & underwater metrics for blended portfolio
  const blendRet: number[] = new Array(n);
  const blendDd: number[] = new Array(n);
  let peak = 1;
  let maxDd = 0;
  let curUw = 0;
  let maxUw = 0;
  for (let t = 0; t < n; t++) {
    const v = blendEq[t]!;
    blendRet[t] = round((v - 1) * 100, 2);
    if (v >= peak * (1 - 1e-9)) {
      peak = v;
      curUw = 0;
      blendDd[t] = 0;
    } else {
      curUw += 1;
      if (curUw > maxUw) maxUw = curUw;
      const d = (v / peak - 1) * 100;
      blendDd[t] = round(d, 2);
      if (d < maxDd) maxDd = d;
    }
  }

  const totalRet = blendEq[n - 1]! - 1;
  const years = (n - 1) / TRADING_DAYS_PER_YEAR;
  const annRet = years > 0 && blendEq[n - 1]! > 0 ? Math.pow(blendEq[n - 1]!, 1 / years) - 1 : 0;
  const dailyStd = sampleStd(portDailyRet);
  const annVol = dailyStd * Math.sqrt(TRADING_DAYS_PER_YEAR);
  const dailyRf = 0.04 / TRADING_DAYS_PER_YEAR;
  const sharpeRf04 = dailyStd > 1e-10 ? ((mean(portDailyRet) - dailyRf) / dailyStd) * Math.sqrt(TRADING_DAYS_PER_YEAR) : 0;
  const calmar = Math.abs(maxDd) > 1e-6 ? round((annRet * 100) / Math.abs(maxDd), 3) : null;

  // Rebased benchmark from first available leg
  const baseBench = legs.find((l) => l.curve?.benchmark_ret)?.curve?.benchmark_ret;
  const bench0 = baseBench ? baseBench[commonIndices[0]!] : null;
  const benchmarkRet: (number | null)[] = commonIndices.map((idx) => {
    const v = baseBench?.[idx];
    if (v === null || v === undefined || bench0 === null || bench0 === undefined) return null;
    const eq0 = 1 + bench0 / 100;
    if (eq0 <= 1e-12) return null;
    return round(((1 + v / 100) / eq0 - 1) * 100, 2);
  });

  // Component stats + Cariño return attribution + Euler Risk Contribution (RC%)
  const varP = dailyStd * dailyStd;
  const kTotal = carinoFactor(totalRet);
  const kDaily = portDailyRet.map((r) => carinoFactor(r));

  const legRebasedRet: Record<string, number[]> = {};
  const legRebasedDd: Record<string, number[]> = {};
  const components: BlendComponentStat[] = [];

  let weightedLegDd = 0;
  let weightedLegSharpe = 0;

  for (let j = 0; j < k; j++) {
    const leg = legs[j]!;
    const eqArr = legEq[j]!;
    const rArr = legDailyRet[j]!;
    const retArr: number[] = new Array(n);
    const ddArr: number[] = new Array(n);
    let lp = 1;
    let lMaxDd = 0;
    for (let t = 0; t < n; t++) {
      const v = eqArr[t]!;
      retArr[t] = round((v - 1) * 100, 2);
      if (v > lp) lp = v;
      const d = (v / lp - 1) * 100;
      ddArr[t] = round(d, 2);
      if (d < lMaxDd) lMaxDd = d;
    }
    legRebasedRet[leg.job_id] = retArr;
    legRebasedDd[leg.job_id] = ddArr;

    const lTot = eqArr[n - 1]! - 1;
    const lAnn = years > 0 && eqArr[n - 1]! > 0 ? Math.pow(eqArr[n - 1]!, 1 / years) - 1 : 0;
    const lStd = legVols[j]!;
    const lAnnVol = lStd * Math.sqrt(TRADING_DAYS_PER_YEAR);
    const lSharpe = lStd > 1e-10 ? ((mean(rArr) - dailyRf) / lStd) * Math.sqrt(TRADING_DAYS_PER_YEAR) : 0;

    weightedLegDd += targetW[j]! * lMaxDd;
    weightedLegSharpe += targetW[j]! * lSharpe;

    let carinoSum = 0;
    for (let t = 0; t < n - 1; t++) carinoSum += kDaily[t]! * legContribs[j]![t]!;
    const retContrib = Math.abs(kTotal) > 1e-12 ? (carinoSum / kTotal) * 100 : carinoSum * 100;
    const rcPct = varP > 1e-12 ? (sampleCov(legContribs[j]!, portDailyRet) / varP) * 100 : 0;

    components.push({
      job_id: leg.job_id,
      label: leg.label,
      color: leg.color,
      weight_pct: round(targetW[j]! * 100, 1),
      total_return_pct: round(lTot * 100, 2),
      annualized_return_pct: round(lAnn * 100, 2),
      max_drawdown_pct: round(lMaxDd, 2),
      ann_vol_pct: round(lAnnVol * 100, 2),
      sharpe_rf04: round(lSharpe, 3),
      return_contrib_pct: round(retContrib, 2),
      risk_contrib_pct: round(rcPct, 2),
    });
  }

  // Conditional correlation across blended strategies (normal vs worst 20% portfolio days)
  const sortedPort = [...portDailyRet].sort((a, b) => a - b);
  const q20 = percentile(sortedPort, 20);
  const crisisThresh = Math.min(q20, -1e-6);
  const crisisMask = portDailyRet.map((r) => r <= crisisThresh);
  const crisisDays = crisisMask.filter(Boolean).length;

  const normalMat: (number | null)[][] = Array.from({ length: k }, () => new Array(k).fill(null));
  const crisisMat: (number | null)[][] = Array.from({ length: k }, () => new Array(k).fill(null));
  const deltaMat: (number | null)[][] = Array.from({ length: k }, () => new Array(k).fill(null));

  for (let i = 0; i < k; i++) {
    normalMat[i]![i] = 1;
    crisisMat[i]![i] = 1;
    deltaMat[i]![i] = 0;
    for (let j = i + 1; j < k; j++) {
      const nc = pearsonCorr(legDailyRet[i]!, legDailyRet[j]!, undefined, 15);
      const cc = pearsonCorr(legDailyRet[i]!, legDailyRet[j]!, crisisMask, 10);
      normalMat[i]![j] = nc;
      normalMat[j]![i] = nc;
      crisisMat[i]![j] = cc;
      crisisMat[j]![i] = cc;
      const dc = nc !== null && cc !== null ? round(cc - nc, 3) : null;
      deltaMat[i]![j] = dc;
      deltaMat[j]![i] = dc;
    }
  }

  return {
    common_days: n,
    dates,
    blend_ret: blendRet,
    blend_drawdown: blendDd,
    benchmark_ret: benchmarkRet,
    leg_rebased_ret: legRebasedRet,
    leg_rebased_dd: legRebasedDd,
    metrics: {
      total_return_pct: round(totalRet * 100, 2),
      annualized_return_pct: round(annRet * 100, 2),
      max_drawdown_pct: round(maxDd, 2),
      calmar,
      sharpe_rf04: round(sharpeRf04, 3),
      ann_vol_pct: round(annVol * 100, 2),
      max_underwater_days: maxUw,
      est_annual_turnover_pct: years > 0 ? round((totalOneWayTurnover / years) * 100, 1) : 0,
      est_cost_drag_pct: round(totalCostDrag * 100, 2),
      dd_compression_pp: round(Math.abs(weightedLegDd) - Math.abs(maxDd), 2),
      sharpe_lift: round(sharpeRf04 - weightedLegSharpe, 3),
    },
    components,
    correlation: {
      labels: legs.map((l) => l.label),
      normal: normalMat,
      crisis: crisisMat,
      delta: deltaMat,
      crisis_days: crisisDays,
      crisis_threshold_pct: round(crisisThresh * 100, 2),
    },
  };
}
