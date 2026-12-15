import { Hono } from "hono";
import { z } from "zod";
import { constantTimeEqual } from "../middleware/auth";
import type { Env } from "../types";
import { now } from "../types";
import { body, fail, isAllowedStrategyPath, specSchema } from "../validation";
import {
  buildSetCookieHeader,
  checkAuthRateLimit,
  clearAuthFailures,
  createSessionToken,
  estimateDeepSeekCostUsd,
  getAuthMode,
  getDailyUsage,
  getPassphrase,
  isAuthorizedRequest,
  recordAuthFailure,
  recordDailyUsage,
  reserveDailyRequest,
  revokeAllSessions,
  verifyMutatingOrigin,
  verifyProposalToken,
} from "../services/copilotAuth";
import {
  ALLOWED_DEEPSEEK_MODELS,
  DeepSeekApiError,
  deepseekAsrTranscribe,
  deepseekTtsSynthesize,
  resolveModel,
  streamDeepSeekTurn,
  type DeepSeekMessage,
} from "../services/deepseek";
import {
  COPILOT_SYSTEM_PROMPT,
  COPILOT_TOOL_SPECS,
  executeCopilotTool,
  extractUserUrls,
  isSealedOrVault,
  sweepAxisSchema,
  verifyResponseNumbers,
  type RealAccountSnapshotInput,
  type ToolExecContext,
} from "../services/copilotTools";
import { detail, insertJob, requireJob } from "../services/db";
import { GitHub } from "../services/github";
import { getBeijingTimeParts } from "../services/marketToday";

export const copilotRoutes = new Hono<Env>();

const MAX_TOOL_ROUNDS = 4;
const MAX_TOOL_CALLS_PER_ROUND = 4;
const MAX_HISTORY_TURNS = 10;
const MAX_ASR_BYTES = 8 * 1024 * 1024;
const MAX_TTS_CHARS = 4000;
const CHAT_WALL_TIMEOUT_MS = 150_000;

/** Only trust Cloudflare-injected CF-Connecting-IP (no spoofable X-Forwarded-For fallback, R1-4). */
function getClientIp(c: { req: { header: (k: string) => string | undefined } }): string {
  return (c.req.header("CF-Connecting-IP") || "").trim() || "unknown";
}

async function ensureMutatingAuth(c: any) {
  if (!(await verifyMutatingOrigin(c))) {
    fail(401, "INVALID_ORIGIN", "Same-origin request required");
  }
  const auth = await isAuthorizedRequest(c);
  if (!auth.ok) {
    fail(auth.status as 401 | 503, auth.code || "UNAUTHORIZED", auth.message || "Unauthorized");
  }
}

copilotRoutes.get("/status", async (c) => {
  const auth = await isAuthorizedRequest(c);
  const configured = Boolean((c.env.DEEPSEEK_API_KEY || "").trim());
  const defaultModel = resolveModel(undefined, c.env);
  let quota = null;
  try {
    quota = await getDailyUsage(c.env);
  } catch {
    quota = null;
  }
  return c.json({
    configured,
    authenticated: auth.ok,
    auth_mode: auth.mode,
    auth_hint: auth.ok ? null : auth.message || null,
    default_model: defaultModel,
    models: [...ALLOWED_DEEPSEEK_MODELS],
    capabilities: {
      web_search: true,
      asr: true,
      tts: true,
      task_proposal: true,
    },
    quota,
  });
});

