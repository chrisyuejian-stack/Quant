import type { Context } from "hono";
import { constantTimeEqual } from "../middleware/auth";
import type { Bindings, Env } from "../types";
import { now } from "../types";
import { getBeijingTimeParts } from "./marketToday";

export const COPILOT_COOKIE_NAME = "quant_copilot_session";
const SESSION_TTL_SEC = 30 * 24 * 3600; // 30 days
const PROPOSAL_TTL_SEC = 30 * 60; // 30 minutes
const MAX_AUTH_FAILS = 5;
const LOCKOUT_MS = 15 * 60 * 1000;

export type CopilotAuthMode = "access" | "passphrase" | "anonymous" | "unconfigured";

export function getPassphrase(env: Bindings): string {
  return (env.COPILOT_PASSPHRASE || env.AI_ACCESS_PASSPHRASE || "").trim();
}

export function getAuthMode(env: Bindings): CopilotAuthMode {
  const enforceJwt =
    env.ACCESS_ENFORCE === "1" || env.ACCESS_ENFORCE?.toLowerCase() === "true";
  if (enforceJwt) return "access";
  if (getPassphrase(env)) return "passphrase";
  if (env.COPILOT_ALLOW_ANONYMOUS === "1") return "anonymous";
  return "unconfigured";
}

function getSigningSecret(env: Bindings): string {
  return (
    env.COPILOT_COOKIE_SECRET ||
    `${getPassphrase(env)}::${env.RUNNER_TOKEN || "quant"}::copilot-v2`
  );
}

function toHex(buf: ArrayBuffer): string {
  return Array.from(new Uint8Array(buf))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

async function hmacSign(secret: string, payload: string): Promise<string> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(payload));
  return toHex(sig);
}

export async function sha256Hex(input: string): Promise<string> {
  const buf = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(input),
  );
  return toHex(buf);
}

export async function getSessionVersion(db: D1Database): Promise<number> {
  try {
    const row = await db
      .prepare("SELECT value FROM copilot_meta WHERE key = 'session_version'")
      .first<{ value: string }>();
    const parsed = Number(row?.value);
    return Number.isFinite(parsed) && parsed >= 1 ? Math.floor(parsed) : 1;
  } catch {
    return 1;
  }
}

export async function revokeAllSessions(db: D1Database): Promise<number> {
  const ts = now();
  try {
    const row = await db
      .prepare(
        `INSERT INTO copilot_meta (key, value, updated_at)
         VALUES ('session_version', '2', ?)
         ON CONFLICT(key) DO UPDATE SET
           value = CAST(CAST(value AS INTEGER) + 1 AS TEXT),
           updated_at = excluded.updated_at
         RETURNING value`,
      )
      .bind(ts)
      .first<{ value: string }>();
    return Number(row?.value) || 2;
  } catch {
    return 2;
  }
}

export async function createSessionToken(env: Bindings): Promise<string> {
  const ver = await getSessionVersion(env.DB);
  const exp = Math.floor(Date.now() / 1000) + SESSION_TTL_SEC;
  const nonce = crypto.randomUUID().replace(/-/g, "").slice(0, 16);
  const payload = `v2.${ver}.${exp}.${nonce}`;
  const sig = await hmacSign(getSigningSecret(env), payload);
  return `${payload}.${sig}`;
}

export async function verifySessionToken(
  env: Bindings,
  token: string,
): Promise<boolean> {
  if (!token) return false;
  const parts = token.split(".");
  if (parts.length !== 5 || parts[0] !== "v2") return false;
  const ver = Number(parts[1]);
  const exp = Number(parts[2]);
  if (!Number.isFinite(ver) || !Number.isFinite(exp)) return false;
  if (exp < Math.floor(Date.now() / 1000)) return false;
  const currentVer = await getSessionVersion(env.DB);
  if (ver !== currentVer) return false;
  const payload = `${parts[0]}.${parts[1]}.${parts[2]}.${parts[3]}`;
  const expected = await hmacSign(getSigningSecret(env), payload);
  return constantTimeEqual(parts[4], expected);
}

