import type {
  JobLiveSnapshot,
  JobRecord,
  RunSummary,
} from '../../docs/web_gui/protocol_types';

export interface Env {
  DB: D1Database;
  ARTIFACTS_BUCKET: R2Bucket;
  ASSETS?: Fetcher;
  RUNNER_TOKEN?: string;
  GITHUB_TOKEN?: string;
  GITHUB_WEBHOOK_SECRET?: string;
  GITHUB_OWNER?: string;
  GITHUB_REPO?: string;
  /** 设为 "true" 时，人类接口要求 Cf-Access-Authenticated-User-Email。生产默认由边缘 Access 保护。 */
  REQUIRE_CF_ACCESS?: string;
}

export type AppEnv = { Bindings: Env };

export interface JobWithRun {
  job: JobRecord;
  run: RunSummary | null;
  live: JobLiveSnapshot | null;
}

export interface SyncReport {
  jobs_seen: number;
  jobs_upserted: number;
  runs_seen: number;
  runs_upserted: number;
  errors: string[];
}
