import { useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import type {
  ConditionalCorrelationMatrix,
  CurveArtifact,
  PositionsArtifact,
} from '../types';
import {
  CHART_COLORS,
  DARK_AXIS_LABEL,
  DARK_AXIS_LINE,
  DARK_LEGEND_BASE,
  DARK_SPLIT_LINE,
  useIsMobile,
} from '../utils/chartTheme';
import { resolveHoldingExperience } from '../utils/portfolioAnalytics';
import { EChartBox } from './EChartBox';

function fmtPct(v?: number | null, showPlus = true): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  const sign = showPlus && v > 0 ? '+' : '';
  return `${sign}${v.toFixed(2)}%`;
}

function toneClass(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'text-muted';
  return v >= 0 ? 'text-up' : 'text-down';
}

function corrCellStyle(val: number | null, mode: 'normal' | 'crisis' | 'delta', isDiag: boolean): React.CSSProperties {
  if (isDiag) {
    return {
      background: 'rgba(148, 163, 184, 0.14)',
      color: 'var(--text-muted)',
    };
  }
  if (val === null || !Number.isFinite(val)) {
    return {
      background: 'rgba(15, 23, 42, 0.45)',
      color: 'var(--text-muted)',
    };
  }
  if (mode === 'delta') {
    const intensity = Math.min(0.62, Math.abs(val) * 0.95 + 0.08);
    if (val > 0.05) {
      // Correlation spiked during crisis -> warning crimson
      return {
        background: `rgba(244, 63, 94, ${intensity.toFixed(2)})`,
        color: val >= 0.2 ? '#fff1f2' : '#fecdd3',
        fontWeight: val >= 0.2 ? 700 : 500,
      };
    }
    if (val < -0.05) {
      // Diversification improved during crisis -> emerald
      return {
        background: `rgba(16, 185, 129, ${intensity.toFixed(2)})`,
        color: '#d1fae5',
      };
    }
    return { background: 'rgba(51, 65, 85, 0.35)', color: 'var(--text-secondary)' };
  }

  // Normal or Crisis correlation in [-1, 1]
  const abs = Math.abs(val);
  const alpha = Math.min(0.68, abs * 0.65 + 0.06);
  if (val >= 0) {
    return {
      background: `rgba(244, 63, 94, ${alpha.toFixed(2)})`,
      color: abs > 0.55 ? '#fff1f2' : '#e2e8f0',
      fontWeight: abs > 0.7 ? 700 : 500,
    };
  }
  return {
    background: `rgba(14, 165, 233, ${alpha.toFixed(2)})`,
    color: abs > 0.45 ? '#e0f2fe' : '#e2e8f0',
    fontWeight: abs > 0.5 ? 700 : 500,
  };
}

