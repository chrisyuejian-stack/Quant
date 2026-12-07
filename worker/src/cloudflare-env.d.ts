import type { D1Migration } from 'cloudflare:test';

declare global {
  namespace Cloudflare {
    interface Env {
      DB: D1Database;
      ARTIFACTS_BUCKET: R2Bucket;
      ASSETS?: Fetcher;
      RUNNER_TOKEN?: string;
      GITHUB_TOKEN?: string;
      GITHUB_WEBHOOK_SECRET?: string;
      GITHUB_OWNER?: string;
      GITHUB_REPO?: string;
      REQUIRE_CF_ACCESS?: string;
      TEST_MIGRATIONS: D1Migration[];
    }
  }
}

export {};
