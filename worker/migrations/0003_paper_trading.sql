-- Live Shadow Paper-Trading Portfolios (synced daily after 16:45 Mac mini data update + on-demand GUI creation)

CREATE TABLE IF NOT EXISTS paper_portfolios (
  portfolio_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  strategy TEXT NOT NULL,
  strategy_version TEXT DEFAULT '',
  benchmark TEXT NOT NULL DEFAULT '000300.XSHG',
  start_date TEXT NOT NULL,
  initial_cash REAL NOT NULL DEFAULT 250000,
  params_json TEXT NOT NULL DEFAULT '{}',
  enabled INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'active',          -- 'active' | 'paused'
  last_trade_date TEXT,
  total_value REAL,
  cash REAL,
  total_return_pct REAL,
  benchmark_return_pct REAL,
  excess_return_pct REAL,
  daily_return_pct REAL,
  max_drawdown_pct REAL,
  sharpe_rf0 REAL,
  sharpe_rf04 REAL,
  max_single_wt_pct REAL,
  trade_count INTEGER NOT NULL DEFAULT 0,
  holdings_json TEXT NOT NULL DEFAULT '[]',
  recent_trades_json TEXT NOT NULL DEFAULT '[]',
  curve_json TEXT NOT NULL DEFAULT '[]',
  meta_json TEXT NOT NULL DEFAULT '{}',
  updated_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_paper_enabled ON paper_portfolios(enabled, updated_at DESC);
