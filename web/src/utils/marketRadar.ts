import type { NextOpenPreview, PaperHealthReport, PaperHolding } from '../types';

export type AssetBucketKey = 'a_equity' | 'qdii' | 'gold_comm' | 'long_bond' | 'cash_shield';

export interface AssetBucketHolding {
  code: string;
  name: string;
  weightPct: number;
}

export interface AssetBucketSummary {
  key: AssetBucketKey;
  label: string;
  shortLabel: string;
  color: string;
  currentWeightPct: number;
  targetWeightPct: number | null;
  deltaWeightPct: number | null;
  holdings: AssetBucketHolding[];
}

export interface DiagnosticCheckItem {
  key: 'diversification' | 'volatility_dd' | 'premium_crowding' | 'trend_cusum';
  title: string;
  level: 'good' | 'watch' | 'warn';
  badge: string;
  summary: string;
  gaugePct?: number; // 0..100 visual progress bar
}

export interface MarketRegimeDigest {
  postureTag: string;
  postureTone: 'offense' | 'balanced' | 'defense';
  headline: string;
  subline: string;
  riskExposurePct: number; // a_equity + qdii + gold_comm
  defensivePct: number; // long_bond + cash_shield
  buckets: AssetBucketSummary[];
  checks: DiagnosticCheckItem[];
  actionGuidance: string;
}

const CASH_SHIELD_CODES = new Set([
  '511360.XSHG', // 短融ETF
  '511880.XSHG', // 银华日利
  '511990.XSHG', // 华宝添益
]);

const LONG_BOND_CODES = new Set([
  '511260.XSHG', // 十年国债
  '511010.XSHG', // 五年国债
  '511090.XSHG', // 30年国债
  '511520.XSHG', // 政金债7-10年
  '511220.XSHG', // 城投债ETF
  '511380.XSHG', // 可转债ETF
  '511180.XSHG', // 上证转债ETF
]);

const GOLD_COMM_CODES = new Set([
  '518880.XSHG', // 黄金ETF
  '159934.XSHE', // 易方达黄金
  '518800.XSHG', // 国泰黄金
  '159985.XSHE', // 豆粕ETF
  '159980.XSHE', // 有色ETF
  '159981.XSHE', // 能源化工ETF
  '501018.XSHG', // 南方原油LOF
  '161226.XSHE', // 国投白银LOF
]);

const QDII_CODES = new Set([
  '513100.XSHG', // 纳指ETF
  '159941.XSHE', // 纳指ETF(广发)
  '513500.XSHG', // 标普500
  '513520.XSHG', // 日经ETF
  '513030.XSHG', // 德国ETF
  '513080.XSHG', // 法国CAC40
  '513050.XSHG', // 中概互联
  '159920.XSHE', // 恒生ETF
  '513180.XSHG', // 恒生科技
  '513330.XSHG', // 恒生互联
  '513130.XSHG', // 恒生科技
  '513690.XSHG', // 港股红利
  '513530.XSHG', // 港股红利
  '159509.XSHE', // 纳指科技
  '159518.XSHE', // 标普油气
  '513880.XSHG', // 日经225
  '164824.XSHE', // 印度LOF
]);

export function classifyAssetBucket(code: string, name?: string): AssetBucketKey {
  const c = String(code || '').trim().toUpperCase();
  if (CASH_SHIELD_CODES.has(c)) return 'cash_shield';
  if (LONG_BOND_CODES.has(c)) return 'long_bond';
  if (GOLD_COMM_CODES.has(c)) return 'gold_comm';
  if (QDII_CODES.has(c)) return 'qdii';

  const n = String(name || '');
  if (c.startsWith('511') || n.includes('国债') || n.includes('债') || n.includes('短融') || n.includes('日利')) {
    return n.includes('短融') || n.includes('日利') || n.includes('添益') || n.includes('货币')
      ? 'cash_shield'
      : 'long_bond';
  }
  if (c.startsWith('518') || n.includes('黄金') || n.includes('豆粕') || n.includes('有色') || n.includes('能化') || n.includes('原油')) {
    return 'gold_comm';
  }
  if (c.startsWith('513') || n.includes('纳指') || n.includes('标普') || n.includes('恒生') || n.includes('日经') || n.includes('德国') || n.includes('印度')) {
    return 'qdii';
  }
  return 'a_equity';
}

