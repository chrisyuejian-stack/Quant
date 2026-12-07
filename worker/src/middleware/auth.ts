import type { Context, Next } from 'hono';
import type { AppEnv } from '../env';

const TOKEN_MAX = 512;

/** 恒定时间比较。长度不同也走完一次等长比较，避免用响应时间区分 token。 */
export function timingSafeEqualStr(a: string, b: string): boolean {
  const enc = new TextEncoder();
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  const len = Math.max(ab.length, bb.length, 1);
  const ap = new Uint8Array(len);
  const bp = new Uint8Array(len);
  ap.set(ab.subarray(0, len));
  bp.set(bb.subarray(0, len));
  const same = crypto.subtle.timingSafeEqual(ap, bp);
  return same && ab.length === bb.length;
}

export async function hmacSha256Hex(secret: string, data: ArrayBuffer): Promise<string> {
  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  );
  const sig = await crypto.subtle.sign('HMAC', key, data);
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export async function runnerAuth(c: Context<AppEnv>, next: Next) {
  const expected = c.env.RUNNER_TOKEN ?? '';
  const header = c.req.header('Authorization') ?? '';
  const token = header.startsWith('Bearer ') ? header.slice('Bearer '.length) : header;
  const presented = token.length > TOKEN_MAX ? token.slice(0, TOKEN_MAX) : token;
  // 未配置 token 时一律拒绝。不能把空串当成合法口令。
  if (!expected) {
    timingSafeEqualStr(presented, 'runner-token-not-configured');
    return c.json({ error: { code: 'UNAUTHORIZED', message: 'Runner 鉴权失败' } }, 401);
  }
  if (token.length > TOKEN_MAX || !timingSafeEqualStr(presented, expected)) {
    return c.json({ error: { code: 'UNAUTHORIZED', message: 'Runner 鉴权失败' } }, 401);
  }
  await next();
}

/** 生产边缘由 Cloudflare Access 保护。仅当 REQUIRE_CF_ACCESS=true 时 Worker 再校验身份头。 */
export async function accessGate(c: Context<AppEnv>, next: Next) {
  if (c.env.REQUIRE_CF_ACCESS === 'true') {
    const email = c.req.header('Cf-Access-Authenticated-User-Email');
    if (!email) {
      return c.json({ error: { code: 'UNAUTHORIZED', message: '需要 Cloudflare Access 登录' } }, 401);
    }
  }
  await next();
}

export function accessEmail(c: Context<AppEnv>): string | null {
  const email = c.req.header('Cf-Access-Authenticated-User-Email');
  if (!email) return null;
  const trimmed = email.trim();
  return trimmed.length > 0 && trimmed.length <= 120 ? trimmed : null;
}
