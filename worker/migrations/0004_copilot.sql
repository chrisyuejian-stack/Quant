-- DeepSeek Quant Copilot daily usage ledger & auth brute-force guard (Phase 1)

CREATE TABLE IF NOT EXISTS copilot_usage_daily (
  day TEXT PRIMARY KEY,                         -- YYYY-MM-DD (UTC+8 Beijing date)
  req_count INTEGER NOT NULL DEFAULT 0,
  prompt_tokens INTEGER NOT NULL DEFAULT 0,
  cache_hit_tokens INTEGER NOT NULL DEFAULT 0,
  completion_tokens INTEGER NOT NULL DEFAULT 0,
  web_search_count INTEGER NOT NULL DEFAULT 0,
  web_fetch_count INTEGER NOT NULL DEFAULT 0,
  asr_seconds INTEGER NOT NULL DEFAULT 0,
  tts_chars INTEGER NOT NULL DEFAULT 0,
  est_usd REAL NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS copilot_auth_attempts (
  ip_hash TEXT PRIMARY KEY,
  fail_count INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT,
  updated_at TEXT NOT NULL
);