const BUCKET_META: Record<AssetBucketKey, { label: string; shortLabel: string; color: string }> = {
  a_equity: { label: 'A股宽基与行业', shortLabel: 'A股权益', color: '#38bdf8' },
  qdii: { label: '海外 QDII 权益', shortLabel: '海外QDII', color: '#a78bfa' },
  gold_comm: { label: '黄金与抗通胀商品', shortLabel: '黄金商品', color: '#fbbf24' },
  long_bond: { label: '利率与信用债', shortLabel: '中长债', color: '#34d399' },
  cash_shield: { label: '短融与现金盾牌', shortLabel: '短债/现金', color: '#64748b' },
};

const BUCKET_ORDER: AssetBucketKey[] = ['a_equity', 'qdii', 'gold_comm', 'long_bond', 'cash_shield'];

function num(v: unknown): number | null {
  if (v === null || v === undefined || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function buildMarketRegimeDigest(params: {
  holdings: Array<Pick<PaperHolding, 'code' | 'name' | 'weight_pct'>>;
  cashPct: number;
  health: PaperHealthReport | null;
  nextPreview: NextOpenPreview | null;
}): MarketRegimeDigest {
  const { holdings, cashPct, health, nextPreview } = params;

  const bucketHoldings: Record<AssetBucketKey, AssetBucketHolding[]> = {
    a_equity: [],
    qdii: [],
    gold_comm: [],
    long_bond: [],
    cash_shield: [],
  };
  const curWeights: Record<AssetBucketKey, number> = {
    a_equity: 0,
    qdii: 0,
    gold_comm: 0,
    long_bond: 0,
    cash_shield: Math.max(0, Number.isFinite(cashPct) ? cashPct : 0),
  };

  for (const h of holdings || []) {
    const wt = Math.max(0, Number(h.weight_pct) || 0);
    if (wt <= 0.001) continue;
    const key = classifyAssetBucket(h.code, h.name);
    curWeights[key] += wt;
    bucketHoldings[key].push({
      code: h.code,
      name: h.name || h.code,
      weightPct: wt,
    });
  }

  // Optional target weights breakdown from strategy_target_weights or target_weights
  const rawTargets =
    (nextPreview?.strategy_target_weights && Object.keys(nextPreview.strategy_target_weights).length > 0
      ? nextPreview.strategy_target_weights
      : nextPreview?.target_weights) || null;

  let tgtWeights: Record<AssetBucketKey, number> | null = null;
  if (rawTargets) {
    tgtWeights = { a_equity: 0, qdii: 0, gold_comm: 0, long_bond: 0, cash_shield: 0 };
    let sumTgt = 0;
    const nameMap = new Map<string, string>();
    for (const h of holdings || []) nameMap.set(h.code, h.name);
    for (const o of nextPreview?.orders || []) nameMap.set(o.code, o.name);
    for (const [code, wtVal] of Object.entries(rawTargets)) {
      const wt = Math.max(0, Number(wtVal) || 0);
      if (wt <= 0.001) continue;
      const key = classifyAssetBucket(code, nameMap.get(code));
      tgtWeights[key] += wt;
      sumTgt += wt;
    }
    if (sumTgt < 99.9) {
      tgtWeights.cash_shield += Math.max(0, 100 - sumTgt);
    }
  }

  const buckets: AssetBucketSummary[] = BUCKET_ORDER.map((key) => {
    const meta = BUCKET_META[key];
    const curW = Math.round(curWeights[key] * 10) / 10;
    const tgtW = tgtWeights ? Math.round(tgtWeights[key] * 10) / 10 : null;
    return {
      key,
      label: meta.label,
      shortLabel: meta.shortLabel,
      color: meta.color,
      currentWeightPct: curW,
      targetWeightPct: tgtW,
      deltaWeightPct: tgtW !== null ? Math.round((tgtW - curW) * 10) / 10 : null,
      holdings: bucketHoldings[key].sort((a, b) => b.weightPct - a.weightPct),
    };
  });

  const riskExposurePct = Math.round((curWeights.a_equity + curWeights.qdii + curWeights.gold_comm) * 10) / 10;
  const defensivePct = Math.round((curWeights.long_bond + curWeights.cash_shield) * 10) / 10;

  let postureTag = '攻守均衡姿态';
  let postureTone: 'offense' | 'balanced' | 'defense' = 'balanced';
  if (riskExposurePct >= 52) {
    postureTag = '顺风进攻姿态';
    postureTone = 'offense';
  } else if (defensivePct >= 62 || curWeights.cash_shield >= 45) {
    postureTag = '防御筑底姿态';
    postureTone = 'defense';
  }

  // 4 Plain-Language Diagnostic Checks
  const checks: DiagnosticCheckItem[] = [];

  // 1) Diversification / Cross-Asset Correlation
  const corr = num(health?.mean_pairwise_corr);
  const absZ = num(health?.absorption_zscore);
  const drPct = num(health?.dr_percentile);
  let divLevel: 'good' | 'watch' | 'warn' = 'good';
  let divBadge = '高度分散';
  let divSummary = '跨资产低相关对冲盾工作正常';
  if ((drPct !== null && drPct <= 10) || (corr !== null && corr >= 0.45) || (absZ !== null && absZ >= 2.0)) {
    divLevel = 'warn';
    divBadge = '同涨同跌警惕';
    divSummary = `资产相关性偏高（均相关 ${corr !== null ? corr.toFixed(2) : '—'}，吸收率Z ${absZ !== null ? absZ.toFixed(2) : '—'}），分散缓冲减弱，严守单券硬顶`;
  } else if ((drPct !== null && drPct <= 20) || (corr !== null && corr >= 0.28) || (absZ !== null && absZ >= 1.2)) {
    divLevel = 'watch';
    divBadge = '分散度略收窄';
    divSummary = `相关度温和抬升（均相关 ${corr !== null ? corr.toFixed(2) : '—'}），尚未触及系统性拥挤警报`;
  } else if (corr !== null) {
    divSummary = `持仓平均相关仅 ${corr.toFixed(2)}（吸收率Z ${absZ !== null ? absZ.toFixed(2) : '—'}），股/债/商品分散效果极佳`;
  }
  checks.push({
    key: 'diversification',
    title: '跨资产分散有效性',
    level: divLevel,
    badge: divBadge,
    summary: divSummary,
    gaugePct: corr !== null ? Math.min(100, Math.max(5, Math.round(Math.max(0, corr) * 160))) : undefined,
  });

  // 2) Volatility & Drawdown Budget
  const volRatio = num(health?.vol_ratio);
  const ddRatio = num(health?.dd_headroom_ratio);
  const curDd = num(health?.current_dd_pct);
  const refDd = num(health?.ref_max_dd_pct);
  const uwDays = num(health?.current_uw_days);
  let volLevel: 'good' | 'watch' | 'warn' = 'good';
  let volBadge = '低波预算充裕';
  let volSummary = '波动与回撤均处于策略舒适区';
  if ((ddRatio !== null && ddRatio >= 1.5) || (volRatio !== null && volRatio >= 2.0)) {
    volLevel = 'warn';
    volBadge = '高波/回撤承压';
    volSummary = `当前回撤 ${curDd !== null ? curDd.toFixed(2) : '—'}%（占参考 ${ddRatio !== null ? (ddRatio * 100).toFixed(0) : '—'}%），波动比 ${volRatio !== null ? volRatio.toFixed(2) : '—'}x，处于压力测试区`;
  } else if ((ddRatio !== null && ddRatio >= 1.0) || (volRatio !== null && volRatio >= 1.5)) {
    volLevel = 'watch';
    volBadge = '波动升温/磨底';
    volSummary = `回撤接近历史参考（${curDd !== null ? curDd.toFixed(2) : '—'}% vs ${refDd !== null ? refDd.toFixed(2) : '—'}%），波动比 ${volRatio !== null ? volRatio.toFixed(2) : '—'}x，属正常观察区`;
  } else {
    volSummary = `60日波动仅为历史常态 ${volRatio !== null ? volRatio.toFixed(2) : '—'}x，当前回撤 ${curDd !== null ? curDd.toFixed(2) : '—'}%（仅用掉 ${ddRatio !== null ? (ddRatio * 100).toFixed(0) : '—'}% 预算${uwDays !== null && uwDays > 0 ? `，水下 ${uwDays} 日` : ''}）`;
  }
  checks.push({
    key: 'volatility_dd',
    title: '波动率与回撤预算',
    level: volLevel,
    badge: volBadge,
    summary: volSummary,
    gaugePct: ddRatio !== null ? Math.min(100, Math.max(4, Math.round((ddRatio / 2.0) * 100))) : undefined,
  });

  // 3) QDII Premium & Market Crowding
  const maxPrem = num(health?.max_premium_pct);
  const maxPremCode = health?.max_premium_code;
  const volMult = num(health?.portfolio_vol_multiple);
  const oldCrowd = num(health?.portfolio_crowding_pct);
  let premLevel: 'good' | 'watch' | 'warn' = 'good';
  let premBadge = '溢价与热度安全';
  let premSummary = '无场内高溢价追高风险';
  if ((maxPrem !== null && maxPrem >= 5.0) || (volMult !== null && volMult >= 2.5)) {
    premLevel = 'warn';
    premBadge = '高溢价/成交过热';
    premSummary = `${maxPremCode || '持仓'} 场内溢价 ${maxPrem !== null ? maxPrem.toFixed(2) : '—'}%（已越 5% 高危线），切忌盘中追高买单`;
  } else if ((maxPrem !== null && maxPrem >= 3.0) || (volMult !== null && volMult >= 1.8) || (oldCrowd !== null && oldCrowd >= 70)) {
    premLevel = 'watch';
    premBadge = '局部偏热';
    premSummary = `最高溢价 ${maxPrem !== null ? maxPrem.toFixed(2) : '—'}%${maxPremCode ? ` (${maxPremCode})` : ''}，拥挤度分位 ${oldCrowd !== null ? oldCrowd.toFixed(1) : '—'}%，接近 3% 溢价降权区`;
  } else {
    premSummary = `最高场内溢价 ${maxPrem !== null ? maxPrem.toFixed(2) : '—'}%（远低于 3% 溢价降权线），篮子拥挤分位 ${oldCrowd !== null ? oldCrowd.toFixed(1) : '—'}%（清淡无拥挤）`;
  }
  checks.push({
    key: 'premium_crowding',
    title: 'QDII 溢价与成交拥挤',
    level: premLevel,
    badge: premBadge,
    summary: premSummary,
    gaugePct:
      maxPrem !== null
        ? Math.min(100, Math.max(4, Math.round((Math.max(0, maxPrem) / 5.0) * 100)))
        : oldCrowd !== null
          ? Math.min(100, Math.max(4, Math.round(oldCrowd)))
          : undefined,
  });

  // 4) Strategy Edge / CUSUM & 60D Sharpe
  const cusumAlert = Boolean(health?.cusum_alert);
  const shp60 = num(health?.rolling_60d_sharpe);
  const cusumAvail = Boolean(health?.cusum_available);
  let edgeLevel: 'good' | 'watch' | 'warn' = 'good';
  let edgeBadge = '因子未见衰减';
  let edgeSummary = '收益特征符合长期先验预期';
  if (cusumAlert) {
    edgeLevel = 'warn';
    edgeBadge = '下行漂移提示';
    edgeSummary = `CUSUM 下行漂移触发（近60日夏普 ${shp60 !== null ? shp60.toFixed(2) : '—'}），进入逆风校验期，建议观察但不随意改参`;
  } else if (shp60 !== null && shp60 < -0.5) {
    edgeLevel = 'watch';
    edgeBadge = '短期逆风磨底';
    edgeSummary = `近60日夏普 ${shp60.toFixed(2)} 偏弱，但未触发结构性衰减警报，属低波横盘期正常噪音`;
  } else if (shp60 !== null && shp60 >= 1.2) {
    edgeBadge = '顺风动能充沛';
    edgeSummary = `近60日夏普达 ${shp60.toFixed(2)}，策略处于明显顺风期且未见衰减漂移`;
  } else if (cusumAvail) {
    edgeSummary = `CUSUM 未触发下行漂移（近60日夏普 ${shp60 !== null ? shp60.toFixed(2) : '—'}），策略按正常纪律运行中`;
  } else {
    edgeSummary = '模拟盘样本积累中（<60 交易日），待满 60 日后自动激活先验 CUSUM 漂移检验';
  }
  checks.push({
    key: 'trend_cusum',
    title: '策略有效性 (CUSUM/夏普)',
    level: edgeLevel,
    badge: edgeBadge,
    summary: edgeSummary,
  });

  // Synthesize overall headline & action guidance
  const regime = health?.regime_level || 'calm';
  let headline = `${postureTag} · 市场平稳（策略舒适区）`;
  let subline = `风险资产合计 ${riskExposurePct.toFixed(1)}%（A股 ${curWeights.a_equity.toFixed(1)}% + 海外 ${curWeights.qdii.toFixed(1)}% + 黄金商品 ${curWeights.gold_comm.toFixed(1)}%），防守盾牌 ${defensivePct.toFixed(1)}%（中长债 ${curWeights.long_bond.toFixed(1)}% + 短融/现金 ${curWeights.cash_shield.toFixed(1)}%）`;
  let actionGuidance = '当前市场低波、低相关且无高溢价拥挤，按系统信号纪律持有/小幅再平衡即可，无需主观干预。';

  if (regime === 'hot') {
    headline = `${postureTag} · 市场升温过热（重点防追高与回撤）`;
    actionGuidance = '市场出现高波动、高溢价或相关性飙升信号；严禁盘中追高高溢价 QDII，按次日开盘价严格执行风控减仓。';
  } else if (regime === 'warm') {
    headline = `${postureTag} · 市场局部偏热（保持观察与仓位纪律）`;
    actionGuidance = '局部指标进入偏热观察区，但未破坏组合结构；按原定调仓单执行即可，留意高溢价或高拥挤单券。';
  } else if (postureTone === 'defense') {
    headline = `${postureTag} · 低波防守期（策略主动收缩风险敞口）`;
    actionGuidance = `策略已将 ${defensivePct.toFixed(1)}% 资金停泊在债券与短融安全垫，属于系统自动“等风来”的防御状态，切忌因短期横盘而手动追高加仓。`;
  } else if (postureTone === 'offense') {
    headline = `${postureTag} · 多资产顺风进攻（趋势敞口展开）`;
    actionGuidance = `系统已将 ${riskExposurePct.toFixed(1)}% 敞口展开至强势趋势/行业标的，按计划拿住主升段，让止盈与波动控仓机制自动护航。`;
  }

  return {
    postureTag,
    postureTone,
    headline,
    subline,
    riskExposurePct,
    defensivePct,
    buckets,
    checks,
    actionGuidance,
  };
}
