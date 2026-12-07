/** PROTOCOL §4.1 白名单。任何其它名字（含路径穿越）都拒绝。 */
export const ARTIFACT_NAMES = [
  'curve.json',
  'positions.json',
  'signals.json',
  'transactions.json',
  'log.txt',
  'result.csv',
  'transaction.csv',
  'position.csv',
] as const;

export type ArtifactName = (typeof ARTIFACT_NAMES)[number];

const ALLOWED = new Set<string>(ARTIFACT_NAMES);

export function normalizeArtifactName(raw: string): ArtifactName | null {
  let cur = raw;
  for (let i = 0; i < 3; i++) {
    let next: string;
    try {
      next = decodeURIComponent(cur);
    } catch {
      return null;
    }
    if (next === cur) break;
    cur = next;
  }
  if (cur.includes('/') || cur.includes('\\') || cur.includes('..') || cur.includes('\0')) return null;
  if (!ALLOWED.has(cur)) return null;
  return cur as ArtifactName;
}

export function artifactKey(jobId: string, name: string): string {
  return `runs/${jobId}/${name}`;
}

export function contentTypeFor(name: string, header: string | null | undefined): string {
  const raw = (header || '').split(';')[0].trim().toLowerCase();
  if (raw && raw !== 'application/octet-stream') {
    if (raw === 'application/json' || raw === 'text/plain' || raw === 'text/csv') {
      return raw.startsWith('text/') || raw === 'application/json' ? `${raw}; charset=utf-8` : raw;
    }
  }
  if (name.endsWith('.json')) return 'application/json; charset=utf-8';
  if (name.endsWith('.txt')) return 'text/plain; charset=utf-8';
  if (name.endsWith('.csv')) return 'text/csv; charset=utf-8';
  return 'application/octet-stream';
}

export function cacheControlFor(jobStatus: string | null | undefined): string {
  if (jobStatus === 'done') return 'public, max-age=300';
  return 'private, no-store';
}
