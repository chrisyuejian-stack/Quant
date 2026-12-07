import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { getArtifact } from '../api/client';
import type { CurveArtifact, JobWithRun } from '../types';
import { EChartBox } from './EChartBox';

interface CompareViewProps {
  allDoneJobs: JobWithRun[];
  selectedIds: string[];
  onChangeSelected: (ids: string[]) => void;
}

const COLORS = ['#1d4ed8', '#0f766e', '#d97706', '#dc2626'];

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

function fmtDelta(v?: number | null, base?: number | null, suffix = ' pp'): string {
  if (v === null || v === undefined || base === null || base === undefined) return '—';
  const d = v - base;
  return `${d >= 0 ? '+' : ''}${d.toFixed(2)}${suffix}`;
}

export function CompareView({ allDoneJobs, selectedIds, onChangeSelected }: CompareViewProps) {
  const [curves, setCurves] = useState<Record<string, CurveArtifact>>({});

  const effectiveIds = useMemo(() => {
    if (selectedIds.length >= 2) return selectedIds.slice(0, 4);
    return allDoneJobs.slice(0, 2).map((x) => x.job.job_id);
  }, [selectedIds, allDoneJobs]);

  const items = useMemo(
    () => effectiveIds.map((id) => allDoneJobs.find((x) => x.job.job_id === id)).filter((x): x is JobWithRun => Boolean(x)),
    [effectiveIds, allDoneJobs],
  );

  useEffect(() => {
    let active = true;
    Promise.all(
      effectiveIds.map(async (id) => {
        const c = await getArtifact<CurveArtifact>(id, 'curve.json');
        return [id, c] as const;
      }),
    ).then((pairs) => {
      if (!active) return;
      const next: Record<string, CurveArtifact> = {};
      pairs.forEach(([id, c]) => {
        if (c) next[id] = c;
      });
      setCurves(next);
    });
    return () => {
      active = false;
    };
  }, [effectiveIds]);

  // All differing parameter keys across selected jobs
  const paramKeys = useMemo(() => {
    const keys = new Set<string>();
    items.forEach(({ job }) => {
      Object.keys(job.params_override || {}).forEach((k) => keys.add(k));
    });
    return Array.from(keys).sort();
  }, [items]);

  const overlayOption = useMemo<EChartsOption>(() => {
    const base = items[0] ? curves[items[0].job.job_id] : null;
    if (!base) return {};
    const series: EChartsOption['series'] = items.map((it, idx) => ({
      name: it.job.job_id,
      type: 'line',
      showSymbol: false,
      data: curves[it.job.job_id]?.strategy_ret || [],
      lineStyle: { width: idx === 0 ? 2.4 : 1.9, color: COLORS[idx % COLORS.length] },
    }));
    series.push({
      name: '基准(中证1000)',
      type: 'line',
      showSymbol: false,
      data: base.benchmark_ret,
      lineStyle: { width: 1.3, type: 'dashed', color: '#94a3b8' },
    });
    return {
      tooltip: { trigger: 'axis' },
      legend: { top: 0, type: 'scroll' },
      grid: { left: 52, right: 20, top: 38, bottom: 44 },
      dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 4, height: 18 }],
      xAxis: { type: 'category', data: base.dates },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
      series,
    };
  }, [items, curves]);

  const relativeOption = useMemo<EChartsOption>(() => {
    const baseItem = items[0];
    const baseCurve = baseItem ? curves[baseItem.job.job_id] : null;
    if (!baseCurve || items.length < 2) return {};
    const baseEq = baseCurve.strategy_ret.map((r) => 1 + r / 100);
    return {
      tooltip: { trigger: 'axis' },
      legend: { top: 0, type: 'scroll' },
      grid: { left: 52, right: 20, top: 36, bottom: 32 },
      xAxis: { type: 'category', data: baseCurve.dates },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
      series: items.slice(1).map((it, idx) => {
        const c = curves[it.job.job_id];
        const rel = c
          ? c.strategy_ret.map((r, i) => {
              const b = baseEq[i] || 1;
              return Number((((1 + r / 100) / b - 1) * 100).toFixed(2));
            })
          : [];
        return {
          name: `${it.job.job_id} / 基线 - 1`,
          type: 'line',
          showSymbol: false,
          data: rel,
          lineStyle: { width: 2, color: COLORS[(idx + 1) % COLORS.length] },
        };
      }),
    };
  }, [items, curves]);

  if (allDoneJobs.length < 2) {
    return (
      <div className="panel">
        <div className="panel-body" style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>
          至少需要 2 个已完成的回测任务才能开展 A/B 对比。
        </div>
      </div>
    );
  }

  const baseRun = items[0]?.run;

  return (
    <div className="stack-v">
      <section className="panel">
        <div className="panel-header">
          <h1 className="panel-title">A/B 多任务对比（首个选中任务为基线 A）</h1>
          <div className="toolbar">
            {allDoneJobs.slice(0, 8).map(({ job }) => {
              const active = effectiveIds.includes(job.job_id);
              return (
                <button
                  key={job.job_id}
                  type="button"
                  className={`btn btn-sm mono ${active ? 'btn-primary' : ''}`}
                  onClick={() => {
                    if (active) {
                      if (effectiveIds.length > 2) onChangeSelected(effectiveIds.filter((x) => x !== job.job_id));
                    } else if (effectiveIds.length < 4) {
                      onChangeSelected([...effectiveIds, job.job_id]);
                    }
                  }}
                >
                  {job.job_id}
                </button>
              );
            })}
          </div>
        </div>

        <div className="panel-body stack-v">
          {/* Metrics + Segments comparison table */}
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>指标</th>
                  {items.map((it, idx) => (
                    <th key={it.job.job_id} className="num">
                      <span className="mono">{idx === 0 ? '[基线 A] ' : `[变体 ${String.fromCharCode(65 + idx)}] `}{it.job.job_id}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>策略文件</td>
                  {items.map((it) => (
                    <td key={it.job.job_id} className="num mono">{it.job.strategy.split('/').pop()}</td>
                  ))}
                </tr>
                <tr>
                  <td>总收益（相对基线）</td>
                  {items.map((it, idx) => (
                    <td key={it.job.job_id} className="num mono">
                      <strong className={(it.run?.total_return_pct ?? 0) >= 0 ? 'text-pos' : 'text-neg'}>
                        {fmtPct(it.run?.total_return_pct)}
                      </strong>
                      {idx > 0 && (
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {fmtDelta(it.run?.total_return_pct, baseRun?.total_return_pct)}
                        </div>
                      )}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td>最大回撤（相对基线）</td>
                  {items.map((it, idx) => (
                    <td key={it.job.job_id} className="num mono text-neg">
                      {it.run?.max_drawdown_pct !== undefined && it.run?.max_drawdown_pct !== null
                        ? `${it.run.max_drawdown_pct.toFixed(2)}%`
                        : '—'}
                      {idx > 0 && (
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {fmtDelta(it.run?.max_drawdown_pct, baseRun?.max_drawdown_pct)}
                        </div>
                      )}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td>夏普比率 (rf=4%)</td>
                  {items.map((it, idx) => (
                    <td key={it.job.job_id} className="num mono">
                      {it.run?.sharpe_rf04?.toFixed(3) ?? '—'}
                      {idx > 0 && (
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {fmtDelta(it.run?.sharpe_rf04, baseRun?.sharpe_rf04, '')}
                        </div>
                      )}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td>下跌段 (2023-01 ~ 2024-09)</td>
                  {items.map((it) => (
                    <td key={it.job.job_id} className="num mono">
                      {fmtPct(it.run?.segments?.bear_2023_2024?.strategy_pct)}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td>上涨段 (2024-09 ~ 2026-08)</td>
                  {items.map((it) => (
                    <td key={it.job.job_id} className="num mono">
                      {fmtPct(it.run?.segments?.bull_2024_2026?.strategy_pct)}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td>成交笔数 / 手续费 / 报错</td>
                  {items.map((it) => (
                    <td key={it.job.job_id} className="num mono">
                      {it.run?.trades?.count ?? '—'} / ¥{it.run?.trades?.total_fee?.toFixed(0) ?? '—'} / {it.run?.trades?.error_count ?? 0}
                    </td>
                  ))}
                </tr>
                {paramKeys.map((k) => (
                  <tr key={k} style={{ background: '#fffbeb' }}>
                    <td className="mono" style={{ color: 'var(--warn)', fontWeight: 600 }}>params.{k}</td>
                    {items.map((it) => {
                      const val = (it.job.params_override || {})[k];
                      return (
                        <td key={it.job.job_id} className="num mono">
                          {val === undefined ? '(默认)' : JSON.stringify(val)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid-2">
            <div>
              <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>多策略累计收益叠加</h3>
              <EChartBox option={overlayOption} height={340} />
            </div>
            <div>
              <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>相对基线超额曲线 (B / A - 1)</h3>
              <EChartBox option={relativeOption} height={340} />
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
