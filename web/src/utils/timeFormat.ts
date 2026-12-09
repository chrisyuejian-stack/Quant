import type { JobRecord } from '../types';
import { inferTrackInfo } from './chartTheme';

function pad2(n: number): string {
  return n < 10 ? `0${n}` : `${n}`;
}

export function parseTimestampMs(iso?: string | null): number | null {
  if (!iso) return null;
  const ms = Date.parse(iso);
  return Number.isFinite(ms) ? ms : null;
}

/** Format ISO timestamp in user's local timezone as `MM-DD HH:mm`. */
export function formatLocalShort(iso?: string | null): string {
  const ms = parseTimestampMs(iso);
  if (ms === null) return '—';
  const d = new Date(ms);
  return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}

/** Format ISO timestamp in user's local timezone as `YYYY-MM-DD HH:mm:ss`. */
export function formatLocalFull(iso?: string | null): string {
  const ms = parseTimestampMs(iso);
  if (ms === null) return '—';
  const d = new Date(ms);
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}

/** Format ISO timestamp in user's local timezone as `HH:mm:ss`. */
export function formatLocalTimeOnly(iso?: string | null): string {
  const ms = parseTimestampMs(iso);
  if (ms === null) return '—';
  const d = new Date(ms);
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}

/** Concise Chinese relative time string (`刚刚`, `12m前`, `3h前`, `2d前`). */
export function formatRelativeAge(iso?: string | null, nowMs = Date.now()): string {
  const ms = parseTimestampMs(iso);
  if (ms === null) return '';
  const diffSec = Math.floor((nowMs - ms) / 1000);
  if (diffSec < 0) return '刚刚';
  if (diffSec < 60) return '刚刚';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}分钟前`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}小时前`;
  const days = Math.floor(diffSec / 86400);
  if (days < 30) return `${days}天前`;
  return `${Math.floor(days / 30)}月前`;
}

/** Extract Research Factory wave identifier like `w16` from job_id, or null. */
export function extractWaveTag(jobId: string): string | null {
  const m = jobId.match(/_rf_(w\d{2})_/i);
  return m ? m[1].toLowerCase() : null;
}

export type WorkspacePartition = 'all' | 'live_core' | 'vault' | 'factory' | 'track1' | 'track2';

export function matchesWorkspacePartition(job: JobRecord, partition: WorkspacePartition): boolean {
  if (partition === 'all') return true;
  const isFactory = job.strategy.startsWith('track2_research/factory/') || job.job_id.includes('_rf_w');
  const isVault = job.job_id.includes('_rf_vault_');
  if (partition === 'live_core') return !isFactory;
  if (partition === 'factory') return isFactory;
  if (partition === 'vault') return isVault;
  const tk = inferTrackInfo(job.strategy).track;
  return tk === partition;
}

/**
 * Resolve authoritative assign/dispatch timestamp:
 * - Prefer job.created_at when valid and not artificially later than run.started_at (legacy Git sync).
 * - Fallback to run.started_at / run.finished_at / job.updated_at so assign time is never missing or bogus.
 */
export function getEffectiveAssignIso(
  job: Pick<JobRecord, 'created_at' | 'updated_at'>,
  run?: { started_at?: string | null; finished_at?: string | null } | null,
): string | null {
  const cMs = parseTimestampMs(job.created_at);
  const sMs = parseTimestampMs(run?.started_at);
  const fMs = parseTimestampMs(run?.finished_at);
  if (cMs !== null) {
    if (sMs !== null && cMs > sMs + 60_000) return run!.started_at!;
    if (sMs === null && fMs !== null && cMs > fMs + 60_000) return run!.finished_at!;
    return job.created_at;
  }
  return run?.started_at || run?.finished_at || job.updated_at || null;
}

/** Chronological sort key (ms): prefers actual execution start, falls back to assign time. */
export function getSortTimestampMs(
  job: Pick<JobRecord, 'created_at' | 'updated_at'>,
  run?: { started_at?: string | null; finished_at?: string | null } | null,
): number {
  return (
    parseTimestampMs(run?.started_at) ??
    parseTimestampMs(run?.finished_at) ??
    parseTimestampMs(job.created_at) ??
    parseTimestampMs(job.updated_at) ??
    0
  );
}
