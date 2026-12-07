import type { CurveArtifact, JobRecord } from '../../../docs/web_gui/protocol_types';
import { artifactKey } from './artifacts';

export interface AlignedSeries {
  job_id: string;
  strategy_ret: (number | null)[];
  benchmark_ret: (number | null)[];
  excess_ret: (number | null)[];
  drawdown: (number | null)[];
}

export interface AlignedCurves {
  dates: string[];
  series: AlignedSeries[];
}

function at(arr: number[] | undefined, index: Map<string, number>, date: string): number | null {
  if (!arr) return null;
  const i = index.get(date);
  if (i === undefined) return null;
  const value = arr[i];
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

/** 按日期并集对齐。某任务当天没有点时填 null，前端可直接叠图。 */
export function alignCurves(items: { job_id: string; curve: CurveArtifact | null }[]): AlignedCurves {
  const dates = [...new Set(items.flatMap((item) => item.curve?.dates ?? []))].sort();
  const series = items.map(({ job_id, curve }) => {
    const index = new Map<string, number>();
    curve?.dates.forEach((date, i) => index.set(date, i));
    return {
      job_id,
      strategy_ret: dates.map((date) => at(curve?.strategy_ret, index, date)),
      benchmark_ret: dates.map((date) => at(curve?.benchmark_ret, index, date)),
      excess_ret: dates.map((date) => at(curve?.excess_ret, index, date)),
      drawdown: dates.map((date) => at(curve?.drawdown, index, date)),
    };
  });
  return { dates, series };
}

const SCALAR_KEYS = [
  'strategy',
  'start_date',
  'end_date',
  'initial_cash',
  'benchmark',
  'price_mode',
  'reconcile_against',
  'notes',
] as const;

export function paramDiff(jobs: JobRecord[]): { key: string; values: Record<string, unknown> }[] {
  const diffs: { key: string; values: Record<string, unknown> }[] = [];
  const consider = (key: string, values: Record<string, unknown>) => {
    const distinct = new Set(Object.values(values).map((value) => JSON.stringify(value ?? null)));
    if (distinct.size > 1) diffs.push({ key, values });
  };
  for (const key of SCALAR_KEYS) {
    const values: Record<string, unknown> = {};
    for (const job of jobs) values[job.job_id] = job[key] ?? null;
    consider(key, values);
  }
  const paramKeys = new Set<string>();
  for (const job of jobs) {
    for (const key of Object.keys(job.params_override ?? {})) paramKeys.add(key);
  }
  for (const key of [...paramKeys].sort()) {
    const values: Record<string, unknown> = {};
    for (const job of jobs) values[job.job_id] = job.params_override?.[key] ?? null;
    consider(`params_override.${key}`, values);
  }
  return diffs;
}

export async function readCurve(bucket: R2Bucket, jobId: string): Promise<CurveArtifact | null> {
  const obj = await bucket.get(artifactKey(jobId, 'curve.json'));
  if (!obj) return null;
  try {
    const data = await obj.json<CurveArtifact>();
    if (!data || !Array.isArray(data.dates)) return null;
    return data;
  } catch {
    return null;
  }
}
