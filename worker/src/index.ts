import { Hono } from 'hono';
import type { Env } from './env';
import { apiError } from './http';
import { publicRoutes } from './routes/public';
import { runnerRoutes } from './routes/runner';
import { webhookHandler } from './routes/webhook';
import { syncFromGitHub } from './services/sync';

const app = new Hono<{ Bindings: Env }>();

app.onError((err, c) => {
  console.error(err instanceof Error ? err.message : err);
  return apiError(c, 500, 'INTERNAL', '服务器内部错误');
});

app.route('/api/runner', runnerRoutes);
app.post('/api/webhook/github', webhookHandler);
app.route('/api', publicRoutes);

app.notFound((c) => {
  if (c.req.path.startsWith('/api/')) return apiError(c, 404, 'NOT_FOUND', '未知接口');
  return c.text('Not Found', 404);
});

const worker: ExportedHandler<Env> = {
  fetch: app.fetch,
  async scheduled(_controller, env, ctx) {
    ctx.waitUntil(syncFromGitHub(env).then(
      (report) => {
        if (report.errors.length) console.error('cron sync', report.errors.join('; '));
      },
      (err: unknown) => {
        console.error('cron sync failed', err instanceof Error ? err.message : err);
      },
    ));
  },
};

export default worker;
