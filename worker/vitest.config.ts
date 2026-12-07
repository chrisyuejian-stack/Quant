import fs from 'node:fs';
import path from 'node:path';
import { cloudflareTest, readD1Migrations } from '@cloudflare/vitest-plugin';
import { defineConfig } from 'vitest/config';

const dist = path.resolve(import.meta.dirname, '../web/dist');
fs.mkdirSync(dist, { recursive: true });
if (!fs.existsSync(path.join(dist, 'index.html'))) {
  fs.writeFileSync(path.join(dist, 'index.html'), '<!doctype html><title>Quant</title>\n');
}

export default defineConfig(async () => {
  const migrations = await readD1Migrations(path.join(import.meta.dirname, 'migrations'));
  return {
    plugins: [
      cloudflareTest({
        remoteBindings: false,
        wrangler: { configPath: './wrangler.toml' },
        miniflare: {
          bindings: {
            TEST_MIGRATIONS: migrations,
            RUNNER_TOKEN: 'test-runner-token-0123456789abcdef',
            GITHUB_TOKEN: 'test-github-token',
            GITHUB_WEBHOOK_SECRET: 'test-webhook-secret',
            GITHUB_OWNER: 'chrisyuejian-stack',
            GITHUB_REPO: 'Quant',
          },
        },
      }),
    ],
    test: {
      fileParallelism: false,
      sequence: { concurrent: false },
      setupFiles: ['./test/setup.ts'],
    },
  };
});
