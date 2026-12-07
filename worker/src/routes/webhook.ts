import type { Context } from 'hono';
import type { AppEnv } from '../env';
import { apiError } from '../http';
import { hmacSha256Hex, timingSafeEqualStr } from '../middleware/auth';
import { GitHubError } from '../services/github';
import { syncFromGitHub } from '../services/sync';
import { asObject } from '../util';

export async function webhookHandler(c: Context<AppEnv>) {
  const secret = c.env.GITHUB_WEBHOOK_SECRET ?? '';
  const buf = await c.req.arrayBuffer();
  if (buf.byteLength > 1_000_000) {
    return apiError(c, 413, 'PAYLOAD_TOO_LARGE', 'webhook 载荷过大');
  }
  if (!secret) {
    timingSafeEqualStr('missing', 'webhook-secret-not-configured');
    return apiError(c, 401, 'WEBHOOK_NOT_CONFIGURED', '未配置 GITHUB_WEBHOOK_SECRET');
  }
  const header = c.req.header('X-Hub-Signature-256') ?? '';
  const expected = `sha256=${await hmacSha256Hex(secret, buf)}`;
  if (!timingSafeEqualStr(header, expected)) {
    return apiError(c, 401, 'UNAUTHORIZED', 'webhook 签名无效');
  }
  const event = c.req.header('X-GitHub-Event') ?? '';
  if (event === 'ping') return c.json({ ok: true, event: 'ping' });
  let payload: Record<string, unknown> = {};
  if (buf.byteLength > 0) {
    try {
      payload = asObject(JSON.parse(new TextDecoder().decode(buf)) as unknown) ?? {};
    } catch {
      return apiError(c, 400, 'BAD_REQUEST', 'webhook 不是合法 JSON');
    }
  }
  if (event && event !== 'push') return c.json({ ok: true, skipped: true });
  const ref = typeof payload.ref === 'string' ? payload.ref : '';
  if (ref && ref !== 'refs/heads/main' && ref !== 'refs/heads/runner-results') {
    return c.json({ ok: true, skipped: true });
  }
  try {
    const report = await syncFromGitHub(c.env);
    return c.json({ ok: true, ...report });
  } catch (err) {
    const message = err instanceof Error ? err.message : '同步失败';
    const status = err instanceof GitHubError && err.status === 503 ? 503 : 502;
    return apiError(c, status, 'SYNC_FAILED', message);
  }
}
