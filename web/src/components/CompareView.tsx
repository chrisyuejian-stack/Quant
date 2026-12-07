import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { AlertTriangle } from 'lucide-react';
import { getCompare } from '../api/client';
import type { CompareResponse, JobWithRun } from '../types';
import { EChartBox } from './EChartBox';

interface CompareViewProps {
  allDoneJobs: JobWithRun[];
  selectedIds: string[];
  onChangeSelected: (ids: string[]) => void;
}

const COLORS = ['#1d4ed8', '#0f766e', '#d97706', '#dc2626'];

const SPEC_LABELS: Record<string, string> = {
  strategy: '策略文件',
  start_date: '开始日期',
  end_date: '结束日期',
  initial_cash: '初始资金',
  benchmark: '基准代码',
  price_mode: '撮合价模式',
};

function fmtPct(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

function toneClass(v?: number | null): string {
  if (v === null || v === undefined || Number.isNaN(v)) return 'text-muted';
  return v >= 0 ? 'text-pos' : 'text-neg';
}

function fmtDelta(v?: number | null, base?: number | null, suffix = ' pp'): string {
  if (v === null || v === undefined || base === null || base === undefined) return '—';
  const d = v - base;
  return `${d >= 0 ? '+' : ''}${d.toFixed(2)}${suffix}`;
}

export function CompareView({ allDoneJobs, selectedIds, onChangeSelected }: CompareViewProps) {
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const activeIds = useMemo(() => selectedIds.slice(0, 4), [selectedIds]);

  useEffect(() => {
    if (activeIds.length < 2) {
      setCompareData(null);
      setErr(null);
      setLoading(false);
      return;
    }
    let alive = true;
    setLoading(true);
    setErr(null);
    getCompare(activeIds)
      .then((res) => {
        if (alive) setCompareData(res);
      })
      .catch((e) => {
        if (alive) setErr((e as Error).message || '请求 /api/compare 对比对齐数据失败');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [activeIds]);

  const items = compareData?.items || [];
  const dates = compareData?.dates || [];
  const curves = compareData?.curves || {};
  const paramsDiff = compareData?.params_diff || [];
  const specDiff = useMemo(() => {
    if (compareData?.spec_diff) return compareData.spec_diff;
    const fields = ['strategy', 'start_date', 'end_date', 'initial_cash', 'benchmark', 'price_mode'] as const;
    return fields
      .map((key) => ({
        key,
        values: Object.fromEntries(items.map((it) => [it.job.job_id, it.job[key] ?? null])),
      }))
      .filter((d) => new Set(Object.values(d.values).map((v) => JSON.stringify(v))).size > 1);
  }, [compareData, items]);

  const specDiffSet = useMemo(() => new Set(specDiff.map((d) => d.key)), [specDiff]);

  const overlayOption = useMemo<EChartsOption>(() => {
    if (!dates.length || !items.length) return {};
    const retSeries: NonNullable<EChartsOption['series']> = [];
    const ddSeries: NonNullable<EChartsOption['series']> = [];

    items.forEach((it, idx) => {
      const c = curves[it.job.job_id];
      const color = COLORS[idx % COLORS.length];
      retSeries.push({
        name: it.job.job_id,
        type: 'line',
        showSymbol: false,
        connectNulls: false,
        data: c?.strategy_ret || [],
        lineStyle: { width: idx === 0 ? 2.4 : 1.9, color },
      });
      ddSeries.push({
        name: `${it.job.job_id} 回撤`,
        type: 'line',
        xAxisIndex: 1,
        yAxisIndex: 1,
        showSymbol: false,
        connectNulls: false,
        data: c?.drawdown || [],
        lineStyle: { width: 1.3, color },
      });
    });

    // Group benchmarks by actual benchmark code instead of hardcoding "中证1000"
    const seenBench = new Set<string>();
    items.forEach((it) => {
      const bmCode = it.job.benchmark || '000852.XSHG';
      if (seenBench.has(bmCode)) return;
      const c = curves[it.job.job_id];
      if (!c?.benchmark_ret) return;
      seenBench.add(bmCode);
      retSeries.push({
        name: `基准 (${bmCode})`,
        type: 'line',
        showSymbol: false,
        connectNulls: false,
        data: c.benchmark_ret,
        lineStyle: { width: 1.3, type: 'dashed', color: '#94a3b8' },
      });
    });

    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { top: 0, type: 'scroll' },
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      grid: [
        { left: 52, right: 20, top: 38, height: '52%' },
        { left: 52, right: 20, top: '66%', height: '22%' },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1] },
        { type: 'slider', xAxisIndex: [0, 1], bottom: 4, height: 18 },
      ],
      xAxis: [
        { type: 'category', data: dates, boundaryGap: false, axisLabel: { show: false } },
        { type: 'category', gridIndex: 1, data: dates, boundaryGap: false },
      ],
      yAxis: [
        { type: 'value', axisLabel: { formatter: '{value}%' } },
        { type: 'value', gridIndex: 1, max: 0, axisLabel: { formatter: '{value}%' } },
      ],
      series: [...retSeries, ...ddSeries],
    };
  }, [items, dates, curves]);

  const relativeOption = useMemo<EChartsOption>(() => {
    const baseItem = items[0];
    const baseCurve = baseItem ? curves[baseItem.job.job_id] : null;
    if (!baseCurve?.strategy_ret || !dates.length || items.length < 2) return {};
    return {
      tooltip: { trigger: 'axis' },
      legend: { top: 0, type: 'scroll' },
      grid: { left: 52, right: 20, top: 38, bottom: 44 },
      dataZoom: [{ type: 'inside' }, { type: 'slider', bottom: 4, height: 18 }],
      xAxis: { type: 'category', data: dates, boundaryGap: false },
      yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
      series: items.slice(1).map((it, idx) => {
        const c = curves[it.job.job_id];
        const rel: (number | null)[] = dates.map((_, i) => {
          const ra = baseCurve.strategy_ret?.[i];
          const rb = c?.strategy_ret?.[i];
          if (ra === null || ra === undefined || rb === null || rb === undefined) return null;
          const baseEq = 1 + ra / 100;
          if (baseEq <= 0) return null;
          return Number((((1 + rb / 100) / baseEq - 1) * 100).toFixed(2));
        });
        return {
          name: `${it.job.job_id} / 基线A - 1`,
          type: 'line',
          showSymbol: false,
          connectNulls: false,
          data: rel,
          lineStyle: { width: 2, color: COLORS[(idx + 1) % COLORS.length] },
        };
      }),
    };
  }, [items, dates, curves]);

  function toggleId(jobId: string) {
    if (selectedIds.includes(jobId)) {
      onChangeSelected(selectedIds.filter((x) => x !== jobId));
    } else if (selectedIds.length < 4) {
      onChangeSelected([...selectedIds, jobId]);
    }
  }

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
  const anyReconcileFail = items.some((it) => {
    const diff = it.run?.reconcile?.curve?.return_diff_pp;
    return diff !== null && diff !== undefined && Math.abs(diff) > 1.0;
  });

  return (
    <div className="stack-v">
      <section className="panel">
        <div className="panel-header">
          <div>
            <h1 className="panel-title">A/B 多任务日期对齐对比（首个选中任务为基线 A，最多 4 个）</h1>
            <div className="text-muted" style={{ fontSize: 12, marginTop: 2 }}>
              走服务端 <span className="mono">GET /api/compare</span> 按交易日并集对齐（缺失区间自动留白断点，绝不按下标错位拼接）
            </div>
          </div>
          {selectedIds.length > 0 && (
            <button type="button" className="btn btn-sm" onClick={() => onChangeSelected([])}>
              清空已选 ({selectedIds.length})
            </button>
          )}
        </div>

        <div className="panel-body stack-v">
          {/* Full selector covering ALL done jobs */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, maxHeight: 112, overflowY: 'auto', padding: '4px 0' }}>
            {allDoneJobs.map(({ job, run }) => {
              const idx = selectedIds.indexOf(job.job_id);
              const active = idx >= 0;
              return (
                <button
                  key={job.job_id}
                  type="button"
                  className={`btn btn-sm mono ${active ? 'btn-primary' : ''}`}
                  disabled={!active && selectedIds.length >= 4}
                  onClick={() => toggleId(job.job_id)}
                  title={`${job.start_date}~${job.end_date} · 收益 ${fmtPct(run?.total_return_pct)}`}
                >
                  {active ? `[${String.fromCharCode(65 + idx)}] ` : ''}
                  {job.job_id}
                </button>
              );
            })}
          </div>

          {activeIds.length < 2 && (
            <div
              style={{
                padding: '28px 20px',
                textAlign: 'center',
                background: 'var(--bg-subtle)',
                borderRadius: 8,
                border: '1px dashed var(--border-strong)',
              }}
            >
              <div style={{ color: 'var(--text-secondary)', marginBottom: 10 }}>
                请从上方或任务队列勾选 <strong>2 ~ 4 个</strong> 已完成任务进行对比（当前已选 {activeIds.length} 个）。
              </div>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => onChangeSelected(allDoneJobs.slice(0, 2).map((x) => x.job.job_id))}
              >
                一键填入最近 2 个已完成任务
              </button>
            </div>
          )}

          {err && (
            <div style={{ padding: '10px 14px', borderRadius: 8, background: 'var(--neg-bg)', color: 'var(--neg)', fontSize: 13 }}>
              加载对比数据失败：{err}
            </div>
          )}

          {loading && activeIds.length >= 2 && (
            <div className="text-muted" style={{ padding: 24, textAlign: 'center' }}>
              正在按交易日对齐净值与回撤序列...
            </div>
          )}

          {!loading && items.length >= 2 && (
            <>
              {anyReconcileFail && (
                <div
                  style={{
                    padding: '10px 14px',
                    borderRadius: 8,
                    background: 'var(--neg-bg)',
                    border: '1px solid #fecaca',
                    color: 'var(--neg)',
                    fontSize: 12,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                  }}
                >
                  <AlertTriangle size={15} style={{ flexShrink: 0 }} />
                  <span>
                    <strong>注意：</strong>所选对比任务中包含<strong>未通过聚宽官方对账（收益偏差 &gt; 1pp）</strong>的运行，请先完成复权因子对账验收再下策略结论。
                  </span>
                </div>
              )}

              {/* Metrics + Segments + True Diff Table */}
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>指标 / 规格</th>
                      {items.map((it, idx) => (
                        <th key={it.job.job_id} className="num">
                          <span className="mono">{idx === 0 ? '[基线 A] ' : `[变体 ${String.fromCharCode(65 + idx)}] `}{it.job.job_id}</span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr style={specDiffSet.has('strategy') ? { background: '#fffbeb' } : undefined}>
                      <td>策略文件</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className="num mono">{it.job.strategy.split('/').pop()}</td>
                      ))}
                    </tr>
                    <tr style={specDiffSet.has('start_date') || specDiffSet.has('end_date') ? { background: '#fffbeb' } : undefined}>
                      <td>回测区间</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className="num mono">
                          {it.job.start_date} ~ {it.job.end_date}
                        </td>
                      ))}
                    </tr>
                    {(specDiffSet.has('initial_cash') || specDiffSet.has('benchmark') || specDiffSet.has('price_mode')) &&
                      specDiff
                        .filter((d) => ['initial_cash', 'benchmark', 'price_mode'].includes(d.key))
                        .map((d) => (
                          <tr key={d.key} style={{ background: '#fffbeb' }}>
                            <td style={{ color: 'var(--warn)', fontWeight: 600 }}>
                              {SPEC_LABELS[d.key] || d.key}（存在差异）
                            </td>
                            {items.map((it) => (
                              <td key={it.job.job_id} className="num mono">
                                {String(d.values[it.job.job_id] ?? '—')}
                              </td>
                            ))}
                          </tr>
                        ))}
                    <tr>
                      <td>总收益（相对基线 A）</td>
                      {items.map((it, idx) => (
                        <td key={it.job.job_id} className="num mono">
                          <strong className={toneClass(it.run?.total_return_pct)}>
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
                      <td>超额收益</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className={`num mono ${toneClass(it.run?.excess_return_pct)}`}>
                          {fmtPct(it.run?.excess_return_pct)}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td>最大回撤（相对基线 A）</td>
                      {items.map((it, idx) => (
                        <td key={it.job.job_id} className={`num mono ${it.run?.max_drawdown_pct != null ? 'text-neg' : 'text-muted'}`}>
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
                        <td key={it.job.job_id} className={`num mono ${toneClass(it.run?.segments?.bear_2023_2024?.strategy_pct)}`}>
                          {fmtPct(it.run?.segments?.bear_2023_2024?.strategy_pct)}
                        </td>
                      ))}
                    </tr>
                    <tr>
                      <td>上涨段 (2024-09 ~ 2026-08)</td>
                      {items.map((it) => (
                        <td key={it.job.job_id} className={`num mono ${toneClass(it.run?.segments?.bull_2024_2026?.strategy_pct)}`}>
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
                    {paramsDiff.length === 0 && specDiff.length === 0 && (
                      <tr>
                        <td className="text-muted">参数覆盖差异</td>
                        <td colSpan={items.length} className="num text-muted" style={{ fontSize: 12 }}>
                          所选任务的区间、基准、撮合模式与 params_override 完全一致
                        </td>
                      </tr>
                    )}
                    {paramsDiff.map((d) => (
                      <tr key={d.key} style={{ background: '#fffbeb' }}>
                        <td className="mono" style={{ color: 'var(--warn)', fontWeight: 600 }}>params.{d.key}</td>
                        {items.map((it) => {
                          const val = d.values[it.job.job_id];
                          return (
                            <td key={it.job.job_id} className="num mono">
                              {val === null || val === undefined ? '(默认)' : JSON.stringify(val)}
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
                  <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>多策略累计收益与动态回撤叠加（按交易日对齐）</h3>
                  <EChartBox option={overlayOption} height={400} />
                </div>
                <div>
                  <h3 style={{ margin: '0 0 8px', fontSize: 13 }}>相对基线 A 日期对齐超额曲线 ((1+R_B)/(1+R_A) - 1)</h3>
                  <EChartBox option={relativeOption} height={400} />
                </div>
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