copilotRoutes.post("/auth", async (c) => {
  if (!(await verifyMutatingOrigin(c))) {
    fail(401, "INVALID_ORIGIN", "Same-origin request required");
  }
  const mode = getAuthMode(c.env);
  if (mode === "unconfigured") {
    fail(
      503,
      "COPILOT_AUTH_NOT_CONFIGURED",
      "未配置 COPILOT_PASSPHRASE，请先在 Cloudflare Worker Secrets 中设置口令。",
    );
  }
  if (mode === "anonymous" || mode === "access") {
    return c.json({ ok: true, mode });
  }
  const clientIp = getClientIp(c);
  const rate = await checkAuthRateLimit(c.env.DB, clientIp);
  if (!rate.allowed) {
    return c.json(
      {
        error: {
          code: "AUTH_RATE_LIMITED",
          message: `口令连续错误过多，请约 ${Math.ceil((rate.retryAfterSec ?? 60) / 60)} 分钟后再试`,
        },
      },
      429,
    );
  }
  const input = await body(
    c,
    z.object({ passphrase: z.string().min(1).max(200) }),
  );
  const expected = getPassphrase(c.env);
  const matched = await constantTimeEqual(input.passphrase.trim(), expected);
  if (!matched) {
    const res = await recordAuthFailure(c.env.DB, clientIp);
    const left = Math.max(0, 5 - res.failCount);
    return c.json(
      {
        error: {
          code: "INVALID_PASSPHRASE",
          message:
            left > 0
              ? `口令错误（剩余 ${left} 次尝试机会）`
              : "口令连续错误 5 次，已临时锁定 15 分钟",
        },
      },
      401,
    );
  }
  await clearAuthFailures(c.env.DB, clientIp);
  const token = await createSessionToken(c.env);
  c.header("Set-Cookie", buildSetCookieHeader(token, c.req.url));
  return c.json({ ok: true, authenticated: true });
});

copilotRoutes.delete("/auth", async (c) => {
  if (!(await verifyMutatingOrigin(c))) {
    fail(401, "INVALID_ORIGIN", "Same-origin request required");
  }
  // Server-side revocation: bump session_version so copied cookies immediately become invalid (R1-2)
  await revokeAllSessions(c.env.DB);
  c.header("Set-Cookie", buildSetCookieHeader("", c.req.url, 0));
  return c.json({ ok: true, authenticated: false });
});

// Gracefully truncate long history strings instead of rejecting with 400 (R3-1)
const historyItemSchema = z.object({
  role: z.enum(["user", "assistant"]),
  content: z.string().transform((s) => (s.length > 12000 ? s.slice(0, 12000) : s)),
  reasoning_content: z
    .string()
    .transform((s) => (s.length > 16000 ? s.slice(0, 16000) : s))
    .optional(),
});

const chatReqSchema = z.object({
  message: z.string().trim().min(1).max(4000),
  history: z.array(historyItemSchema).max(20).optional().default([]),
  model: z.string().optional(),
  thinking: z.boolean().optional().default(true),
  web_search: z.boolean().optional().default(true),
  page_context: z
    .object({
      view: z.enum(["jobs", "detail", "compare", "paper", "today"]).optional(),
      portfolio_id: z.string().max(128).optional().nullable(),
      job_id: z.string().max(128).optional().nullable(),
      compare_ids: z.array(z.string().max(128)).max(4).optional(),
    })
    .optional(),
  real_snapshot: z
    .object({
      portfolio_id: z.string().max(128).optional(),
      cash: z.number().nonnegative().max(1e12).optional(),
      weight_mode: z.string().max(32).optional(),
      min_trade_yuan: z.number().nonnegative().max(1e8).optional(),
      cash_reserve_pct: z.number().min(0).max(100).optional(),
      holdings: z
        .array(
          z.object({
            code: z.string().max(32),
            name: z.string().max(64).optional(),
            shares: z.number().nonnegative().max(1e11),
            manual_price: z.number().nonnegative().max(1e7).optional(),
          }),
        )
        .max(60)
        .optional(),
    })
    .nullable()
    .optional(),
});

function formatSse(event: string, data: unknown): Uint8Array {
  return new TextEncoder().encode(
    `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`,
  );
}

