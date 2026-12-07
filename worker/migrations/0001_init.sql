-- Quant 线上回测 GUI D1 初始化 Schema (PROTOCOL v1)

CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  source TEXT NOT NULL DEFAULT 'github',        -- 'gui' | 'github'
  author TEXT NOT NULL,
  strategy TEXT NOT NULL,
  start_date TEXT NOT NULL,
  end_date TEXT NOT NULL,
  initial_cash REAL NOT NULL DEFAULT 100000,
  benchmark TEXT DEFAULT '000852.XSHG',
  price_mode TEXT DEFAULT 'open',
  params_override TEXT DEFAULT '{}',            -- JSON string
  reconcile_against TEXT,
  notes TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'queued',        -- 'queued' | 'running' | 'uploading' | 'done' | 'failed' | 'cancelled'
  cancel_requested INTEGER NOT NULL DEFAULT 0,
  github_path TEXT,
  github_commit_sha TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
  job_id TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  host TEXT,
  pid INTEGER,
  code_sha TEXT,
  started_at TEXT,
  finished_at TEXT,
  elapsed_seconds REAL,
  total_return_pct REAL,
  benchmark_return_pct REAL,
  excess_return_pct REAL,
  annualized_return_pct REAL,
  max_drawdown_pct REAL,
  max_drawdown_date TEXT,
  sharpe_rf0 REAL,
  sharpe_rf04 REAL,
  trade_count INTEGER,
  error_count INTEGER,
  annual_json TEXT,
  segments_json TEXT,
  trades_json TEXT,
  reconcile_json TEXT,
  summary_json TEXT,
  artifact_files_json TEXT DEFAULT '[]',
  error TEXT,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (job_id) REFERENCES jobs(job_id)
);

CREATE TABLE IF NOT EXISTS job_live (
  job_id TEXT PRIMARY KEY,
  seq INTEGER NOT NULL DEFAULT 0,
  current_date TEXT,
  days_done INTEGER NOT NULL DEFAULT 0,
  total_days INTEGER NOT NULL DEFAULT 0,
  progress_pct REAL NOT NULL DEFAULT 0,
  strategy_ret_pct REAL NOT NULL DEFAULT 0,
  benchmark_ret_pct REAL NOT NULL DEFAULT 0,
  max_dd_pct REAL NOT NULL DEFAULT 0,
  trade_count INTEGER NOT NULL DEFAULT 0,
  error_count INTEGER NOT NULL DEFAULT 0,
  live_curve_json TEXT DEFAULT '[]',            -- [[date, strat_ret, bench_ret, dd], ...]
  log_tail TEXT DEFAULT '',                     -- 最近 80 行日志
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runners (
  runner_id TEXT PRIMARY KEY,
  hostname TEXT,
  status TEXT NOT NULL DEFAULT 'idle',          -- 'idle' | 'running'
  current_job_id TEXT,
  code_sha TEXT,
  data_summary_json TEXT DEFAULT '{}',
  last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS commands (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id TEXT NOT NULL,
  type TEXT NOT NULL,                           -- 'cancel'
  created_at TEXT NOT NULL,
  acked_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_commands_unacked ON commands(acked_at, created_at);
