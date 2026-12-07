import { defineConfig } from "vitest/config";
import { cloudflareTest, readD1Migrations } from "@cloudflare/vitest-plugin";
export default defineConfig({
  plugins: [
    cloudflareTest(async () => ({
      main: "./src/index.ts",
      miniflare: {
        compatibilityDate: "2026-12-01",
        compatibilityFlags: ["nodejs_compat"],
        d1Databases: ["DB"],
        r2Buckets: ["ARTIFACTS_BUCKET"],
        bindings: {
          RUNNER_TOKEN: "test-runner-token-not-a-real-secret",
          GITHUB_TOKEN: "test-github-token",
          GITHUB_REPO: "chrisyuejian-stack/Quant",
          MIGRATIONS: await readD1Migrations("./migrations"),
        },
      },
    })),
  ],
  test: { setupFiles: ["./test/setup.ts"], fileParallelism: false },
});
