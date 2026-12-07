import type { FactorOverlayStatus, ReconcileReport } from '../types';

export type ReconcileUiTier = 'none' | 'strict_pass' | 'approx_pass' | 'failed';

export interface ReconcileUiEval {
  tier: ReconcileUiTier;
  failed: boolean;
  shortLabel: string;
  badgeClass: string;
  reason: string;
}

/**
 * Evaluates reconciliation status across both legacy runs and post-PR#25 3-gate runs:
 * - Hard failure (`failed`):
 *   - |return_diff_pp| > 1.0 pp
 *   - OR trade quantity mismatch (qty_match_rate < 100 or max_qty_diff > 0)
 *   - OR calendar mismatch (calendar_match === false or calendar_coverage_pct < 100)
 *   - OR signal channel mismatch (signals.passed === false)
 * - Strict pass (`strict_pass`): `reconcile.passed === true` (all 3 gates within sub-basis-point tolerance)
 * - Approx pass (`approx_pass`): signals, quantities & calendar 100% aligned and |return_diff_pp| <= 1.0 pp
 *   (e.g., daily `open` vs official `10:30` minute fill tracking difference)
 */
export function evaluateReconcile(rec?: ReconcileReport | null): ReconcileUiEval {
  if (!rec) {
    return { tier: 'none', failed: false, shortLabel: '', badgeClass: '', reason: '' };
  }

  if (rec.passed === true) {
    return {
      tier: 'strict_pass',
      failed: false,
      shortLabel: '对账严格通过',
      badgeClass: 'badge-done',
      reason: '净值、日历、6路信号、成交股数与顺序全部精确吻合',
    };
  }

  const diff = rec.curve?.return_diff_pp;
  const qtyRate = rec.transactions?.qty_match_rate;
  const maxQtyDiff = rec.transactions?.max_qty_diff;
  const calMatch = rec.curve?.calendar_match;
  const calCov = rec.curve?.calendar_coverage_pct;
  const sigPassed = rec.signals?.passed;

  const reasons: string[] = [];
  if (diff !== null && diff !== undefined && Number.isFinite(diff) && Math.abs(diff) > 1.0) {
    reasons.push(`收益偏差 ${diff >= 0 ? '+' : ''}${diff.toFixed(2)}pp`);
  }
  if ((qtyRate !== undefined && qtyRate < 100) || (maxQtyDiff !== undefined && maxQtyDiff > 0)) {
    reasons.push(`股数一致率 ${qtyRate ?? '—'}% (最大差 ${maxQtyDiff ?? '—'}股)`);
  }
  if (calMatch === false || (calCov !== undefined && calCov < 100)) {
    reasons.push(`日历覆盖 ${calCov ?? '—'}%`);
  }
  if (sigPassed === false) {
    reasons.push('信号通道未100%对齐');
  }

  if (reasons.length > 0) {
    const diffTag =
      diff !== null && diff !== undefined && Number.isFinite(diff) && Math.abs(diff) > 1.0
        ? ` (${diff >= 0 ? '+' : ''}${diff.toFixed(1)}pp)`
        : qtyRate !== undefined && qtyRate < 100
          ? ' (股数偏差)'
          : '';
    return {
      tier: 'failed',
      failed: true,
      shortLabel: `对账未过${diffTag}`,
      badgeClass: 'badge-failed',
      reason: reasons.join(' · '),
    };
  }

  // Legacy run without `passed` boolean or `open` vs `10:30` sub-1pp tracking gap with 100% qty/signal/calendar
  const diffStr =
    diff !== null && diff !== undefined && Number.isFinite(diff)
      ? `${diff >= 0 ? '+' : ''}${diff.toFixed(2)}pp`
      : '≤1pp';
  return {
    tier: 'approx_pass',
    failed: false,
    shortLabel: `净值收敛 (${diffStr})`,
    badgeClass: 'badge-uploading',
    reason:
      rec.passed === false
        ? `日历、信号与股数一致，净值偏差 ${diffStr}（仅成交价未达 0.001% 严格分钟级门限）`
        : `相对聚宽官方收益差 ${diffStr}`,
  };
}

export interface FactorBadgeEval {
  show: boolean;
  isWarning: boolean;
  shortLabel: string;
  badgeClass: string;
  detailText: string;
}

export function evaluateFactorOverlay(status?: FactorOverlayStatus | null): FactorBadgeEval {
  if (!status) {
    return { show: false, isWarning: false, shortLabel: '', badgeClass: '', detailText: '' };
  }
  if (status === 'full') {
    return {
      show: true,
      isWarning: false,
      shortLabel: '复权因子 FULL',
      badgeClass: 'badge-done',
      detailText: '已加载完整真实复权因子覆盖',
    };
  }
  if (status === 'partial') {
    return {
      show: true,
      isWarning: true,
      shortLabel: '因子部分覆盖',
      badgeClass: 'badge-cancelled',
      detailText: '仅部分证券覆盖真实复权因子（其余仍为 1.0 占位），拆分/分红结果可能存在局部偏差',
    };
  }
  return {
    show: true,
    isWarning: true,
    shortLabel: '因子占位 1.0',
    badgeClass: 'badge-cancelled',
    detailText: '当前面板复权因子全为 1.0 占位（未加载真实补充因子），遇 ETF 拆分或分红将失真，不可作为对账终审依据',
  };
}
