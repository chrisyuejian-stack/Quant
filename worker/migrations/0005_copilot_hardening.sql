-- DeepSeek Copilot red-team hardening: server-side session revocation version

CREATE TABLE IF NOT EXISTS copilot_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

INSERT OR IGNORE INTO copilot_meta (key, value, updated_at)
VALUES ('session_version', '1', '2026-12-14T00:00:00.000Z');
