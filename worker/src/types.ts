export interface Bindings {
  DB: D1Database;
  ARTIFACTS_BUCKET: R2Bucket;
  ASSETS?: Fetcher;
  RUNNER_TOKEN: string;
  GITHUB_TOKEN: string;
  GITHUB_WEBHOOK_SECRET?: string;
  GITHUB_REPO?: string;
  ACCESS_EMAIL?: string;
  ACCESS_ENFORCE?: string;
  DEEPSEEK_API_KEY?: string;
  DEEPSEEK_BASE_URL?: string;
  COPILOT_PASSPHRASE?: string;
  AI_ACCESS_PASSPHRASE?: string;
  COPILOT_COOKIE_SECRET?: string;
  COPILOT_ALLOW_ANONYMOUS?: string;
  COPILOT_DEFAULT_MODEL?: string;
  COPILOT_DAILY_MAX_REQUESTS?: string;
  COPILOT_DAILY_MAX_TOKENS?: string;
  COPILOT_DAILY_MAX_USD?: string;
}
export type Env = { Bindings: Bindings };
export type Row = Record<string, any>;
export const terminal = (s: string) =>
  ["done", "failed", "cancelled"].includes(s);
export const now = () => new Date().toISOString();
export const artifacts = {
  "curve.json": "application/json; charset=utf-8",
  "positions.json": "application/json; charset=utf-8",
  "signals.json": "application/json; charset=utf-8",
  "transactions.json": "application/json; charset=utf-8",
  "log.txt": "text/plain; charset=utf-8",
  "result.csv": "text/csv; charset=utf-8",
  "transaction.csv": "text/csv; charset=utf-8",
  "position.csv": "text/csv; charset=utf-8",
} as const;
