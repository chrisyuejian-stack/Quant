import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import type { AlignedCurve, JobWithRun } from '../types';
import {
  CHART_COLORS,
  compactJobId,
  DARK_AXIS_LABEL,
  DARK_AXIS_LINE,
  DARK_LEGEND_BASE,
  DARK_SPLIT_LINE,
  darkDataZoom,
  darkTooltip,
  useIsMobile,
  type LegendChipItem,
  type LinePattern,
} from '../utils/chartTheme';
import {
  runPortfolioBlend,
  type BlendRebalanceFreq,
  type BlendWeightMode,
} from '../utils/portfolioAnalytics';
import { SeriesLegendBar } from './ChartLegendBar';
import { EChartBox } from './EChartBox';
import { CorrelationHeatmapMatrix } from './RiskEngineeringPanel';

interface PortfolioBlenderPanelProps {
  items: JobWithRun[];
  dates: string[];
  curves: Record<string, AlignedCurve | null>;
}

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

function toneClass(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'text-muted';
  return v >= 0 ? 'text-up' : 'text-down';
}

export function PortfolioBlenderPanel({ items, dates, curves }: PortfolioBlenderPanelProps) {
  const isMobile = useIsMobile(768);
  const [weightMode, setWeightMode] = useState<BlendWeightMode>('inv_vol');
  const [rebalance, setRebalance] = useState<BlendRebalanceFreq>('monthly');
  const [costBps, setCostBps] = useState<number>(5);
  const [customWeights, setCustomWeights] = useState<Record<string, number>>({});

  // Initialize equal custom weights whenever selected job set changes
  useEffect(() => {
    setCustomWeights((prev) => {
      const next: Record<string, number> = {};
      const defaultW = items.length ? Math.round(100 / items.length) : 50;
      for (const it of items) {
        next[it.job.job_id] = prev[it.job.job_id] ?? defaultW;
      }
      return next;
    });
  }, [items]);

  const legs = useMemo(
    () =>
      items.map((it, idx) => ({
        job_id: it.job.job_id,
        label: `[${String.fromCharCode(65 + idx)}] ${compactJobId(it.job.job_id).shortLabel}`,
        color: CHART_COLORS.compare[idx % CHART_COLORS.compare.length]!,
        curve: curves[it.job.job_id] ?? null,
      })),
    [items, curves],
  );

  const blend = useMemo(
    () => runPortfolioBlend(dates, legs, weightMode, customWeights, rebalance, costBps),
    [dates, legs, weightMode, customWeights, rebalance, costBps],
  );

  const { chartOption, legendChips } = useMemo<{
    chartOption: EChartsOption;
    legendChips: LegendChipItem[];
  }>(() => {
    if (!blend) return { chartOption: {}, legendChips: [] };

    const blendColor = '#facc15'; // Gold highlight for synthesized meta-portfolio
    const blendName = '★ 合成母组合';
    const blendDdName = '★ 合成回撤';
    const patternMap: Record<string, LinePattern> = {
      [blendName]: 'solid',
      [blendDdName]: 'area',
    };
    const chips: LegendChipItem[] = [
      {
        name: blendName,
        color: blendColor,
        pattern: 'solid',
        valueText: fmtPct(blend.metrics.total_return_pct),
      },
    ];

    const retSeries: NonNullable<EChartsOption['series']> = [
      {
        name: blendName,
        type: 'line',
        color: blendColor,
        itemStyle: { color: blendColor },
        showSymbol: false,
        data: blend.blend_ret,
        z: 5,
        lineStyle: { width: 2.8, color: blendColor },
      },
    ];
    const ddSeries: NonNullable<EChartsOption['series']> = [
      {
        name: blendDdName,
        type: 'line',
        color: blendColor,
        itemStyle: { color: blendColor },
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        z: 5,
        data: blend.blend_drawdown,
        lineStyle: { width: 1.8, color: blendColor },
        areaStyle: { color: 'rgba(250, 204, 21, 0.16)' },
      },
    ];

    blend.components.forEach((comp) => {
      patternMap[comp.label] = 'solid';
      chips.push({
        name: `${comp.label} (${comp.weight_pct.toFixed(0)}%)`,
        color: comp.color,
        pattern: 'solid',
        valueText: fmtPct(comp.total_return_pct),
      });
      retSeries.push({
        name: comp.label,
        type: 'line',
        color: comp.color,
        itemStyle: { color: comp.color },
        showSymbol: false,
        data: blend.leg_rebased_ret[comp.job_id] || [],
        lineStyle: { width: 1.4, opacity: 0.75, color: comp.color },
      });
      ddSeries.push({
        name: `${comp.label} 回撤`,
        type: 'line',
        color: comp.color,
        itemStyle: { color: comp.color },
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        data: blend.leg_rebased_dd[comp.job_id] || [],
        lineStyle: { width: 1.1, opacity: 0.65, color: comp.color },
      });
    });

    if (blend.benchmark_ret.some((v) => v !== null)) {
      const bmName = '基准 (对齐区间)';
      patternMap[bmName] = 'dashed';
      const lastBm = [...blend.benchmark_ret].reverse().find((v) => v !== null) ?? null;
      chips.push({
        name: bmName,
        color: CHART_COLORS.benchmark,
        pattern: 'dashed',
        valueText: fmtPct(lastBm),
      });
      retSeries.push({
        name: bmName,
        type: 'line',
        color: CHART_COLORS.benchmark,
        itemStyle: { color: CHART_COLORS.benchmark },
        showSymbol: false,
        data: blend.benchmark_ret,
        lineStyle: { width: 1.3, type: 'dashed', color: CHART_COLORS.benchmark },
      });
    }

    return {
      legendChips: chips,
      chartOption: {
        backgroundColor: 'transparent',
        tooltip: darkTooltip(patternMap, '%', isMobile),
        legend: isMobile ? { show: false } : { ...DARK_LEGEND_BASE, type: 'scroll' },
        axisPointer: { link: [{ xAxisIndex: 'all' }] },
        grid: isMobile
          ? [
              { left: 44, right: 16, top: 12, height: '54%' },
              { left: 44, right: 16, top: '69%', height: '19%' },
            ]
          : [
              { left: 54, right: 18, top: 34, height: '52%' },
              { left: 54, right: 18, top: '66%', height: '21%' },
            ],
        dataZoom: darkDataZoom([0, 1], isMobile),
        xAxis: [
          {
            type: 'category',
            data: blend.dates,
            boundaryGap: false,
            axisLine: DARK_AXIS_LINE,
            axisLabel: { show: false },
          },
          {
            type: 'category',
            gridIndex: 1,
            data: blend.dates,
            boundaryGap: false,
            axisLine: DARK_AXIS_LINE,
            axisLabel: {
              ...DARK_AXIS_LABEL,
              hideOverlap: true,
              formatter: isMobile ? (v: string) => v.slice(2) : undefined,
            },
          },
        ],
        yAxis: [
          {
            type: 'value',
            axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
            splitLine: DARK_SPLIT_LINE,
          },
          {
            type: 'value',
            gridIndex: 1,
            max: 0,
            axisLabel: { ...DARK_AXIS_LABEL, formatter: '{value}%' },
            splitLine: DARK_SPLIT_LINE,
          },
        ],
        series: [...retSeries, ...ddSeries],
      },
    };
  }, [blend, isMobile]);

  if (!blend) {
    return (
      <div className="alert-box alert-warn">
        所选策略的<strong>公共重叠交易日</strong>不足 5 天，无法合成母组合（请勾选时间区间有重叠的 2~4 个任务）。
      </div>
    );
  }

  const m = blend.metrics;

  return (
    <div className="stack-v">
      {/* Control Bar */}
      <div className="risk-subpanel">
        <div className="blender-controls">
          <div className="blender-control-group">
            <span className="blender-label">配权引擎</span>
            <div className="track-workspace-bar">
              {(
                [
                  ['inv_vol', '等波风险平价'],
                  ['equal', '等权 1/N'],
                  ['custom', '自定义权重'],
                ] as const
              ).map(([k, lbl]) => (
                <button
                  key={k}
                  type="button"
                  className={`track-pill ${weightMode === k ? 'active' : ''}`}
                  onClick={() => setWeightMode(k)}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          <div className="blender-control-group">
            <span className="blender-label">再平衡</span>
            <div className="track-workspace-bar">
              {(
                [
                  ['monthly', '月度'],
                  ['quarterly', '季度'],
                  ['none', '不调仓'],
                ] as const
              ).map(([k, lbl]) => (
                <button
                  key={k}
                  type="button"
                  className={`track-pill ${rebalance === k ? 'active' : ''}`}
                  onClick={() => setRebalance(k)}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          <div className="blender-control-group">
            <span className="blender-label">再平衡单边成本</span>
            <div className="track-workspace-bar">
              {[0, 5, 10].map((bps) => (
                <button
                  key={bps}
                  type="button"
                  className={`track-pill ${costBps === bps ? 'active' : ''}`}
                  onClick={() => setCostBps(bps)}
                >
                  {bps} bps
                </button>
              ))}
            </div>
          </div>
        </div>

        {weightMode === 'custom' && (
          <div className="blender-sliders">
            {legs.map((leg) => {
              const rawVal = customWeights[leg.job_id] ?? 50;
              const eff = blend.components.find((c) => c.job_id === leg.job_id)?.weight_pct ?? 0;
              return (
                <label key={leg.job_id} className="blender-slider-row">
                  <span className="mono" style={{ color: leg.color, fontSize: 12, minWidth: 150 }}>
                    {leg.label}
                  </span>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    step={5}
                    value={rawVal}
                    onChange={(e) =>
                      setCustomWeights((prev) => ({ ...prev, [leg.job_id]: Number(e.target.value) }))
                    }
                    style={{ flex: 1, accentColor: leg.color }}
                  />
                  <span className="mono" style={{ width: 58, textAlign: 'right', fontSize: 12 }}>
                    {eff.toFixed(1)}%
                  </span>
                </label>
              );
            })}
          </div>
        )}

        <div className="text-muted mono" style={{ fontSize: 11.5, marginTop: 10 }}>
          公共重叠区间：{blend.dates[0]} ~ {blend.dates[blend.dates.length - 1]}（共 {blend.common_days} 交易日） · 估算年化换手{' '}
          {m.est_annual_turnover_pct.toFixed(1)}% · 累计成本拖累 -{m.est_cost_drag_pct.toFixed(2)}%
        </div>
      </div>

      {/* Blended KPI Strip */}
      <div className="kpi-grid risk-kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">★ 母组合累计 / 年化</div>
          <div className={`kpi-value mono ${toneClass(m.total_return_pct)}`}>{fmtPct(m.total_return_pct)}</div>
          <div className="kpi-sub mono">年化 {fmtPct(m.annualized_return_pct)} · 波动 {m.ann_vol_pct.toFixed(1)}%</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">★ 母组合最大回撤</div>
          <div className="kpi-value mono text-down">{m.max_drawdown_pct.toFixed(2)}%</div>
          <div className={`kpi-sub mono ${m.dd_compression_pp >= 0 ? 'text-brand' : 'text-warn'}`}>
            回撤压缩 {m.dd_compression_pp >= 0 ? '+' : ''}
            {m.dd_compression_pp.toFixed(2)} pp
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">★ 母组合夏普 (rf=4%)</div>
          <div className="kpi-value mono">{m.sharpe_rf04.toFixed(3)}</div>
          <div className={`kpi-sub mono ${m.sharpe_lift >= 0 ? 'text-brand' : 'text-warn'}`}>
            分散增益 {m.sharpe_lift >= 0 ? '+' : ''}
            {m.sharpe_lift.toFixed(3)}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">★ 卡玛 / 最长水下期</div>
          <div className="kpi-value mono">{m.calmar !== null ? m.calmar.toFixed(2) : '—'}</div>
          <div className="kpi-sub mono">最长水下 {m.max_underwater_days} 交易日</div>
        </div>
      </div>

      {/* Blended Equity & Drawdown Chart */}
      <div className="risk-subpanel">
        <div className="risk-subpanel-title">母组合 vs 子策略 公共区间净值与回撤联动 // META-PORTFOLIO</div>
        <div style={{ marginTop: 8 }}>
          <SeriesLegendBar items={legendChips} />
          <EChartBox option={chartOption} height={isMobile ? 350 : 410} />
        </div>
      </div>

      {/* Component Weight vs Return vs Euler RC Table */}
      <div className="risk-subpanel">
        <div className="risk-subpanel-title">子策略配权 vs 收益贡献 vs 风险贡献 (RC%) // ALLOCATION MATRIX</div>
        <div className="table-wrap" style={{ marginTop: 10 }}>
          <table className="data-table">
            <thead>
              <tr>
                <th className="sticky-col">子策略</th>
                <th className="num">目标权重</th>
                <th className="num">区间收益</th>
                <th className="num">最大回撤</th>
                <th className="num">年化波动</th>
                <th className="num">收益贡献</th>
                <th className="num">风险贡献 RC%</th>
              </tr>
            </thead>
            <tbody>
              {blend.components.map((c) => (
                <tr key={c.job_id}>
                  <td className="sticky-col mono" style={{ color: c.color, fontWeight: 600 }}>
                    {c.label}
                  </td>
                  <td className="num mono">
                    <strong>{c.weight_pct.toFixed(1)}%</strong>
                  </td>
                  <td className={`num mono ${toneClass(c.total_return_pct)}`}>{fmtPct(c.total_return_pct)}</td>
                  <td className="num mono text-down">{c.max_drawdown_pct.toFixed(2)}%</td>
                  <td className="num mono">{c.ann_vol_pct.toFixed(1)}%</td>
                  <td className={`num mono ${toneClass(c.return_contrib_pct)}`}>{fmtPct(c.return_contrib_pct)}</td>
                  <td className="num mono">
                    <strong>{c.risk_contrib_pct.toFixed(1)}%</strong>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Strategy-pair Normal vs Crisis Conditional Correlation */}
      <CorrelationHeatmapMatrix
        correlation={blend.correlation}
        title="子策略间 常态 vs 危机下跌期条件相关性矩阵"
        subtitle={`基于公共重叠区间（${blend.common_days} 天），危机日为合成组合最差 20% 交易日（共 ${blend.correlation.crisis_days} 天，阈值 ${blend.correlation.crisis_threshold_pct}%）`}
      />
    </div>
  );
}