function canonicalJson(val: unknown): string {
  if (val === null || typeof val !== "object") return JSON.stringify(val);
  if (Array.isArray(val)) return `[${val.map(canonicalJson).join(",")}]`;
  const obj = val as Record<string, unknown>;
  const keys = Object.keys(obj).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalJson(obj[k])}`).join(",")}}`;
}

export async function signProposalToken(
  env: Bindings,
  proposalId: string,
  kind: "job" | "sweep",
  payload: Record<string, unknown>,
): Promise<string> {
  const exp = Math.floor(Date.now() / 1000) + PROPOSAL_TTL_SEC;
  const bodyHash = await sha256Hex(`${proposalId}|${kind}|${canonicalJson(payload)}`);
  const msg = `prop.v1.${exp}.${bodyHash}`;
  const sig = await hmacSign(getSigningSecret(env), msg);
  return `${exp}.${sig}`;
}

export async function verifyProposalToken(
  env: Bindings,
  proposalId: string,
  kind: "job" | "sweep",
  payload: Record<string, unknown>,
  token: string,
): Promise<boolean> {
  if (!token || !proposalId) return false;
  const idx = token.indexOf(".");
  if (idx <= 0) return false;
  const exp = Number(token.slice(0, idx));
  const sig = token.slice(idx + 1);
  if (!Number.isFinite(exp) || exp < Math.floor(Date.now() / 1000)) return false;
  const bodyHash = await sha256Hex(`${proposalId}|${kind}|${canonicalJson(payload)}`);
  const msg = `prop.v1.${exp}.${bodyHash}`;
  const expected = await hmacSign(getSigningSecret(env), msg);
  return constantTimeEqual(sig, expected);
}

export function readCookie(cookieHeader: string | undefined, name: string): string {
  if (!cookieHeader) return "";
  for (const part of cookieHeader.split(";")) {
    const idx = part.indexOf("=");
    if (idx <= 0) continue;
    const k = part.slice(0, idx).trim();
    if (k === name) return decodeURIComponent(part.slice(idx + 1).trim());
  }
  return "";
}

export function buildSetCookieHeader(
  token: string,
  reqUrl: string,
  maxAge = SESSION_TTL_SEC,
): string {
  const isHttps = reqUrl.startsWith("https://");
  const attrs = [
    `${COPILOT_COOKIE_NAME}=${encodeURIComponent(token)}`,
    "Path=/api/copilot",
    "HttpOnly",
    "SameSite=Strict",
    `Max-Age=${maxAge}`,
  ];
  if (isHttps) attrs.push("Secure");
  return attrs.join("; ");
}

export async function isAuthorizedRequest(c: Context<Env>): Promise<{
  ok: boolean;
  mode: CopilotAuthMode;
  status: 200 | 401 | 503;
  code?: string;
  message?: string;
}> {
  const mode = getAuthMode(c.env);
  if (mode === "unconfigured") {
    return {
      ok: false,
      mode,
      status: 503,
      code: "COPILOT_AUTH_NOT_CONFIGURED",
      message:
        "未配置 COPILOT_PASSPHRASE（且 ACCESS_ENFORCE=0），为防止公网刷费已拒绝调用 DeepSeek。请先配置 Worker Secret COPILOT_PASSPHRASE。",
    };
  }
  if (mode === "anonymous") {
    return { ok: true, mode, status: 200 };
  }
  if (mode === "access") {
    const jwt = (c.req.header("Cf-Access-Jwt-Assertion") ?? "").trim();
    if (!jwt || jwt.split(".").length !== 3) {
      return {
        ok: false,
        mode,
        status: 401,
        code: "ACCESS_REQUIRED",
        message: "Cloudflare Access authentication required",
      };
    }
    if (
      c.env.ACCESS_EMAIL &&
      !(await constantTimeEqual(
        c.req.header("Cf-Access-Authenticated-User-Email") ?? "",
        c.env.ACCESS_EMAIL,
      ))
    ) {
      return {
        ok: false,
        mode,
        status: 401,
        code: "UNAUTHORIZED",
        message: "Access identity mismatch",
      };
    }
    return { ok: true, mode, status: 200 };
  }
  // mode === "passphrase"
  const cookieToken = readCookie(c.req.header("Cookie"), COPILOT_COOKIE_NAME);
  if (await verifySessionToken(c.env, cookieToken)) {
    return { ok: true, mode, status: 200 };
  }
  return {
    ok: false,
    mode,
    status: 401,
    code: "COPILOT_AUTH_REQUIRED",
    message: "请先输入 DeepSeek 副驾解锁口令",
  };
}

