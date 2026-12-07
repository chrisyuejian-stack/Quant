import { createExecutionContext, createScheduledController, waitOnExecutionContext } from 'cloudflare:test';
import { env } from 'cloudflare:workers';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { hmacSha256Hex } from '../src/middleware/auth';
import worker from '../src/index';
import { network } from './network';

const TOKEN = 'test-runner-token-0123456789abcdef';
const BASE = 'https://quant.chrisyuejian.app';

const SPEC = {
  author: 'User',
  strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
  start_date: '2023-01-03',
  end_date: '2026-08-14',
  initial_cash: 100000,
  benchmark: '000852.XSHG',
  price_mode: 'open' as const,
  params_override: { growth_min_score: 0.01 },
  reconcile_against: 'track1_live/backtests/v2.19',
  notes: 'manual run',
};

interface GhCall {
  method: string;
  path: string;
}

let calls: GhCall[] = [];
let d1CountAtPut: number | null = null;

const SYNC_SPEC = {
  job_id: '2026-12-02_001_v219_reconcile',
  author: 'Antigravity',
  strategy: 'track1_live/strategy/adaptive_satellite_v2.19.py',
  start_date: '2023-01-03',
  end_date: '2026-08-14',
  initial_cash: 100000,
  benchmark: '000852.XSHG',
  price_mode: 'open',
  params_override: {},
  reconcile_against: 'track1_live/backtests/v2.19',
  notes: 'V2.19 全样本基线',
};

const SYNC_STATUS = {
  job_id: SYNC_SPEC.job_id,
  status: 'done',
  host: 'chenyuejians-Mac-mini',
  pid: 42,
  code_sha: 'abc123',
  started_at: '2026-12-06T14:28:10Z',
  finished_at: '2026-12-06T14:29:52Z',
  elapsed_seconds: 102.4,
};

const SYNC_SUMMARY = {
  job_id: SYNC_SPEC.job_id,
  total_return_pct: 85.74,
  benchmark_return_pct: 23.69,
  max_drawdown_pct: -15.7,
  elapsed_seconds: 102.4,
  final_value: 185740,
  trading_days: 876,
  trades: { count: 519, total_fee: 1949, realized_pnl: 85368, buy_count: 265, sell_count: 254, error_count: 0, warn_count: 0 },
  data_dir: '/Users/chen/jqsim/data',
};

function installGitHub(mode: 'ok' | 'put-500' | 'put-422' | 'sync') {
  calls = [];
  d1CountAtPut = null;
  network.use(
    http.all(/https:\/\/api\.github\.com\/.*/, async ({ request }) => {
      const url = new URL(request.url);
      calls.push({ method: request.method, path: url.pathname });
      if (request.method === 'PUT' && url.pathname.includes('/contents/')) {
        const row = await env.DB.prepare('SELECT COUNT(*) AS c FROM jobs').first<{ c: number }>();
        d1CountAtPut = Number(row?.c ?? 0);
        if (mode === 'put-500') return HttpResponse.text('github down', { status: 500 });
        if (mode === 'put-422') return HttpResponse.json({ message: "sha wasn't supplied" }, { status: 422 });
        return HttpResponse.json({ content: { sha: 'blob-sha' }, commit: { sha: 'commit-sha' } }, { status: 201 });
      }
      if (request.method === 'DELETE' && url.pathname.includes('/contents/')) {
        return HttpResponse.json({ commit: { sha: 'rollback-sha' } }, { status: 200 });
      }
      if (mode !== 'sync') return HttpResponse.json({ message: `unexpected ${request.method} ${url.pathname}` }, { status: 599 });
      if (url.pathname.endsWith('/git/ref/heads/main')) {
        return HttpResponse.json({ object: { sha: 'main-sha' } });
      }
      if (url.pathname.endsWith('/git/ref/heads/runner-results')) {
        return HttpResponse.json({ object: { sha: 'results-sha' } });
      }
      if (url.pathname.endsWith('/git/trees/main')) {
        return HttpResponse.json({
          tree: [
            { path: `jobs/${SYNC_SPEC.job_id}/spec.json`, type: 'blob', sha: 'spec-sha' },
            { path: 'README.md', type: 'blob', sha: 'readme-sha' },
          ],
          truncated: false,
        });
      }
      if (url.pathname.endsWith('/git/trees/runner-results')) {
        return HttpResponse.json({
          tree: [
            { path: `runs/${SYNC_SPEC.job_id}/status.json`, type: 'blob', sha: 'status-sha' },
            { path: `runs/${SYNC_SPEC.job_id}/summary.json`, type: 'blob', sha: 'summary-sha' },
            { path: 'runs/index.csv', type: 'blob', sha: 'index-sha' },
          ],
          truncated: false,
        });
      }
      if (url.pathname.endsWith('/git/blobs/spec-sha')) return HttpResponse.text(JSON.stringify(SYNC_SPEC));
      if (url.pathname.endsWith('/git/blobs/status-sha')) return HttpResponse.text(JSON.stringify(SYNC_STATUS));
      if (url.pathname.endsWith('/git/blobs/summary-sha')) return HttpResponse.text(JSON.stringify(SYNC_SUMMARY));
      return HttpResponse.json({ message: `unmocked ${url.pathname}` }, { status: 599 });
    }),
  );
}