copilotRoutes.post("/chat", async (c) => {
  await ensureMutatingAuth(c);
  if (!(c.env.DEEPSEEK_API_KEY || "").trim()) {
    fail(
      503,
      "DEEPSEEK_KEY_MISSING",
      "尚未配置 DEEPSEEK_API_KEY，请在 Cloudflare Worker Secrets 中设置后即可使用。",
    );
  }
  const input = await body(c, chatReqSchema);

  // Atomically reserve 1 daily request slot BEFORE calling DeepSeek (fixes R2-2 concurrency/abort bypass)
  const reservation = await reserveDailyRequest(c.env);
  if (!reservation.ok) {
    return c.json(
      { error: { code: "QUOTA_EXCEEDED", message: reservation.message } },
      429,
    );
  }

  const model = resolveModel(input.model, c.env);
  const thinking = input.thinking !== false;
  const webSearchEnabled = input.web_search !== false;
  const requestId = `cp_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;

  const bj = getBeijingTimeParts(new Date());
  const ctxSummary = {
    beijing_time: `${bj.date} ${bj.hhmm} UTC+8`,
    view: input.page_context?.view || "today",
    active_portfolio_id: input.page_context?.portfolio_id || null,
    active_job_id: input.page_context?.job_id || null,
    compare_ids: input.page_context?.compare_ids || [],
    web_search_enabled: webSearchEnabled,
    real_snapshot_attached: Boolean(input.real_snapshot?.holdings?.length || (input.real_snapshot?.cash ?? 0) > 0),
  };

  // Byte-stable system prompt first (Context Cache friendly!)
  const messages: DeepSeekMessage[] = [
    { role: "system", content: COPILOT_SYSTEM_PROMPT },
  ];
  const recentHistory = (input.history || []).slice(-MAX_HISTORY_TURNS);
  for (const h of recentHistory) {
    if (h.role === "assistant") {
      messages.push({
        role: "assistant",
        content: h.content,
        ...(thinking ? { reasoning_content: h.reasoning_content ?? "" } : {}),
      });
    } else {
      messages.push({ role: "user", content: h.content });
    }
  }
  messages.push({
    role: "user",
    content: `[当前终端上下文 ${JSON.stringify(ctxSummary)}]\n\n${input.message}`,
  });

  const abortCtrl = new AbortController();
  const reqSignal = c.req.raw.signal;
  if (reqSignal) {
    if (reqSignal.aborted) abortCtrl.abort();
    else reqSignal.addEventListener("abort", () => abortCtrl.abort(), { once: true });
  }
  const wallTimer = setTimeout(() => {
    abortCtrl.abort(new Error("CHAT_WALL_TIMEOUT"));
  }, CHAT_WALL_TIMEOUT_MS);

  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      const send = (event: string, data: unknown) => {
        try {
          controller.enqueue(formatSse(event, data));
        } catch {
          // stream closed by client
        }
      };

      const heartbeat = setInterval(() => {
        try {
          controller.enqueue(new TextEncoder().encode(": ping\n\n"));
        } catch {
          // ignore
        }
      }, 10_000);

      const toolCtx: ToolExecContext = {
        env: c.env,
        webSearchEnabled,
        userMessage: input.message,
        realSnapshot: (input.real_snapshot as RealAccountSnapshotInput | null) ?? null,
        signal: abortCtrl.signal,
        evidenceCounter: 0,
        evidences: [],
        proposals: [],
        numericPool: [],
        hasInternalEvidence: false,
        allowedFetchUrls: new Set<string>(extractUserUrls(input.message)),
        webSearches: 0,
        webFetches: 0,
      };

      let totalPromptTokens = 0;
      let totalCacheHitTokens = 0;
      let totalCompletionTokens = 0;
      let totalReasoningTokens = 0;
      let finalContent = "";
      let finalFinishReason = "stop";
      let usageRecorded = false;

      const persistPartialUsage = async () => {
        if (usageRecorded) return;
        usageRecorded = true;
        const estUsd = estimateDeepSeekCostUsd({
          model,
          promptTokens: totalPromptTokens,
          cacheHitTokens: totalCacheHitTokens,
          completionTokens: totalCompletionTokens,
          webSearches: toolCtx.webSearches,
          webFetches: toolCtx.webFetches,
        });
        if (
          totalPromptTokens > 0 ||
          totalCompletionTokens > 0 ||
          toolCtx.webSearches > 0 ||
          toolCtx.webFetches > 0
        ) {
          await recordDailyUsage(c.env.DB, {
            reqCount: 0, // already reserved atomically upfront
            promptTokens: totalPromptTokens,
            cacheHitTokens: totalCacheHitTokens,
            completionTokens: totalCompletionTokens,
            webSearches: toolCtx.webSearches,
            webFetches: toolCtx.webFetches,
            estUsd,
          }).catch(() => undefined);
        }
        return estUsd;
      };

      try {
        send("meta", {
          request_id: requestId,
          model,
          thinking,
          web_search: webSearchEnabled,
          context: ctxSummary,
        });

        for (let round = 0; round <= MAX_TOOL_ROUNDS; round++) {
          if (abortCtrl.signal.aborted) {
            finalFinishReason = "aborted";
            break;
          }
          const isFinalSynthesisRound = round === MAX_TOOL_ROUNDS;
          send("status", {
            stage: round === 0 ? "thinking" : "synthesizing",
            round: round + 1,
            label:
              round === 0
                ? thinking
                  ? `DeepSeek ${model === "deepseek-v4-pro" ? "V4-Pro" : "Flash"} 深度思考中...`
                  : `DeepSeek ${model === "deepseek-v4-pro" ? "V4-Pro" : "Flash"} 分析中...`
                : "正在综合数据证据生成结论...",
          });

          const turn = await streamDeepSeekTurn({
            env: c.env,
            model,
            messages,
            // Omit tools on final round to force a clean text synthesis (R3-2)
            tools: isFinalSynthesisRound ? undefined : COPILOT_TOOL_SPECS,
            thinking,
            maxTokens: 4096,
            signal: abortCtrl.signal,
            onReasoningDelta: (text) => send("reasoning", { text }),
            onContentDelta: (text) => {
              finalContent += text;
              send("delta", { text });
            },
          });

          totalPromptTokens += turn.usage.prompt_tokens;
          totalCacheHitTokens += turn.usage.prompt_cache_hit_tokens;
          totalCompletionTokens += turn.usage.completion_tokens;
          totalReasoningTokens += turn.usage.reasoning_tokens;
          finalFinishReason = turn.finish_reason;

          if (isFinalSynthesisRound || turn.tool_calls.length === 0) {
            messages.push({
              role: "assistant",
              content: turn.content || "",
              ...(thinking ? { reasoning_content: turn.reasoning_content } : {}),
            });
            break;
          }

          messages.push({
            role: "assistant",
            content: turn.content || "",
            ...(thinking ? { reasoning_content: turn.reasoning_content } : {}),
            tool_calls: turn.tool_calls,
          });

          // Enforce MAX_TOOL_CALLS_PER_ROUND cap while answering every tool_call_id cleanly (R2-3)
          for (let i = 0; i < turn.tool_calls.length; i++) {
            const tc = turn.tool_calls[i];
            if (abortCtrl.signal.aborted) break;
            if (i >= MAX_TOOL_CALLS_PER_ROUND) {
              messages.push({
                role: "tool",
                tool_call_id: tc.id,
                content: JSON.stringify({
                  skipped: true,
                  reason: `单轮工具调用已达上限（${MAX_TOOL_CALLS_PER_ROUND} 个），请先基于已有证据综合分析。`,
                }),
              });
              continue;
            }
            send("status", {
              stage: "tool",
              tool: tc.function.name,
              label: toolStatusLabel(tc.function.name),
            });
            try {
              const res = await executeCopilotTool(
                tc.function.name,
                tc.function.arguments,
                toolCtx,
              );
              send("evidence", res.evidence);
              if (res.proposal) {
                send("action_proposal", res.proposal);
              }
              messages.push({
                role: "tool",
                tool_call_id: tc.id,
                content: res.toolContent,
              });
            } catch (toolErr) {
              const msg =
                toolErr instanceof Error ? toolErr.message : "工具执行失败";
              messages.push({
                role: "tool",
                tool_call_id: tc.id,
                content: JSON.stringify({ error: msg }),
              });
            }
          }
        }

        if (!finalContent.trim() && finalFinishReason !== "aborted") {
          const fallbackText = "已完成数据检索，但模型未生成正文结论，请尝试简化问题或重新提问。";
          finalContent = fallbackText;
          send("delta", { text: fallbackText });
        }

        const verify = verifyResponseNumbers(
          finalContent,
          toolCtx.numericPool,
          toolCtx.hasInternalEvidence,
        );
        send("verify", verify);

        const estUsd = (await persistPartialUsage()) ?? 0;
        const updatedQuota = await getDailyUsage(c.env).catch(() => null);

        send("usage", {
          model,
          prompt_tokens: totalPromptTokens,
          cache_hit_tokens: totalCacheHitTokens,
          completion_tokens: totalCompletionTokens,
          reasoning_tokens: totalReasoningTokens,
          web_searches: toolCtx.webSearches,
          web_fetches: toolCtx.webFetches,
          est_usd: estUsd,
          est_cny: Number((estUsd * 7.25).toFixed(4)),
          quota: updatedQuota,
        });
        send("done", { finish_reason: finalFinishReason });
      } catch (err) {
        await persistPartialUsage();
        if (abortCtrl.signal.aborted) {
          const reason = (abortCtrl.signal as any).reason;
          if (reason instanceof Error && reason.message === "CHAT_WALL_TIMEOUT") {
            send("error", {
              code: "UPSTREAM_TIMEOUT",
              message: "本轮分析总耗时超过 150 秒已自动中止，建议缩小问题范围或切换 Flash 模型。",
            });
          } else {
            send("done", { finish_reason: "aborted" });
          }
        } else if (err instanceof DeepSeekApiError) {
          send("error", { code: err.code, message: err.message, status: err.status });
        } else {
          console.error("Copilot chat unhandled error", err);
          send("error", {
            code: "COPILOT_INTERNAL_ERROR",
            message: "DeepSeek 请求处理异常，请稍后重试",
          });
        }
      } finally {
        clearInterval(heartbeat);
        clearTimeout(wallTimer);
        await persistPartialUsage();
        try {
          controller.close();
        } catch {
          // ignore
        }
      }
    },
    cancel() {
      abortCtrl.abort();
    },
  });

  return new Response(stream, {
    status: 200,
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-store, no-cache, no-transform",
      "X-Accel-Buffering": "no",
    },
  });
});

// Server-verified Mac mini dispatch endpoint for signed Copilot proposals (fixes R4-1 client tampering)
const dispatchSchema = z.object({
  proposal_id: z.string().min(1).max(64),
  proposal_token: z.string().min(10).max(256),
  kind: z.enum(["job", "sweep"]),
  payload: z.record(z.string(), z.unknown()),
});

copilotRoutes.post("/dispatch", async (c) => {
  await ensureMutatingAuth(c);
  const input = await body(c, dispatchSchema);

  const validSig = await verifyProposalToken(
    c.env,
    input.proposal_id,
    input.kind,
    input.payload,
    input.proposal_token,
  );
  if (!validSig) {
    fail(401, "INVALID_PROPOSAL_TOKEN", "提案签名无效或已过期（30 分钟），请让副驾重新生成提案卡片。");
  }

  const p = input.payload as Record<string, any>;
  const strategy = String(p.strategy || "").trim();
  const startDate = String(p.start_date || "").trim();
  const endDate = String(p.end_date || "").trim();

  if (!isAllowedStrategyPath(strategy)) {
    fail(400, "INVALID_STRATEGY", "提案策略路径不合法");
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(startDate) || !/^\d{4}-\d{2}-\d{2}$/.test(endDate) || startDate > endDate) {
    fail(400, "INVALID_DATE", "提案日期区间不合法");
  }
  if (endDate >= "2026-01-01" || isSealedOrVault(strategy, endDate)) {
    fail(400, "VAULT_SEALED", "2026 封存盲测箱严禁通过副驾派发（end_date 必须 <= 2025-12-31）");
  }

  if (input.kind === "job") {
    const jobId = `${now().slice(0, 10)}_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}_cp`;
    const parsed = specSchema.safeParse({
      ...p,
      job_id: jobId,
      author: String(p.author || "User").slice(0, 100),
    });
    if (!parsed.success) {
      fail(400, "INVALID_SPEC", "回测任务参数校验失败");
    }
    if (await requireJob(c.env.DB, jobId)) {
      fail(409, "JOB_EXISTS", "Job already exists");
    }
    const sha = await new GitHub(c.env).createJob(parsed.data);
    try {
      await insertJob(c.env.DB, parsed.data, "gui", sha).run();
    } catch {
      fail(503, "JOB_MIRROR_PENDING", "Task committed to GitHub; D1 mirror pending.");
    }
    const created = await detail(c.env.DB, jobId);
    return c.json(
      {
        kind: "job",
        job: created?.job ?? { job_id: jobId },
        github_commit_sha: sha,
      },
      201,
    );
  }

  // kind === "sweep"
  const parsedX = sweepAxisSchema.safeParse(p.axis_x);
  if (!parsedX.success) fail(400, "INVALID_SWEEP", "axis_x 参数轴校验失败");
  let parsedYData: z.infer<typeof sweepAxisSchema> | undefined;
  if (p.axis_y != null) {
    const parsedY = sweepAxisSchema.safeParse(p.axis_y);
    if (!parsedY.success) fail(400, "INVALID_SWEEP", "axis_y 参数轴校验失败");
    if (parsedY.data.key === parsedX.data.key) {
      fail(400, "INVALID_SWEEP", "axis_x 与 axis_y 参数键名不能重复");
    }
    parsedYData = parsedY.data;
  }
  const yVals = parsedYData ? parsedYData.values : [null];
  const totalPoints = parsedX.data.values.length * yVals.length;
  if (totalPoints < 2 || totalPoints > 25) {
    fail(400, "INVALID_SWEEP", `参数扫描点数必须在 2..25 之间（当前 ${totalPoints}）`);
  }

  const datePart = now().slice(0, 10);
  const randHex = crypto.randomUUID().replace(/-/g, "").slice(0, 8);
  const sweepId = `swp_${datePart.replace(/-/g, "")}_${randHex}`;
  const cleanName = String(
    p.sweep_name || parsedX.data.key + (parsedYData ? `x${parsedYData.key}` : ""),
  )
    .replace(/[\[\]\r\n]/g, "")
    .slice(0, 60);
  const baseParams =
    p.base_params && typeof p.base_params === "object" && !Array.isArray(p.base_params)
      ? (p.base_params as Record<string, unknown>)
      : {};
  const userNotes = String(p.notes || "").trim().slice(0, 1000);

  const specs: z.infer<typeof specSchema>[] = [];
  let seq = 0;
  for (const yVal of yVals) {
    for (const xVal of parsedX.data.values) {
      const jobId = `${datePart}_${randHex}_s${String(seq).padStart(2, "0")}`;
      seq += 1;
      const paramsOverride: Record<string, unknown> = {
        ...baseParams,
        [parsedX.data.key]: xVal,
        ...(parsedYData ? { [parsedYData.key]: yVal } : {}),
      };
      const tag = `[SWEEP:${sweepId} x=${parsedX.data.key}:${JSON.stringify(xVal)}${
        parsedYData ? ` y=${parsedYData.key}:${JSON.stringify(yVal)}` : ""
      } name=${cleanName}]`;
      const parsed = specSchema.safeParse({
        job_id: jobId,
        author: String(p.author || "User").slice(0, 100),
        strategy,
        start_date: startDate,
        end_date: endDate,
        initial_cash: Number(p.initial_cash) || 250000,
        benchmark: String(p.benchmark || "000300.XSHG"),
        price_mode: p.price_mode || "open",
        params_override: paramsOverride,
        reconcile_against: null,
        notes: userNotes ? `${tag} ${userNotes}` : tag,
      });
      if (!parsed.success) fail(400, "INVALID_SPEC", "Sweep item spec validation failed");
      specs.push(parsed.data);
    }
  }

  const sha = await new GitHub(c.env).createJobsBatch(
    specs,
    `[tools] Copilot参数扫描 ${sweepId} (${specs.length}项)`,
  );
  try {
    await c.env.DB.batch(specs.map((s) => insertJob(c.env.DB, s, "gui", sha)));
  } catch {
    fail(503, "JOB_MIRROR_PENDING", "Sweep committed to GitHub; D1 mirror pending.");
  }
  return c.json(
    {
      kind: "sweep",
      sweep_id: sweepId,
      count: specs.length,
      github_commit_sha: sha,
      job_ids: specs.map((s) => s.job_id),
    },
    201,
  );
});

// DeepSeek Official Speech-to-Text (ASR)
copilotRoutes.post("/asr", async (c) => {
  await ensureMutatingAuth(c);
  if (!(c.env.DEEPSEEK_API_KEY || "").trim()) {
    fail(503, "DEEPSEEK_KEY_MISSING", "尚未配置 DEEPSEEK_API_KEY");
  }
  let form: FormData;
  try {
    form = await c.req.formData();
  } catch {
    fail(400, "INVALID_FORM", "请以 multipart/form-data 上传 WAV 或 Ogg Opus 音频");
  }
  const file = form.get("file");
  if (!file || typeof file === "string") {
    fail(400, "MISSING_AUDIO", "缺少音频文件字段 file");
  }
  const blob = file as File;
  if (blob.size <= 0) {
    fail(400, "EMPTY_AUDIO", "录音内容为空");
  }
  if (blob.size > MAX_ASR_BYTES) {
    fail(413, "AUDIO_TOO_LARGE", "音频文件不能超过 8 MiB（约 120 秒）");
  }

  // Atomically reserve 1 daily request slot (fixes R2-1 ASR quota bypass)
  const reservation = await reserveDailyRequest(c.env);
  if (!reservation.ok) {
    return c.json(
      { error: { code: "QUOTA_EXCEEDED", message: reservation.message } },
      429,
    );
  }

  try {
    const result = await deepseekAsrTranscribe({
      env: c.env,
      file: blob,
      filename: blob.name || "voice.wav",
      signal: c.req.raw.signal,
    });
    const secs = Math.max(1, Math.ceil(result.duration_ms / 1000));
    const estUsd = estimateDeepSeekCostUsd({ model: "deepseek-v4-pro", asrSeconds: secs });
    await recordDailyUsage(c.env.DB, {
      reqCount: 0,
      asrSeconds: secs,
      estUsd,
    }).catch(() => undefined);
    return c.json(result);
  } catch (err) {
    if (err instanceof DeepSeekApiError) {
      return c.json(
        { error: { code: err.code, message: err.message } },
        err.status >= 400 && err.status < 600 ? (err.status as any) : 502,
      );
    }
    fail(502, "ASR_FAILED", "DeepSeek 语音识别失败");
  }
});

// DeepSeek Official Text-to-Speech (TTS)
copilotRoutes.post("/tts", async (c) => {
  await ensureMutatingAuth(c);
  if (!(c.env.DEEPSEEK_API_KEY || "").trim()) {
    fail(503, "DEEPSEEK_KEY_MISSING", "尚未配置 DEEPSEEK_API_KEY");
  }
  const input = await body(
    c,
    z.object({
      text: z.string().trim().min(1).max(MAX_TTS_CHARS),
      voice_id: z.enum(["stella", "tide"]).optional().default("stella"),
      format: z.enum(["wav", "pcm"]).optional().default("wav"),
    }),
  );

  // Atomically reserve 1 daily request slot (fixes R2-1 TTS quota bypass)
  const reservation = await reserveDailyRequest(c.env);
  if (!reservation.ok) {
    return c.json(
      { error: { code: "QUOTA_EXCEEDED", message: reservation.message } },
      429,
    );
  }

  try {
    const upstream = await deepseekTtsSynthesize({
      env: c.env,
      text: input.text,
      voiceId: input.voice_id,
      format: input.format,
      signal: c.req.raw.signal,
    });
    const estUsd = estimateDeepSeekCostUsd({
      model: "deepseek-v4-pro",
      ttsChars: input.text.length,
    });
    await recordDailyUsage(c.env.DB, {
      reqCount: 0,
      ttsChars: input.text.length,
      estUsd,
    }).catch(() => undefined);

    const fallbackCtype = input.format === "pcm" ? "audio/pcm" : "audio/wav";
    return new Response(upstream.body, {
      status: 200,
      headers: {
        "Content-Type": upstream.headers.get("Content-Type") || fallbackCtype,
        "Cache-Control": "no-store, no-cache, no-transform",
        "X-Accel-Buffering": "no",
      },
    });
  } catch (err) {
    if (err instanceof DeepSeekApiError) {
      return c.json(
        { error: { code: err.code, message: err.message } },
        err.status >= 400 && err.status < 600 ? (err.status as any) : 502,
      );
    }
    fail(502, "TTS_FAILED", "DeepSeek 语音合成失败");
  }
});

function toolStatusLabel(name: string): string {
  switch (name) {
    case "get_today_market_summary":
      return "正在读取今日实时行情与持仓贡献...";
    case "get_paper_portfolio":
      return "正在读取模拟盘持仓与市场雷达...";
    case "list_backtests":
      return "正在检索历史回测记录...";
    case "get_backtest_detail":
      return "正在分析回测绩效与最大回撤区间...";
    case "compare_backtests":
      return "正在对比多方案风险收益指标...";
    case "reconcile_real_account":
      return "正在计算本机实盘对账偏离...";
    case "get_project_knowledge":
      return "正在查阅 V1.2.1 策略规则与研究结论...";
    case "web_search":
      return "正在调用 DeepSeek 官方联网搜索...";
    case "fetch_url":
      return "正在通过 DeepSeek 阅读网页全文...";
    case "propose_backtest_task":
      return "正在生成 Mac mini 待确认派发提案...";
    default:
      return `正在执行 ${name}...`;
  }
}