export async function verifyMutatingOrigin(c: Context<Env>): Promise<boolean> {
  const reqOrigin = new URL(c.req.url).origin;
  const origin = (c.req.header("Origin") ?? "").trim();
  if (origin) {
    if (origin === reqOrigin) return true;
    const hubProxy = c.req.header("X-Local-Hub-Proxy");
    const hubToken = c.req.header("X-Runner-Token") ?? "";
    if (
      hubProxy === "1" &&
      c.env.RUNNER_TOKEN &&
      (await constantTimeEqual(hubToken, c.env.RUNNER_TOKEN))
    ) {
      return true;
    }
    return false;
  }
  if (c.env.COPILOT_ALLOW_ANONYMOUS === "1") return true;
  const hubProxy = c.req.header("X-Local-Hub-Proxy");
  const hubToken = c.req.header("X-Runner-Token") ?? "";
  if (
    hubProxy === "1" &&
    c.env.RUNNER_TOKEN &&
    (await constantTimeEqual(hubToken, c.env.RUNNER_TOKEN))
  ) {
    return true;
  }
  if ((c.req.header("Sec-Fetch-Site") ?? "").toLowerCase() === "same-origin") {
    return true;
  }
  return false;
}

export async function checkAuthRateLimit(
  db: D1Database,
  clientIp: string,
): Promise<{ allowed: boolean; retryAfterSec?: number }> {
  const ipHash = await sha256Hex(`copilot-ip:${clientIp || "unknown"}`);
  const row = await db
    .prepare(
      "SELECT fail_count, locked_until FROM copilot_auth_attempts WHERE ip_hash = ?",
    )
    .bind(ipHash)
    .first<{ fail_count: number; locked_until: string | null }>();
  if (!row || !row.locked_until) return { allowed: true };
  const untilMs = Date.parse(row.locked_until);
  if (Number.isFinite(untilMs) && untilMs > Date.now()) {
    return {
      allowed: false,
      retryAfterSec: Math.max(1, Math.ceil((untilMs - Date.now()) / 1000)),
    };
  }
  return { allowed: true };
}

/** Single atomic SQL increment & lock check (eliminates concurrent brute-force race R1-1). */
export async function recordAuthFailure(
  db: D1Database,
  clientIp: string,
): Promise<{ failCount: number; lockedUntil: string | null }> {
  const ipHash = await sha256Hex(`copilot-ip:${clientIp || "unknown"}`);
  const nowStr = now();
  const lockStr = new Date(Date.now() + LOCKOUT_MS).toISOString();
  const row = await db
    .prepare(
      `INSERT INTO copilot_auth_attempts (ip_hash, fail_count, locked_until, updated_at)
       VALUES (?, 1, NULL, ?)
       ON CONFLICT(ip_hash) DO UPDATE SET
         fail_count = CASE
           WHEN locked_until IS NOT NULL AND locked_until <= ? THEN 1
           ELSE fail_count + 1
         END,
         locked_until = CASE
           WHEN locked_until IS NOT NULL AND locked_until > ? THEN locked_until
           WHEN (CASE WHEN locked_until IS NOT NULL AND locked_until <= ? THEN 1 ELSE fail_count + 1 END) >= ? THEN ?
           ELSE NULL
         END,
         updated_at = ?
       RETURNING fail_count, locked_until`,
    )
    .bind(ipHash, nowStr, nowStr, nowStr, nowStr, MAX_AUTH_FAILS, lockStr, nowStr)
    .first<{ fail_count: number; locked_until: string | null }>();
  return {
    failCount: Number(row?.fail_count ?? 1),
    lockedUntil: row?.locked_until ?? null,
  };
}

