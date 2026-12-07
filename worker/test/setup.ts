import { env } from "cloudflare:workers";
import { applyD1Migrations, reset } from "cloudflare:test";
import { beforeEach, afterEach, vi } from "vitest";
import { clearStrategyCache } from "../src/services/github";
beforeEach(async () => {
  await applyD1Migrations(env.DB, env.MIGRATIONS);
  clearStrategyCache();
});
afterEach(async () => {
  vi.restoreAllMocks();
  await reset();
});