function utf8Buffer(text: string): ArrayBuffer {
  const bytes = new TextEncoder().encode(text);
  const copy = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(copy).set(bytes);
  return copy;
}

async function api(path: string, init: RequestInit = {}, auth = false): Promise<Response> {
  const headers = new Headers(init.headers);
  if (auth) headers.set('Authorization', `Bearer ${TOKEN}`);
  if (typeof init.body === 'string' && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  const ctx = createExecutionContext();
  if (!worker.fetch) throw new Error('worker.fetch missing');
  const request = new Request(`${BASE}${path}`, { ...init, headers });
  const response = await worker.fetch(request as Parameters<NonNullable<typeof worker.fetch>>[0], env, ctx);
  await waitOnExecutionContext(ctx);
  return response;
}

async function resetData(): Promise<void> {
  await env.DB.prepare('DROP TRIGGER IF EXISTS jobs_fail').run();
  await env.DB.batch([
    env.DB.prepare('DELETE FROM commands'),
    env.DB.prepare('DELETE FROM job_live'),
    env.DB.prepare('DELETE FROM runs'),
    env.DB.prepare('DELETE FROM jobs'),
    env.DB.prepare('DELETE FROM runners'),
  ]);
  const listed = await env.ARTIFACTS_BUCKET.list();
  await Promise.all(listed.objects.map((obj) => env.ARTIFACTS_BUCKET.delete(obj.key)));
}

beforeEach(resetData);

describe('runner auth', () => {
  it('marks a runner offline when the last heartbeat is older than 90 seconds', async () => {
    const beat = await api('/api/runner/heartbeat', {
      method: 'POST',
      body: JSON.stringify({ runner_id: 'mac-mini-main', status: 'running' }),
    }, true);
    expect(beat.status).toBe(200);
    const stale = new Date(Date.now() - 120_000).toISOString();
    await env.DB.prepare('UPDATE runners SET last_seen_at = ? WHERE runner_id = ?').bind(stale, 'mac-mini-main').run();
    const overview = await api('/api/overview');
    const body = await overview.json() as { runner: { online: boolean; status: string } };
    expect(body.runner.online).toBe(false);
    expect(body.runner.status).toBe('offline');
  });

  it('rejects missing and wrong bearer tokens', async () => {
    const missing = await api('/api/runner/heartbeat', { method: 'POST', body: '{}' });
    expect(missing.status).toBe(401);
    expect(await missing.json()).toEqual({ error: { code: 'UNAUTHORIZED', message: 'Runner 鉴权失败' } });

    const wrong = await api('/api/runner/heartbeat', {
      method: 'POST',
      body: '{}',
      headers: { Authorization: 'Bearer not-the-token' },
    });
    expect(wrong.status).toBe(401);
  });
});

describe('POST /api/jobs', () => {
  it('rejects an invalid spec before calling GitHub', async () => {
    installGitHub('ok');
    const res = await api('/api/jobs', { method: 'POST', body: JSON.stringify({ strategy: '../etc/passwd' }) });
    expect(res.status).toBe(400);
    expect(calls).toEqual([]);
  });

  it('writes GitHub before D1 and returns the commit sha', async () => {
    installGitHub('ok');
    const res = await api('/api/jobs', {
      method: 'POST',
      body: JSON.stringify({ ...SPEC, job_id: '2026-12-07_009_manual' }),
    });
    expect(res.status).toBe(201);
    const body = await res.json() as { job: { job_id: string; status: string; source: string; github_path: string }; github_commit_sha: string };
    expect(d1CountAtPut).toBe(0);
    expect(calls.some((call) => call.method === 'PUT' && call.path.endsWith('/contents/jobs/2026-12-07_009_manual/spec.json'))).toBe(true);
    expect(body.github_commit_sha).toBe('commit-sha');
    expect(body.job).toMatchObject({
      job_id: '2026-12-07_009_manual',
      status: 'queued',
      source: 'gui',
      github_path: 'jobs/2026-12-07_009_manual/spec.json',
      github_commit_sha: 'commit-sha',
      params_override: { growth_min_score: 0.01 },
    });
    const row = await env.DB.prepare('SELECT status, source FROM jobs WHERE job_id = ?')
      .bind('2026-12-07_009_manual')
      .first<{ status: string; source: string }>();
    expect(row).toEqual({ status: 'queued', source: 'gui' });
    const listed = await api('/api/jobs?status=queued&q=manual');
    const page = await listed.json() as { total: number; items: { job: { job_id: string } }[] };
    expect(page.total).toBe(1);
    expect(page.items[0]?.job.job_id).toBe('2026-12-07_009_manual');
  });

  it('does not write D1 when GitHub fails', async () => {
    installGitHub('put-500');
    const res = await api('/api/jobs', {
      method: 'POST',
      body: JSON.stringify({ ...SPEC, job_id: '2026-12-07_010_fail' }),
    });
    expect(res.status).toBe(502);
    expect(d1CountAtPut).toBe(0);
    const row = await env.DB.prepare('SELECT job_id FROM jobs').first();
    expect(row).toBeNull();
    expect(calls.some((call) => call.method === 'DELETE')).toBe(false);
  });

  it('returns 409 when GitHub already has the file', async () => {
    installGitHub('put-422');
    const res = await api('/api/jobs', {
      method: 'POST',
      body: JSON.stringify({ ...SPEC, job_id: '2026-12-07_011_dup' }),
    });
    expect(res.status).toBe(409);
    const body = await res.json() as { error: { code: string } };
    expect(body.error.code).toBe('CONFLICT');
    expect(await env.DB.prepare('SELECT job_id FROM jobs').first()).toBeNull();
  });

  it('rolls back the GitHub file when the D1 insert fails', async () => {
    installGitHub('ok');
    await env.DB.prepare(
      "CREATE TRIGGER jobs_fail BEFORE INSERT ON jobs BEGIN SELECT RAISE(ABORT, 'forced'); END",
    ).run();
    const res = await api('/api/jobs', {
      method: 'POST',
      body: JSON.stringify({ ...SPEC, job_id: '2026-12-07_012_rollback' }),
    });
    expect(res.status).toBe(500);
    const body = await res.json() as { error: { code: string } };
    expect(body.error.code).toBe('DB_ERROR');
    expect(d1CountAtPut).toBe(0);
    expect(calls.map((call) => call.method)).toEqual(['PUT', 'DELETE']);
    expect(await env.DB.prepare('SELECT job_id FROM jobs').first()).toBeNull();
  });
});

describe('runner lifecycle', () => {
  async function seedJob(jobId: string): Promise<void> {
    installGitHub('ok');
    const res = await api('/api/jobs', { method: 'POST', body: JSON.stringify({ ...SPEC, job_id: jobId, notes: jobId }) });
    expect(res.status).toBe(201);
  }

  it('heartbeats, claims, streams progress, uploads, and completes', async () => {
    await seedJob('2026-12-07_020_run');
    const beat = await api('/api/runner/heartbeat', {
      method: 'POST',
      body: JSON.stringify({
        runner_id: 'mac-mini-main',
        hostname: 'chenyuejians-Mac-mini',
        status: 'idle',
        code_sha: 'abc',
        data_summary: { trade_days: 10 },
      }),
    }, true);
    expect(beat.status).toBe(200);
    const beatBody = await beat.json() as { ok: boolean; commands: unknown[]; server_time: string };
    expect(beatBody.ok).toBe(true);
    expect(beatBody.commands).toEqual([]);
    expect(beatBody.server_time).toMatch(/^\d{4}-\d{2}-\d{2}T/);

    const overview = await api('/api/overview');
    const overviewBody = await overview.json() as { runner: { online: boolean; status: string; runner_id: string }; stats: { queued: number } };
    expect(overviewBody.runner).toMatchObject({ runner_id: 'mac-mini-main', online: true, status: 'idle' });
    expect(overviewBody.stats.queued).toBe(1);

    const claim = await api('/api/runner/jobs/2026-12-07_020_run/claim', {
      method: 'POST',
      body: JSON.stringify({ runner_id: 'mac-mini-main', host: 'mini', pid: 7, code_sha: 'abc', spec: { ...SPEC, job_id: '2026-12-07_020_run' } }),
    }, true);
    expect(claim.status).toBe(200);
    const claimBody = await claim.json() as { job: { status: string }; run: { host: string; pid: number } };
    expect(claimBody.job.status).toBe('running');
    expect(claimBody.run).toMatchObject({ host: 'mini', pid: 7 });

    const progress = await api('/api/runner/jobs/2026-12-07_020_run/progress', {
      method: 'POST',
      body: JSON.stringify({
        seq: 2,
        current_date: '2023-01-04',
        days_done: 2,
        total_days: 10,
        progress_pct: 20,
        strategy_ret_pct: 1.2,
        benchmark_ret_pct: 0.4,
        max_dd_pct: -0.3,
        trade_count: 3,
        error_count: 0,
        curve_point: ['2023-01-04', 1.2, 0.4, -0.3],
        log_lines: ['day 1', 'day 2'],
      }),
    }, true);
    expect(progress.status).toBe(200);
    expect(await progress.json()).toEqual({ ok: true, cancel_requested: false });

    const stale = await api('/api/runner/jobs/2026-12-07_020_run/progress', {
      method: 'POST',
      body: JSON.stringify({
        seq: 1,
        current_date: '2023-01-03',
        days_done: 1,
        total_days: 10,
        progress_pct: 10,
        strategy_ret_pct: 0,
        benchmark_ret_pct: 0,
        max_dd_pct: 0,
        trade_count: 0,
        error_count: 0,
        log_lines: ['stale'],
      }),
    }, true);
    expect(stale.status).toBe(200);

    const live = await api('/api/jobs/2026-12-07_020_run/live');
    expect(live.status).toBe(200);
    const liveBody = await live.json() as { seq: number; log_tail: string; live_curve: [string, number, number, number][] };
    expect(liveBody.seq).toBe(2);
    expect(liveBody.log_tail).toBe('day 1\nday 2');
    expect(liveBody.live_curve).toEqual([['2023-01-04', 1.2, 0.4, -0.3]]);

    const unchanged = await api('/api/jobs/2026-12-07_020_run/live?since_seq=2');
    expect((await unchanged.json() as { unchanged?: boolean }).unchanged).toBe(true);

    const runningArtifact = await api('/api/runner/jobs/2026-12-07_020_run/artifacts/curve.json', {
      method: 'PUT',
      body: JSON.stringify({ job_id: '2026-12-07_020_run', dates: ['2023-01-04'], strategy_ret: [1.2], benchmark_ret: [0.4], excess_ret: [0.8], drawdown: [-0.3], total_value: [101200], daily_buy: [0], daily_sell: [0], monthly_returns: [] }),
      headers: { 'Content-Type': 'application/json' },
    }, true);
    expect(runningArtifact.status).toBe(200);
    const mid = await api('/api/jobs/2026-12-07_020_run/artifacts/curve.json');
    expect(mid.headers.get('cache-control')).toBe('private, no-store');
    expect(mid.headers.get('content-type')).toContain('application/json');

    const done = await api('/api/runner/jobs/2026-12-07_020_run/complete', {
      method: 'POST',
      body: JSON.stringify({
        status: 'done',
        finished_at: '2026-12-07T08:00:00Z',
        summary: {
          total_return_pct: 12.5,
          benchmark_return_pct: 3,
          max_drawdown_pct: -4,
          final_value: 112500,
          trading_days: 10,
          trades: { count: 3, total_fee: 1, realized_pnl: 2, buy_count: 2, sell_count: 1, error_count: 0, warn_count: 0 },
          data_dir: '/Users/chen/jqsim/data',
        },
        reconcile: null,
        artifact_files: ['curve.json'],
      }),
    }, true);
    expect(done.status).toBe(200);
    const doneBody = await done.json() as { job: { status: string }; run: { total_return_pct: number; final_value: number; data_dir?: string } };
    expect(doneBody.job.status).toBe('done');
    expect(doneBody.run.total_return_pct).toBe(12.5);
    expect(doneBody.run.final_value).toBe(112500);
    expect(doneBody.run.data_dir).toBeUndefined();

    const cached = await api('/api/jobs/2026-12-07_020_run/artifacts/curve.json');
    expect(cached.status).toBe(200);
    expect(cached.headers.get('cache-control')).toBe('public, max-age=300');
    const curve = await cached.json() as { dates: string[] };
    expect(curve.dates).toEqual(['2023-01-04']);

    const liveGone = await api('/api/jobs/2026-12-07_020_run/live');
    expect(liveGone.status).toBe(404);

    const detail = await api('/api/jobs/2026-12-07_020_run');
    const detailBody = await detail.json() as { job: { status: string }; run: { host: string }; live: null };
    expect(detailBody.job.status).toBe('done');
    expect(detailBody.run.host).toBe('mini');
    expect(detailBody.live).toBeNull();
  });

  it('issues a cancel command and accepts ack', async () => {
    await seedJob('2026-12-07_021_cancel');
    await api('/api/runner/jobs/2026-12-07_021_cancel/claim', {
      method: 'POST',
      body: JSON.stringify({ runner_id: 'mac-mini-main', host: 'mini', pid: 8, code_sha: 'abc' }),
    }, true);
    const cancel = await api('/api/jobs/2026-12-07_021_cancel/cancel', { method: 'POST' });
    expect(cancel.status).toBe(200);
    const cancelBody = await cancel.json() as { command: { id: number; type: string }; job: { cancel_requested: boolean; status: string } };
    expect(cancelBody.job.cancel_requested).toBe(true);
    expect(cancelBody.job.status).toBe('running');
    expect(cancelBody.command.type).toBe('cancel');

    const beat = await api('/api/runner/heartbeat', {
      method: 'POST',
      body: JSON.stringify({ runner_id: 'mac-mini-main', status: 'running', current_job_id: '2026-12-07_021_cancel' }),
    }, true);
    const beatBody = await beat.json() as { commands: { id: number; job_id: string; type: string }[] };
    expect(beatBody.commands).toEqual([{ id: cancelBody.command.id, job_id: '2026-12-07_021_cancel', type: 'cancel' }]);

    const progress = await api('/api/runner/jobs/2026-12-07_021_cancel/progress', {
      method: 'POST',
      body: JSON.stringify({
        seq: 1, current_date: '2023-01-03', days_done: 1, total_days: 10, progress_pct: 10,
        strategy_ret_pct: 0, benchmark_ret_pct: 0, max_dd_pct: 0, trade_count: 0, error_count: 0,
      }),
    }, true);
    expect(await progress.json()).toEqual({ ok: true, cancel_requested: true });

    const ack = await api(`/api/runner/commands/${cancelBody.command.id}/ack`, { method: 'POST', body: '{}' }, true);
    expect(ack.status).toBe(200);
    const again = await api('/api/runner/heartbeat', {
      method: 'POST',
      body: JSON.stringify({ runner_id: 'mac-mini-main', status: 'running', current_job_id: '2026-12-07_021_cancel' }),
    }, true);
    expect((await again.json() as { commands: unknown[] }).commands).toEqual([]);

    const queued = await api('/api/jobs', { method: 'POST', body: JSON.stringify({ ...SPEC, job_id: '2026-12-07_022_skip' }) });
    expect(queued.status).toBe(201);
    const skip = await api('/api/jobs/2026-12-07_022_skip/cancel', { method: 'POST' });
    const skipBody = await skip.json() as { job: { status: string } };
    expect(skipBody.job.status).toBe('cancelled');
    const claim = await api('/api/runner/jobs/2026-12-07_022_skip/claim', {
      method: 'POST',
      body: JSON.stringify({ runner_id: 'mac-mini-main' }),
    }, true);
    expect(claim.status).toBe(409);
  });

  it('claims a GitHub job that is not in D1 yet', async () => {
    const res = await api('/api/runner/jobs/2026-12-07_023_github/claim', {
      method: 'POST',
      body: JSON.stringify({
        runner_id: 'mac-mini-main',
        host: 'mini',
        pid: 9,
        code_sha: 'def',
        spec: { ...SPEC, job_id: '2026-12-07_023_github', author: 'Gemini' },
      }),
    }, true);
    expect(res.status).toBe(200);
    const body = await res.json() as { job: { source: string; status: string; author: string } };
    expect(body.job).toMatchObject({ source: 'github', status: 'running', author: 'Gemini' });
  });
});

describe('artifacts whitelist', () => {
  it('rejects path traversal and unknown names', async () => {
    installGitHub('ok');
    expect((await api('/api/jobs', { method: 'POST', body: JSON.stringify({ ...SPEC, job_id: '2026-12-07_030_art' }) })).status).toBe(201);
    const samples = [
      '/api/jobs/2026-12-07_030_art/artifacts/..%2F..%2Fsecret',
      '/api/jobs/2026-12-07_030_art/artifacts/%2e%2e%2fsecret',
      '/api/jobs/2026-12-07_030_art/artifacts/passwd',
      '/api/jobs/2026-12-07_030_art/artifacts/curve.json%00.txt',
      '/api/jobs/2026-12-07_030_art/artifacts/result.csv.bak',
    ];
    for (const path of samples) {
      const res = await api(path);
      expect([400, 404]).toContain(res.status);
      expect(res.status).not.toBe(200);
    }
    const put = await api('/api/runner/jobs/2026-12-07_030_art/artifacts/..%2F..%2Fsecret.txt', {
      method: 'PUT',
      body: 'nope',
    }, true);
    expect(put.status).toBe(400);
    const listed = await env.ARTIFACTS_BUCKET.list();
    expect(listed.objects.map((obj) => obj.key)).toEqual([]);

    const ok = await api('/api/runner/jobs/2026-12-07_030_art/artifacts/log.txt', {
      method: 'PUT',
      body: 'hello log',
      headers: { 'Content-Type': 'text/plain' },
    }, true);
    expect(ok.status).toBe(200);
    const got = await api('/api/jobs/2026-12-07_030_art/artifacts/log.txt');
    expect(got.status).toBe(200);
    expect(await got.text()).toBe('hello log');
    expect(got.headers.get('content-type')).toContain('text/plain');
    const after = await env.ARTIFACTS_BUCKET.list();
    expect(after.objects.map((obj) => obj.key)).toEqual(['runs/2026-12-07_030_art/log.txt']);
  });
});

describe('compare, strategies, sync, webhook', () => {
  it('aligns curves and reports parameter diffs', async () => {
    installGitHub('ok');
    for (const [id, score] of [['2026-12-07_040_a', 1], ['2026-12-07_040_b', 2]] as const) {
      expect((await api('/api/jobs', {
        method: 'POST',
        body: JSON.stringify({ ...SPEC, job_id: id, notes: id, params_override: { growth_min_score: score } }),
      })).status).toBe(201);
      const curve = {
        job_id: id,
        dates: id.endsWith('_a') ? ['2023-01-03', '2023-01-04'] : ['2023-01-04', '2023-01-05'],
        strategy_ret: id.endsWith('_a') ? [1, 2] : [3, 4],
        benchmark_ret: id.endsWith('_a') ? [0, 0] : [1, 1],
        excess_ret: id.endsWith('_a') ? [1, 2] : [2, 3],
        drawdown: [0, 0],
        total_value: [1, 1],
        daily_buy: [0, 0],
        daily_sell: [0, 0],
        monthly_returns: [],
      };
      expect((await api(`/api/runner/jobs/${id}/artifacts/curve.json`, {
        method: 'PUT',
        body: JSON.stringify(curve),
        headers: { 'Content-Type': 'application/json' },
      }, true)).status).toBe(200);
    }
    const res = await api('/api/compare?ids=2026-12-07_040_a,2026-12-07_040_b,2026-12-07_040_a');
    expect(res.status).toBe(200);
    const body = await res.json() as {
      curves: { dates: string[]; series: { job_id: string; strategy_ret: (number | null)[] }[] };
      param_diff: { key: string; values: Record<string, unknown> }[];
    };
    expect(body.curves.dates).toEqual(['2023-01-03', '2023-01-04', '2023-01-05']);
    expect(body.curves.series.map((series) => series.strategy_ret)).toEqual([
      [1, 2, null],
      [null, 3, 4],
    ]);
    const score = body.param_diff.find((row) => row.key === 'params_override.growth_min_score');
    expect(score?.values['2026-12-07_040_a']).toBe(1);
    expect(score?.values['2026-12-07_040_b']).toBe(2);
    expect((await api('/api/compare?ids=a,b,c,d,e')).status).toBe(400);
  });

  it('lists strategies from the GitHub tree and serves presets from cache', async () => {
    let treeHits = 0;
    network.use(http.all(/https:\/\/api\.github\.com\/.*/, ({ request }) => {
      const url = new URL(request.url);
      if (url.pathname.endsWith('/git/trees/main')) {
        treeHits += 1;
        return HttpResponse.json({
          tree: [
            { path: 'track1_live/strategy/adaptive_satellite_v2.19.py', type: 'blob', sha: 's1' },
            { path: 'track2_research/ideas/demo/strategy_alpha.py', type: 'blob', sha: 's2' },
            { path: 'track2_research/ideas/demo/notes.py', type: 'blob', sha: 's3' },
            { path: 'jobs/x/spec.json', type: 'blob', sha: 's4' },
          ],
        });
      }
      return HttpResponse.json({ message: url.pathname }, { status: 599 });
    }));
    const first = await api('/api/strategies');
    expect(first.status).toBe(200);
    const body = await first.json() as { strategies: { path: string; version?: string }[]; presets: { id: string }[] };
    expect(body.strategies.map((item) => item.path)).toEqual([
      'track1_live/strategy/adaptive_satellite_v2.19.py',
      'track2_research/ideas/demo/strategy_alpha.py',
    ]);
    expect(body.strategies[0]?.version).toBe('v2.19');
    expect(body.presets.map((item) => item.id)).toEqual(['v219_full', 'bear_stress', 'sim_period']);
    const second = await api('/api/strategies');
    expect(second.status).toBe(200);
    expect(treeHits).toBe(1);
  });

  it('mirrors main jobs and runner-results into D1', async () => {
    installGitHub('sync');
    const res = await api('/api/sync', { method: 'POST' });
    expect(res.status).toBe(200);
    const report = await res.json() as { ok: boolean; jobs_upserted: number; runs_upserted: number; errors: string[] };
    expect(report.ok).toBe(true);
    expect(report.errors).toEqual([]);
    expect(report.jobs_upserted).toBe(1);
    expect(report.runs_upserted).toBe(1);
    const detail = await api(`/api/jobs/${SYNC_SPEC.job_id}`);
    const body = await detail.json() as {
      job: { source: string; status: string; github_commit_sha: string };
      run: { total_return_pct: number; host: string; final_value: number; data_dir?: string };
    };
    expect(body.job).toMatchObject({ source: 'github', status: 'done', github_commit_sha: 'main-sha' });
    expect(body.run.total_return_pct).toBe(85.74);
    expect(body.run.host).toBe('chenyuejians-Mac-mini');
    expect(body.run.final_value).toBe(185740);
    expect(body.run.data_dir).toBeUndefined();
  });

  it('checks webhook HMAC and syncs push events', async () => {
    const payload = JSON.stringify({ ref: 'refs/heads/main' });
    const sig = await hmacSha256Hex('test-webhook-secret', utf8Buffer(payload));
    const bad = await api('/api/webhook/github', {
      method: 'POST',
      body: payload,
      headers: { 'X-Hub-Signature-256': 'sha256=deadbeef', 'X-GitHub-Event': 'push', 'Content-Type': 'application/json' },
    });
    expect(bad.status).toBe(401);

    const other = JSON.stringify({ ref: 'refs/heads/other' });
    const skip = await api('/api/webhook/github', {
      method: 'POST',
      body: other,
      headers: {
        'X-Hub-Signature-256': `sha256=${await hmacSha256Hex('test-webhook-secret', utf8Buffer(other))}`,
        'X-GitHub-Event': 'push',
        'Content-Type': 'application/json',
      },
    });
    expect(skip.status).toBe(200);
    expect(await skip.json()).toEqual({ ok: true, skipped: true });

    installGitHub('sync');
    const ok = await api('/api/webhook/github', {
      method: 'POST',
      body: payload,
      headers: { 'X-Hub-Signature-256': `sha256=${sig}`, 'X-GitHub-Event': 'push', 'Content-Type': 'application/json' },
    });
    expect(ok.status).toBe(200);
    const synced = await ok.json() as { ok: boolean; jobs_upserted: number };
    expect(synced.ok).toBe(true);
    expect(synced.jobs_upserted).toBe(1);

    const ctrl = createScheduledController({ scheduledTime: new Date('2026-12-07T00:00:00Z'), cron: '*/2 * * * *' });
    const ctx = createExecutionContext();
    if (!worker.scheduled) throw new Error('worker.scheduled missing');
    await worker.scheduled(ctrl, env, ctx);
    await waitOnExecutionContext(ctx);
    const row = await env.DB.prepare('SELECT status FROM jobs WHERE job_id = ?').bind(SYNC_SPEC.job_id).first<{ status: string }>();
    expect(row?.status).toBe('done');
  });
});