export async function clearAuthFailures(
  db: D1Database,
  clientIp: string,
): Promise<void> {
  const ipHash = await sha256Hex(`copilot-ip:${clientIp || "unknown"}`);
  await db
    .prepare("DELETE FROM copilot_auth_attempts WHERE ip_hash = ?")
    .bind(ipHash)
    .run();
}

export interface DailyUsageSnapshot {
  day: string;
  req_count: number;
  max_requests: number;
  prompt_tokens: number;
  cache_hit_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  max_tokens: number;
  web_search_count: number;
  web_fetch_count: number;
  asr_seconds: number;
  tts_chars: number;
  est_usd: number;
  max_usd: number;
  est_cny: number;
}

export function getTodayBeijingDay(): string {
  return getBeijingTimeParts(new Date()).date;
}

export function getQuotaLimits(env: Bindings): {
  maxRequests: number;
  maxTokens: number;
  maxUsd: number;
} {
  return {
    maxRequests: Math.max(1, Number(env.COPILOT_DAILY_MAX_REQUESTS || 80) || 80),
    maxTokens: Math.max(
      10_000,
      Number(env.COPILOT_DAILY_MAX_TOKENS || 1_200_000) || 1_200_000,
    ),
    maxUsd: Math.max(0.05, Number(env.COPILOT_DAILY_MAX_USD || 2.0) || 2.0),
  };
}

export function estimateDeepSeekCostUsd(params: {
  model: string;
  promptTokens?: number;
  cacheHitTokens?: number;
  completionTokens?: number;
  webSearches?: number;
  webFetches?: number;
  asrSeconds?: number;
  ttsChars?: number;
}): number {
  const isPro = params.model.includes("pro");
  // Conservative Peak rates from https://api-docs.deepseek.com/quick_start/pricing/ (Nov 2026)
  const hitRate = isPro ? 0.044 : 0.006;
  const missRate = isPro ? 1.32 : 0.30;
  const outRate = isPro ? 3.96 : 1.20;
  const prompt = Math.max(0, params.promptTokens ?? 0);
  const hit = Math.min(prompt, Math.max(0, params.cacheHitTokens ?? 0));
  const miss = Math.max(0, prompt - hit);
  const comp = Math.max(0, params.completionTokens ?? 0);
  const tokenCost =
    (hit * hitRate + miss * missRate + comp * outRate) / 1_000_000;
  const searchCost =
    ((params.webSearches ?? 0) + (params.webFetches ?? 0)) * (0.75 / 1000);
  const asrCost = ((params.asrSeconds ?? 0) / 3600) * 0.058;
  const ttsCost = ((params.ttsChars ?? 0) / 10_000) * 0.225;
  return Number((tokenCost + searchCost + asrCost + ttsCost).toFixed(6));
}

export async function getDailyUsage(env: Bindings): Promise<DailyUsageSnapshot> {
  const day = getTodayBeijingDay();
  const { maxRequests, maxTokens, maxUsd } = getQuotaLimits(env);
  const row = await env.DB.prepare(
    "SELECT * FROM copilot_usage_daily WHERE day = ?",
  )
    .bind(day)
    .first<Record<string, number>>();
  const prompt = Number(row?.prompt_tokens ?? 0);
  const comp = Number(row?.completion_tokens ?? 0);
  const estUsd = Number(row?.est_usd ?? 0);
  return {
    day,
    req_count: Number(row?.req_count ?? 0),
    max_requests: maxRequests,
    prompt_tokens: prompt,
    cache_hit_tokens: Number(row?.cache_hit_tokens ?? 0),
    completion_tokens: comp,
    total_tokens: prompt + comp,
    max_tokens: maxTokens,
    web_search_count: Number(row?.web_search_count ?? 0),
    web_fetch_count: Number(row?.web_fetch_count ?? 0),
    asr_seconds: Number(row?.asr_seconds ?? 0),
    tts_chars: Number(row?.tts_chars ?? 0),
    est_usd: Number(estUsd.toFixed(4)),
    max_usd: maxUsd,
    est_cny: Number((estUsd * 7.25).toFixed(4)),
  };
}

