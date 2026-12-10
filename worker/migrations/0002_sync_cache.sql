-- Incremental GitHub sync cache (eliminates redundant blob downloads & 5000 req/hr exhaustion)

CREATE TABLE IF NOT EXISTS sync_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_blobs (
  path TEXT PRIMARY KEY,
  sha TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
