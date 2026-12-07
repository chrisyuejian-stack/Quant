import type { JobSpec } from '../../../docs/web_gui/protocol_types';
import { asObject, finiteNumber, slugify } from '../util';

export const JOB_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$/;

export function isJobId(id: string): boolean {
  return JOB_ID_RE.test(id) && !id.includes('..');
}

export function isRunnerId(id: string): boolean {
  return /^[A-Za-z0-9][A-Za-z0-9._-]{0,64}$/.test(id);
}

const STRATEGY_RE = /^(track1_live\/strategy\/[^/]+\.py|track2_research\/(?:.+\/)?strategy[^/]*\.py)$/;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

export interface NormalizedSpec {
  job_id: string | null;
  author: string;
  strategy: string;
  start_date: string;
  end_date: string;
  initial_cash: number;
  benchmark: string;
  price_mode: 'open' | 'mid';
  params_override: Record<string, unknown>;
  reconcile_against: string | null;
  notes: string;
}

export function isCalendarDate(value: string): boolean {
  if (!DATE_RE.test(value)) return false;
  const [y, m, d] = value.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
}

export function isStrategyPath(path: string): boolean {
  if (path.includes('..') || path.includes('\\')) return false;
  return STRATEGY_RE.test(path);
}

function cleanPath(value: unknown, max: number): string | null {
  if (typeof value !== 'string') return null;
  const text = value.trim();
  if (!text || text.length > max || text.includes('..') || text.includes('\\') || text.startsWith('/')) return null;
  return text;
}

export function parseCreateSpec(
  body: unknown,
  fallbackAuthor: string | null,
): { ok: true; spec: NormalizedSpec } | { ok: false; message: string } {
  const obj = asObject(body);
  if (!obj) return { ok: false, message: '请求体必须是 JSON 对象' };

  let jobId: string | null = null;
  if (obj.job_id !== undefined && obj.job_id !== null && obj.job_id !== '') {
    if (typeof obj.job_id !== 'string' || !isJobId(obj.job_id)) {
      return { ok: false, message: 'job_id 只能包含字母、数字、点、下划线和短横线' };
    }
    jobId = obj.job_id;
  }

  let author = typeof obj.author === 'string' ? obj.author.trim() : '';
  if (!author) author = fallbackAuthor || 'User';
  if (author.length > 80 || /[\r\n\0]/.test(author)) {
    return { ok: false, message: 'author 不合法' };
  }

  if (typeof obj.strategy !== 'string' || !isStrategyPath(obj.strategy.trim())) {
    return { ok: false, message: 'strategy 必须是仓库内 track1_live/strategy/*.py 或 track2_research/**/strategy*.py' };
  }
  const strategy = obj.strategy.trim();

  if (typeof obj.start_date !== 'string' || !isCalendarDate(obj.start_date)) {
    return { ok: false, message: 'start_date 必须是 YYYY-MM-DD' };
  }
  if (typeof obj.end_date !== 'string' || !isCalendarDate(obj.end_date)) {
    return { ok: false, message: 'end_date 必须是 YYYY-MM-DD' };
  }
  if (obj.start_date >= obj.end_date) {
    return { ok: false, message: '开始日期必须早于结束日期' };
  }

  const cash = obj.initial_cash === undefined ? 100000 : finiteNumber(obj.initial_cash);
  if (cash === null || cash <= 0 || cash > 1e12) {
    return { ok: false, message: 'initial_cash 必须是正数' };
  }

  let benchmark = '000852.XSHG';
  if (obj.benchmark !== undefined && obj.benchmark !== null && obj.benchmark !== '') {
    if (typeof obj.benchmark !== 'string' || !/^[A-Za-z0-9.]{1,32}$/.test(obj.benchmark)) {
      return { ok: false, message: 'benchmark 不合法' };
    }
    benchmark = obj.benchmark;
  }

  let priceMode: 'open' | 'mid' = 'open';
  if (obj.price_mode !== undefined && obj.price_mode !== null && obj.price_mode !== '') {
    if (obj.price_mode !== 'open' && obj.price_mode !== 'mid') {
      return { ok: false, message: 'price_mode 只能是 open 或 mid' };
    }
    priceMode = obj.price_mode;
  }

  let params: Record<string, unknown> = {};
  if (obj.params_override !== undefined && obj.params_override !== null) {
    const parsed = asObject(obj.params_override);
    if (!parsed) return { ok: false, message: 'params_override 必须是 JSON 对象' };
    const encoded = JSON.stringify(parsed);
    if (encoded.length > 20_000) return { ok: false, message: 'params_override 过大' };
    params = parsed;
  }

  let reconcile: string | null = null;
  if (obj.reconcile_against !== undefined && obj.reconcile_against !== null && obj.reconcile_against !== '') {
    const path = cleanPath(obj.reconcile_against, 200);
    if (!path) return { ok: false, message: 'reconcile_against 路径不合法' };
    reconcile = path;
  }

  let notes = '';
  if (obj.notes !== undefined && obj.notes !== null) {
    if (typeof obj.notes !== 'string' || /[\0]/.test(obj.notes)) {
      return { ok: false, message: 'notes 不合法' };
    }
    notes = obj.notes.trim().slice(0, 2000);
  }

  return {
    ok: true,
    spec: {
      job_id: jobId,
      author,
      strategy,
      start_date: obj.start_date,
      end_date: obj.end_date,
      initial_cash: cash,
      benchmark,
      price_mode: priceMode,
      params_override: params,
      reconcile_against: reconcile,
      notes,
    },
  };
}

