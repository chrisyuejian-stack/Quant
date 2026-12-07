import { createMiddleware } from "hono/factory";
import type { Env } from "../types";
import { fail } from "../validation";

// Hash both inputs to a fixed size; timingSafeEqual never compares variable lengths.
export async function constantTimeEqual(
  a: string,
  b: string,
): Promise<boolean> {
  const enc = new TextEncoder();
  const [left, right] = await Promise.all(
    [a, b].map((x) => crypto.subtle.digest("SHA-256", enc.encode(x))),
  );
  return crypto.subtle.timingSafeEqual(left, right);
}
export const runnerAuth = createMiddleware<Env>(async (c, next) => {
  const auth = c.req.header("Authorization") ?? "";
  if (
    !c.env.RUNNER_TOKEN ||
    !auth.startsWith("Bearer ") ||
    !(await constantTimeEqual(auth.slice(7), c.env.RUNNER_TOKEN))
  )
    fail(401, "UNAUTHORIZED", "Invalid runner token");
  await next();
});
export const humanAuth = createMiddleware<Env>(async (c, next) => {
  const enforceJwt =
    c.env.ACCESS_ENFORCE === "1" ||
    c.env.ACCESS_ENFORCE?.toLowerCase() === "true";
  if (enforceJwt) {
    const jwt = (c.req.header("Cf-Access-Jwt-Assertion") ?? "").trim();
    if (!jwt || jwt.split(".").length !== 3)
      fail(
        401,
        "ACCESS_REQUIRED",
        "Cloudflare Access JWT assertion required",
      );
  }
  if (
    c.env.ACCESS_EMAIL &&
    !(await constantTimeEqual(
      c.req.header("Cf-Access-Authenticated-User-Email") ?? "",
      c.env.ACCESS_EMAIL,
    ))
  )
    fail(401, "UNAUTHORIZED", "Access identity required");
  // Block cross-site browser mutations even if Access cookies are present.
  const origin = c.req.header("Origin");
  if (
    !["GET", "HEAD", "OPTIONS"].includes(c.req.method) &&
    origin &&
    origin !== new URL(c.req.url).origin
  )
    fail(401, "INVALID_ORIGIN", "Same-origin request required");
  await next();
});
export async function verifyWebhook(
  secret: string,
  payload: string,
  signature: string,
) {
  if (!/^sha256=[a-f0-9]{64}$/.test(signature)) return false;
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["verify"],
  );
  const bytes = Uint8Array.from(signature.slice(7).match(/../g)!, (x) =>
    parseInt(x, 16),
  );
  return crypto.subtle.verify("HMAC", key, bytes, enc.encode(payload));
}