/**
 * Atomically reserve 1 daily request slot across /chat, /asr, and /tts (fixes R2-1 & R2-2 concurrency/abort bypass).
 */
export async function reserveDailyRequest(env: Bindings): Promise<{
  ok: boolean;
  message?: string;
  usage: DailyUsageSnapshot;
}> {
  const day = getTodayBeijingDay();
  const { maxRequests, maxTokens, maxUsd } = getQuotaLimits(env);
  const ts = now();

  await env.DB.prepare(
    `INSERT OR IGNORE INTO copilot_usage_daily (
      day, req_count, prompt_tokens, cache_hit_tokens, completion_tokens,
      web_search_count, web_fetch_count, asr_seconds, tts_chars, est_usd, updated_at
    ) VALUES (?, 0, 0, 0, 0, 0, 0, 0, 0, 0, ?)`,
  )
    .bind(day, ts)
    .run();

  const res = await env.DB.prepare(
    `UPDATE copilot_usage_daily
     SET req_count = req_count + 1, updated_at = ?
     WHERE day = ?
       AND req_count < ?
       AND (prompt_tokens + completion_tokens) < ?
       AND est_usd < ?`,
  )
    .bind(ts, day, maxRequests, maxTokens, maxUsd)
    .run();

  const usage = await getDailyUsage(env);
  if ((res.meta?.changes ?? 0) === 1) {
    return { ok: true, usage };
  }

  let message = "今日 DeepSeek 副驾配额已达上限，明日北京时间 00:00 自动重置。";
  if (usage.req_count >= maxRequests) {
    message = `今日 DeepSeek 副驾请求已达上限（${usage.req_count}/${maxRequests} 次），明日北京时间 00:00 自动重置。`;
  } else if (usage.total_tokens >= maxTokens) {
    message = `今日 DeepSeek 副驾 Token 预算已达上限（${usage.total_tokens.toLocaleString()}/${maxTokens.toLocaleString()}），明日北京时间 00:00 自动重置。`;
  } else if (usage.est_usd >= maxUsd) {
    message = `今日 DeepSeek 副驾费用熔断已触发（$${usage.est_usd.toFixed(2)}/$${maxUsd.toFixed(2)}），明日北京时间 00:00 自动重置。`;
  }
  return { ok: false, message, usage };
}

export async function recordDailyUsage(
  db: D1Database,
  delta: {
    reqCount?: number;
    promptTokens?: number;
    cacheHitTokens?: number;
    completionTokens?: number;
    webSearches?: number;
    webFetches?: number;
    asrSeconds?: number;
    ttsChars?: number;
    estUsd?: number;
  },
): Promise<void> {
  const day = getTodayBeijingDay();
  await db
    .prepare(
      `INSERT INTO copilot_usage_daily (
        day, req_count, prompt_tokens, cache_hit_tokens, completion_tokens,
        web_search_count, web_fetch_count, asr_seconds, tts_chars, est_usd, updated_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(day) DO UPDATE SET
        req_count = req_count + excluded.req_count,
        prompt_tokens = prompt_tokens + excluded.prompt_tokens,
        cache_hit_tokens = cache_hit_tokens + excluded.cache_hit_tokens,
        completion_tokens = completion_tokens + excluded.completion_tokens,
        web_search_count = web_search_count + excluded.web_search_count,
        web_fetch_count = web_fetch_count + excluded.web_fetch_count,
        asr_seconds = asr_seconds + excluded.asr_seconds,
        tts_chars = tts_chars + excluded.tts_chars,
        est_usd = est_usd + excluded.est_usd,
        updated_at = excluded.updated_at`,
    )
    .bind(
      day,
      delta.reqCount ?? 0,
      delta.promptTokens ?? 0,
      delta.cacheHitTokens ?? 0,
      delta.completionTokens ?? 0,
      delta.webSearches ?? 0,
      delta.webFetches ?? 0,
      delta.asrSeconds ?? 0,
      delta.ttsChars ?? 0,
      delta.estUsd ?? 0,
      now(),
    )
    .run();
}