/** 同步 / Runner claim 用的宽松解析：缺字段则放弃该条，不中断整次同步。 */
export function parseLooseSpec(body: unknown, fallbackJobId: string): JobSpec | null {
  const obj = asObject(body);
  if (!obj) return null;
  const jobId = typeof obj.job_id === 'string' && obj.job_id ? obj.job_id : fallbackJobId;
  if (!isJobId(jobId)) return null;
  if (typeof obj.job_id === 'string' && obj.job_id !== fallbackJobId) return null;
  const strategy = typeof obj.strategy === 'string' ? obj.strategy.trim() : '';
  if (!isStrategyPath(strategy)) return null;
  const start = typeof obj.start_date === 'string' ? obj.start_date : '';
  const end = typeof obj.end_date === 'string' ? obj.end_date : '';
  if (!isCalendarDate(start) || !isCalendarDate(end) || start >= end) return null;
  const author = typeof obj.author === 'string' && obj.author.trim() ? obj.author.trim().slice(0, 80) : 'github';
  const cash = finiteNumber(obj.initial_cash) ?? 100000;
  const benchmark = typeof obj.benchmark === 'string' && obj.benchmark ? obj.benchmark : '000852.XSHG';
  const priceMode = obj.price_mode === 'mid' ? 'mid' : 'open';
  const params = asObject(obj.params_override) ?? {};
  const reconcile = typeof obj.reconcile_against === 'string' && obj.reconcile_against.trim()
    ? obj.reconcile_against.trim()
    : null;
  const notes = typeof obj.notes === 'string' ? obj.notes.slice(0, 2000) : '';
  return {
    job_id: jobId,
    author,
    strategy,
    start_date: start,
    end_date: end,
    initial_cash: cash,
    benchmark,
    price_mode: priceMode,
    params_override: params,
    reconcile_against: reconcile,
    notes,
  };
}

export function buildSpecDocument(spec: JobSpec): string {
  return `${JSON.stringify({
    job_id: spec.job_id,
    author: spec.author,
    strategy: spec.strategy,
    start_date: spec.start_date,
    end_date: spec.end_date,
    initial_cash: spec.initial_cash,
    benchmark: spec.benchmark ?? '000852.XSHG',
    price_mode: spec.price_mode ?? 'open',
    params_override: spec.params_override ?? {},
    reconcile_against: spec.reconcile_against ?? null,
    notes: spec.notes ?? '',
  }, null, 2)}\n`;
}

export function makeJobId(date: string, seq: number, notes: string): string {
  return `${date}_${String(seq).padStart(3, '0')}_${slugify(notes)}`;
}

export function bumpJobId(jobId: string): string | null {
  const m = jobId.match(/^(.*_)(\d{3})(_[^/]+)$/);
  if (!m) return null;
  const next = String(Number(m[2]) + 1).padStart(3, '0');
  return `${m[1]}${next}${m[3]}`;
}