export function CorrelationHeatmapMatrix({
  correlation,
  title = '常态 vs 危机下跌期条件相关性矩阵',
  subtitle,
}: {
  correlation: ConditionalCorrelationMatrix;
  title?: string;
  subtitle?: string;
}) {
  const [mode, setMode] = useState<'normal' | 'crisis' | 'delta'>('crisis');
  const labels = correlation.labels || [];
  if (labels.length < 2) return null;

  const matrix =
    mode === 'normal'
      ? correlation.normal
      : mode === 'crisis'
        ? correlation.crisis
        : correlation.delta;

  return (
    <div className="risk-subpanel">
      <div className="risk-subpanel-head">
        <div>
          <div className="risk-subpanel-title">{title}</div>
          <div className="text-muted" style={{ fontSize: 11.5, marginTop: 2 }}>
            {subtitle ||
              `危机日定义：组合单日跌幅最差 20% 区间（共 ${correlation.crisis_days} 天，阈值 ${
                correlation.crisis_threshold_pct !== null ? `${correlation.crisis_threshold_pct}%` : '—'
              }）；红色 Δρ > +0.20 提示大跌同跌风险`}
          </div>
        </div>
        <div className="track-workspace-bar" role="tablist" aria-label="相关性视角切换">
          {(
            [
              ['normal', '常态全期'],
              ['crisis', '危机下跌期'],
              ['delta', '危机飙升 Δρ'],
            ] as const
          ).map(([k, lbl]) => (
            <button
              key={k}
              type="button"
              role="tab"
              aria-selected={mode === k}
              className={`track-pill ${mode === k ? 'active' : ''}`}
              onClick={() => setMode(k)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      <div className="table-wrap" style={{ marginTop: 10 }}>
        <table className="data-table corr-matrix-table">
          <thead>
            <tr>
              <th className="sticky-col">腿 / 策略</th>
              {labels.map((lbl, idx) => (
                <th key={`h-${idx}`} className="num corr-col-hdr" title={lbl}>
                  {lbl.length > 10 ? `${lbl.slice(0, 9)}…` : lbl}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((rowLbl, i) => (
              <tr key={`r-${i}`}>
                <td className="sticky-col mono" style={{ fontWeight: 600 }} title={rowLbl}>
                  {rowLbl.length > 14 ? `${rowLbl.slice(0, 13)}…` : rowLbl}
                </td>
                {labels.map((_, j) => {
                  const val = matrix?.[i]?.[j] ?? null;
                  const isDiag = i === j;
                  const display =
                    isDiag
                      ? mode === 'delta'
                        ? '0.00'
                        : '1.00'
                      : val === null
                        ? '—'
                        : `${mode === 'delta' && val > 0 ? '+' : ''}${val.toFixed(2)}`;
                  return (
                    <td
                      key={`c-${i}-${j}`}
                      className="num mono corr-cell"
                      style={corrCellStyle(val, mode, isDiag)}
                      title={`${rowLbl} × ${labels[j]}: ${display}`}
                    >
                      {display}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

interface RiskEngineeringPanelProps {
  curve: CurveArtifact | null;
  positions: PositionsArtifact | null;
}

export function RiskEngineeringPanel({ curve, positions }: RiskEngineeringPanelProps) {
  const isMobile = useIsMobile(768);
  const experience = useMemo(() => (curve ? resolveHoldingExperience(curve) : null), [curve]);
  const risk = positions?.risk_analytics || null;

  const r1y = experience?.rolling_1y;
  const r6m = experience?.rolling_6m;

  const histOption = useMemo<EChartsOption>(() => {
    const bins = r1y?.histogram || [];
    if (!bins.length) return {};
    return {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: 'rgba(10, 15, 29, 0.94)',
        borderColor: 'rgba(56, 189, 248, 0.35)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
        formatter: (params: unknown) => {
          const arr = Array.isArray(params) ? params : [params];
          const p = arr[0] as { name?: string; value?: number } | undefined;
          if (!p) return '';
          const total = r1y?.count || 1;
          const pct = (((p.value || 0) / total) * 100).toFixed(1);
          return `<div style="font-family:monospace"><strong>持仓1年区间 ${p.name}</strong><br/>样本数: ${p.value} 天 (${pct}%)</div>`;
        },
      },
      grid: { left: 42, right: 16, top: 18, bottom: 34 },
      xAxis: {
        type: 'category',
        data: bins.map((b) => b.label),
        axisLine: DARK_AXIS_LINE,
        axisLabel: { ...DARK_AXIS_LABEL, interval: 0, fontSize: isMobile ? 10 : 11 },
      },
      yAxis: {
        type: 'value',
        axisLabel: DARK_AXIS_LABEL,
        splitLine: DARK_SPLIT_LINE,
      },
      series: [
        {
          name: '样本天数',
          type: 'bar',
          barMaxWidth: 38,
          data: bins.map((b) => ({
            value: b.count,
            itemStyle: {
              color: b.negative ? 'rgba(46, 189, 133, 0.78)' : 'rgba(255, 107, 122, 0.78)',
              borderRadius: [4, 4, 0, 0],
            },
          })),
        },
      ],
    };
  }, [r1y, isMobile]);

  const sleeveBarOption = useMemo<EChartsOption>(() => {
    const sleeves = risk?.sleeves || [];
    if (!sleeves.length) return {};
    return {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: 'rgba(10, 15, 29, 0.94)',
        borderColor: 'rgba(56, 189, 248, 0.35)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
      },
      legend: { ...DARK_LEGEND_BASE, top: 0 },
      grid: { left: 46, right: 16, top: 34, bottom: 36 },
      xAxis: {
        type: 'category',
        data: sleeves.map((s) => s.name),
        axisLine: DARK_AXIS_LINE,
        axisLabel: { ...DARK_AXIS_LABEL, interval: 0, rotate: isMobile && sleeves.length > 4 ? 22 : 0 },
      },
      yAxis: {
        type: 'value',
        axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
        splitLine: DARK_SPLIT_LINE,
      },
      series: [
        {
          name: '平均仓位 %',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: CHART_COLORS.benchmark, borderRadius: [3, 3, 0, 0] },
          data: sleeves.map((s) => s.avg_weight_pct),
        },
        {
          name: '收益贡献 %',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: CHART_COLORS.excess, borderRadius: [3, 3, 0, 0] },
          data: sleeves.map((s) => s.return_contrib_pct),
        },
        {
          name: '风险贡献 RC %',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: CHART_COLORS.drawdown, borderRadius: [3, 3, 0, 0] },
          data: sleeves.map((s) => s.risk_contrib_pct),
        },
      ],
    };
  }, [risk, isMobile]);

  if (!curve) {
    return (
      <div className="text-muted" style={{ padding: 24, textAlign: 'center' }}>
        暂未获取到完整净值曲线，无法计算风险工程与持有体感指标。
      </div>
    );
  }

  return (
    <div className="stack-v">
      {/* Section 1: Holding Experience KPIs */}
      <div className="risk-subpanel">
        <div className="risk-subpanel-head">
          <div>
            <div className="risk-subpanel-title">个人资金持有体感分布 // HOLDING EXPERIENCE</div>
            <div className="text-muted" style={{ fontSize: 11.5, marginTop: 2 }}>
              检验在任意交易日买入并坚持持有 1 年（244 交易日）或 6 个月（122 交易日）的真实胜率与极端坏运气下界
            </div>
          </div>
        </div>

        <div className="kpi-grid risk-kpi-grid" style={{ marginTop: 12 }}>
          <div className="kpi-card">
            <div className="kpi-label">任意日入场持1年胜率</div>
            <div className={`kpi-value mono ${(r1y?.win_rate_pct ?? 0) >= 70 ? 'text-brand' : 'text-warn'}`}>
              {r1y?.count ? `${r1y.win_rate_pct?.toFixed(1)}%` : '样本<1年'}
            </div>
            <div className="kpi-sub mono">
              {r1y?.count ? `有效滚动窗口 ${r1y.count} 天` : '需 >= 245 交易日'}
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">持1年中位数 / 均值回报</div>
            <div className={`kpi-value mono ${toneClass(r1y?.median_pct)}`}>
              {r1y?.count ? fmtPct(r1y.median_pct) : '—'}
            </div>
            <div className="kpi-sub mono">
              {r1y?.count ? `均值 ${fmtPct(r1y.mean_pct)} · P75 ${fmtPct(r1y.p75_pct)}` : '—'}
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">持1年最差5% / 极端最差</div>
            <div className={`kpi-value mono ${toneClass(r1y?.p05_pct)}`}>
              {r1y?.count ? fmtPct(r1y.p05_pct) : '—'}
            </div>
            <div className="kpi-sub mono" title={r1y?.min_start ? `${r1y.min_start} ~ ${r1y.min_end}` : undefined}>
              {r1y?.count ? `极值 ${fmtPct(r1y.min_pct)} (${r1y.min_start?.slice(2)})` : '—'}
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-label">任意日入场持6个月体验</div>
            <div className={`kpi-value mono ${(r6m?.win_rate_pct ?? 0) >= 65 ? 'text-brand' : 'text-warn'}`}>
              {r6m?.count ? `${r6m.win_rate_pct?.toFixed(1)}%` : '样本<半年'}
            </div>
            <div className="kpi-sub mono">
              {r6m?.count ? `中位 ${fmtPct(r6m.median_pct)} · 最差 ${fmtPct(r6m.min_pct)}` : '需 >= 123 交易日'}
            </div>
          </div>
        </div>

        {r1y?.histogram && r1y.histogram.length > 0 && (
          <div style={{ marginTop: 14 }}>
            <div className="text-muted mono" style={{ fontSize: 11, marginBottom: 4 }}>
              ROLLING 244D RETURN DISTRIBUTION // 任意日入场持有 1 年回报分布
            </div>
            <EChartBox option={histOption} height={isMobile ? 210 : 230} />
          </div>
        )}
      </div>

      {/* Section 2: Top 5 Drawdowns & Dynamic Regimes */}
      <div className="risk-two-col">
        <div className="risk-subpanel">
          <div className="risk-subpanel-title">TOP 5 历史水下回撤与修复期 // UNDERWATER EPISODES</div>
          <div className="table-wrap" style={{ marginTop: 10 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>峰值日 → 谷底日</th>
                  <th>修复日</th>
                  <th className="num">最大深度</th>
                  <th className="num">下跌/水下天</th>
                </tr>
              </thead>
              <tbody>
                {(experience?.top_drawdowns || []).length === 0 ? (
                  <tr>
                    <td colSpan={4} className="text-muted" style={{ textAlign: 'center', padding: 16 }}>
                      暂无超过 -1% 的显著回撤区间
                    </td>
                  </tr>
                ) : (
                  experience!.top_drawdowns.map((ep, idx) => (
                    <tr key={`${ep.peak_date}-${idx}`}>
                      <td className="mono" style={{ fontSize: 12 }}>
                        {ep.peak_date.slice(2)} → {ep.trough_date.slice(2)}
                      </td>
                      <td className="mono" style={{ fontSize: 12 }}>
                        {ep.recovered && ep.recovery_date ? (
                          ep.recovery_date.slice(2)
                        ) : (
                          <span className="text-warn">未修复</span>
                        )}
                      </td>
                      <td className="num mono text-down">{ep.depth_pct.toFixed(2)}%</td>
                      <td className="num mono">
                        {ep.peak_to_trough_days}d / <strong>{ep.underwater_days}d</strong>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="risk-subpanel">
          <div className="risk-subpanel-title">动态基准牛熊自动切片 (±15% 峰谷) // DYNAMIC REGIMES</div>
          <div className="table-wrap" style={{ marginTop: 10 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>区间 / 周期</th>
                  <th className="num">策略</th>
                  <th className="num">基准</th>
                  <th className="num">超额</th>
                  <th className="num">段内回撤</th>
                </tr>
              </thead>
              <tbody>
                {(experience?.regimes || []).map((rg, idx) => (
                  <tr key={`${rg.start_date}-${idx}`}>
                    <td className="mono" style={{ fontSize: 12 }}>
                      <span
                        className={`badge ${rg.kind === 'bull' ? 'badge-bull' : 'badge-bear'}`}
                        style={{ marginRight: 6, fontSize: 10, padding: '1px 5px' }}
                      >
                        {rg.kind === 'bull' ? '牛' : '熊'}
                      </span>
                      {rg.start_date.slice(2)}~{rg.end_date.slice(2)}
                    </td>
                    <td className={`num mono ${toneClass(rg.strategy_pct)}`}>{fmtPct(rg.strategy_pct)}</td>
                    <td className={`num mono ${toneClass(rg.benchmark_pct)}`}>{fmtPct(rg.benchmark_pct)}</td>
                    <td className={`num mono ${toneClass(rg.excess_pct)}`}>{fmtPct(rg.excess_pct)}</td>
                    <td className="num mono text-down">{rg.strategy_max_dd_pct.toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Section 3: Sleeve Return Attribution vs Euler Risk Contribution (RC%) */}
      {risk && risk.sleeves.length > 0 ? (
        <>
          <div className="risk-subpanel">
            <div className="risk-subpanel-head">
              <div>
                <div className="risk-subpanel-title">
                  子腿收益贡献 vs 欧拉风险贡献 (RC%) // SLEEVE ATTRIBUTION
                </div>
                <div className="text-muted" style={{ fontSize: 11.5, marginTop: 2 }}>
                  Cariño 对数归因收益贡献 vs 欧拉风险预算占比（ΣRC% ≈ 100%）；最大回撤窗：{risk.max_dd_window.peak_date} ~{' '}
                  {risk.max_dd_window.trough_date} ({risk.max_dd_window.depth_pct.toFixed(2)}%)
                </div>
              </div>
            </div>

            <div style={{ marginTop: 10 }}>
              <EChartBox option={sleeveBarOption} height={isMobile ? 230 : 260} />
            </div>

            <div className="table-wrap" style={{ marginTop: 12 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th className="sticky-col">子腿 / 资产</th>
                    <th className="num">均仓 / 峰值</th>
                    <th className="num">收益贡献</th>
                    <th className="num">风险贡献 RC%</th>
                    <th className="num">最大回撤贡献</th>
                    <th className="num">独立年化波动</th>
                  </tr>
                </thead>
                <tbody>
                  {risk.sleeves.map((s) => (
                    <tr key={s.name}>
                      <td className="sticky-col" style={{ fontWeight: 600 }}>
                        {s.name}
                      </td>
                      <td className="num mono">
                        {s.avg_weight_pct.toFixed(1)}% / {s.max_weight_pct.toFixed(1)}%
                      </td>
                      <td className={`num mono ${toneClass(s.return_contrib_pct)}`}>
                        {fmtPct(s.return_contrib_pct)}
                      </td>
                      <td
                        className={`num mono ${
                          s.risk_contrib_pct >= 45 ? 'text-warn' : s.risk_contrib_pct < 0 ? 'text-brand' : ''
                        }`}
                      >
                        <strong>{s.risk_contrib_pct.toFixed(1)}%</strong>
                      </td>
                      <td className={`num mono ${toneClass(s.dd_contrib_pct)}`}>
                        {fmtPct(s.dd_contrib_pct)}
                      </td>
                      <td className="num mono">{s.standalone_ann_vol_pct.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {risk.correlation && risk.correlation.labels.length >= 2 && (
            <CorrelationHeatmapMatrix correlation={risk.correlation} />
          )}
        </>
      ) : (
        <div className="alert-box" style={{ fontSize: 12.5 }}>
          当前任务运行于 Phase 2 风险归因引擎上线之前，因此仅展示基于净值曲线计算的持有体感、Top 5 水下期与动态牛熊切片；
          <strong>后续新提交的回测将自动生成子腿欧拉风险贡献（RC%）与危机条件相关性矩阵。</strong>
        </div>
      )}
    </div>
  );
}
