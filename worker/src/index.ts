import { Hono } from "hono";
import { HTTPException } from "hono/http-exception";
import { bodyLimit } from "hono/body-limit";
import type { Env, Bindings } from "./types";
import { runner } from "./routes/runner";
import { publicRoutes } from "./routes/public";
import { copilotRoutes } from "./routes/copilot";
import { verifyWebhook } from "./middleware/auth";
import { fail } from "./validation";
import { syncGitHub } from "./services/sync";
export const app = new Hono<Env>();
app.use("/api/*", async (c, next) => {
  c.header("Cache-Control", "no-store");
  c.header("X-Content-Type-Options", "nosniff");
  await next();
});
app.use("/api/*", async (c, next) => {
  if (c.req.method !== "PUT") {
    const isWebhook = c.req.path === "/api/webhook/github";
    const isAsr = c.req.path === "/api/copilot/asr";
    const maxBytes = isAsr
      ? 9 * 1024 * 1024
      : isWebhook
        ? 2 * 1024 * 1024
        : 256 * 1024;
    return bodyLimit({
      maxSize: maxBytes,
      onError: (c) =>
        c.json(
          {
            error: {
              code: "BODY_TOO_LARGE",
              message: isAsr
                ? "Audio upload exceeds 9 MiB"
                : isWebhook
                  ? "Webhook body exceeds 2 MiB"
                  : "JSON body exceeds 256 KiB",
            },
          },
          413,
        ),
    })(c, next);
  }
  return next();
});
app.route("/api/runner", runner);
app.route("/api/copilot", copilotRoutes);
app.post("/api/webhook/github", async (c) => {
  if (!c.env.GITHUB_WEBHOOK_SECRET)
    fail(
      503,
      "WEBHOOK_DISABLED",
      "Webhook secret not configured; use Cron sync",
    );
  const payload = await c.req.text();
  if (
    !(await verifyWebhook(
      c.env.GITHUB_WEBHOOK_SECRET,
      payload,
      c.req.header("X-Hub-Signature-256") ?? "",
    ))
  )
    fail(401, "INVALID_SIGNATURE", "Invalid GitHub webhook signature");
  let event: any;
  try {
    event = JSON.parse(payload);
  } catch {
    fail(400, "INVALID_JSON", "Invalid webhook JSON");
  }
  const kind = c.req.header("X-GitHub-Event");
  if (kind === "ping") return c.json({ ok: true });
  if (
    kind !== "push" ||
    event.repository?.full_name !==
      (c.env.GITHUB_REPO ?? "chrisyuejian-stack/Quant") ||
    !["refs/heads/main", "refs/heads/runner-results"].includes(event.ref)
  )
    return c.json({ ok: true, ignored: true });
  c.executionCtx.waitUntil(syncGitHub(c.env));
  return c.json({ ok: true, accepted: true }, 202);
});
app.route("/api", publicRoutes);
app.all("/api/*", (c) =>
  c.json(
    { error: { code: "NOT_FOUND", message: "Unknown API endpoint" } },
    404,
  ),
);
app.all("*", (c) =>
  c.env.ASSETS
    ? c.env.ASSETS.fetch(c.req.raw)
    : c.json(
        {
          error: { code: "NOT_FOUND", message: "Static assets not available" },
        },
        404,
      ),
);
app.onError((error, c) => {
  if (error instanceof HTTPException) return error.getResponse();
  console.error("Worker request failed", error.name);
  return c.json(
    {
      error: {
        code: "INTERNAL_ERROR",
        message: "Request failed; retry or inspect Worker logs",
      },
    },
    500,
  );
});
export default {
  fetch: app.fetch,
  scheduled(_event: ScheduledController, env: Bindings, ctx: ExecutionContext) {
    ctx.waitUntil(syncGitHub(env));
  },
} satisfies ExportedHandler<Bindings>;
