export function nowIso(): string {
  return new Date().toISOString();
}

export function utf8ToBase64(text: string): string {
  const bytes = new TextEncoder().encode(text);
  let bin = '';
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

export function jsonErrorBody(code: string, message: string): string {
  return JSON.stringify({ error: { code, message } });
}

export function asObject(value: unknown): Record<string, unknown> | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

export function finiteNumber(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'string' && value.trim() !== '') {
    const n = Number(value);
    if (Number.isFinite(n)) return n;
  }
  return null;
}

export function finiteInt(value: unknown): number | null {
  const n = finiteNumber(value);
  if (n === null || !Number.isInteger(n)) return null;
  return n;
}

export function parseJsonObject(text: string | null | undefined): Record<string, unknown> {
  if (!text) return {};
  try {
    const value = JSON.parse(text) as unknown;
    return asObject(value) ?? {};
  } catch {
    return {};
  }
}

export function parseJsonValue<T>(text: string | null | undefined, fallback: T): T {
  if (!text) return fallback;
  try {
    return JSON.parse(text) as T;
  } catch {
    return fallback;
  }
}

export function clampText(value: unknown, max: number): string | null {
  if (typeof value !== 'string') return null;
  const trimmed = value.replace(/\0/g, '');
  return trimmed.length > max ? trimmed.slice(0, max) : trimmed;
}

export function slugify(notes: string): string {
  const raw = (notes || 'manual').replace(/[^a-zA-Z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 24);
  return raw || 'run';
}

export async function readJson(request: Request, maxBytes = 1_000_000): Promise<
  { ok: true; value: unknown } | { ok: false; status: number; message: string }
> {
  const declared = Number(request.headers.get('content-length') || '0');
  if (Number.isFinite(declared) && declared > maxBytes) {
    return { ok: false, status: 413, message: '请求体过大' };
  }
  const buf = await request.arrayBuffer();
  if (buf.byteLength > maxBytes) {
    return { ok: false, status: 413, message: '请求体过大' };
  }
  if (buf.byteLength === 0) {
    return { ok: false, status: 400, message: '请求体为空' };
  }
  try {
    const text = new TextDecoder().decode(buf);
    return { ok: true, value: JSON.parse(text) as unknown };
  } catch {
    return { ok: false, status: 400, message: '请求体不是合法 JSON' };
  }
}
