import type { Bindings } from "../types";

export const ALLOWED_DEEPSEEK_MODELS = [
  "deepseek-v4-pro",
  "deepseek-flash",
] as const;

export type DeepSeekModelId = (typeof ALLOWED_DEEPSEEK_MODELS)[number];

export interface DeepSeekToolSpec {
  type: "function";
  function: {
    name: string;
    description: string;
    parameters: Record<string, unknown>;
  };
}

export interface DeepSeekToolCall {
  id: string;
  type: "function";
  function: {
    name: string;
    arguments: string;
  };
}

export type DeepSeekMessage =
  | { role: "system"; content: string }
  | { role: "user"; content: string }
  | {
      role: "assistant";
      content: string | null;
      reasoning_content?: string;
      tool_calls?: DeepSeekToolCall[];
    }
  | {
      role: "tool";
      tool_call_id: string;
      content: string;
    };

export interface DeepSeekUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  prompt_cache_hit_tokens: number;
  prompt_cache_miss_tokens: number;
  reasoning_tokens: number;
}

export interface DeepSeekTurnResult {
  content: string;
  reasoning_content: string;
  tool_calls: DeepSeekToolCall[];
  finish_reason: string;
  usage: DeepSeekUsage;
}

export function getDeepSeekBaseUrl(env: Bindings): string {
  return (env.DEEPSEEK_BASE_URL || "https://api.deepseek.com").replace(/\/+$/, "");
}

export function resolveModel(
  requested: string | undefined,
  env: Bindings,
): DeepSeekModelId {
  const fallback =
    env.COPILOT_DEFAULT_MODEL === "deepseek-flash"
      ? "deepseek-flash"
      : "deepseek-v4-pro";
  if (requested === "deepseek-v4-pro" || requested === "deepseek-flash") {
    return requested;
  }
  return fallback;
}

/** Combine caller AbortSignal with a hard wall-clock timeout (fixes R2-3 hanging upstream fetch). */
function withTimeoutSignal(
  callerSignal: AbortSignal | undefined,
  timeoutMs: number,
): { signal: AbortSignal; cleanup: () => void; didTimeout: () => boolean } {
  const ctrl = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    ctrl.abort(new Error("UPSTREAM_TIMEOUT"));
  }, timeoutMs);

  const onCallerAbort = () => ctrl.abort(callerSignal?.reason);
  if (callerSignal) {
    if (callerSignal.aborted) {
      clearTimeout(timer);
      ctrl.abort(callerSignal.reason);
    } else {
      callerSignal.addEventListener("abort", onCallerAbort, { once: true });
    }
  }

  return {
    signal: ctrl.signal,
    didTimeout: () => timedOut,
    cleanup: () => {
      clearTimeout(timer);
      callerSignal?.removeEventListener("abort", onCallerAbort);
    },
  };
}

/** Strict public URL check blocking localhost, IP literals, private domains, userinfo, and non-80/443 ports (R5-2). */
export function validatePublicFetchUrl(raw: string): { ok: true; url: string } | { ok: false; error: string } {
  const trimmed = String(raw || "").trim();
  if (!trimmed || trimmed.length > 8192) {
    return { ok: false, error: "链接为空或超过长度上限" };
  }
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return { ok: false, error: "非法 URL 格式" };
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return { ok: false, error: "仅允许 http/https 公网链接" };
  }
  if (parsed.username || parsed.password) {
    return { ok: false, error: "禁止包含认证信息的链接" };
  }
  if (parsed.port && parsed.port !== "80" && parsed.port !== "443") {
    return { ok: false, error: "仅允许 80/443 标准端口" };
  }
  const host = parsed.hostname.toLowerCase().replace(/\.$/, "");
  if (
    !host ||
    host === "localhost" ||
    host.endsWith(".localhost") ||
    host.endsWith(".local") ||
    host.endsWith(".internal") ||
    host.endsWith(".lan") ||
    host.endsWith(".home") ||
    !host.includes(".")
  ) {
    return { ok: false, error: "禁止抓取本机或内网域名" };
  }
  // Reject IPv4 and IPv6 literals outright
  if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(host) || host.includes(":") || /^\[.*\]$/.test(host)) {
    return { ok: false, error: "禁止抓取 IP 字面量地址" };
  }
  return { ok: true, url: parsed.toString() };
}

function safeUpstreamErrorMessage(status: number, opLabel: string): string {
  if (status === 401) return `${opLabel}失败：DeepSeek API Key 无效或已失效`;
  if (status === 402) return `${opLabel}失败：DeepSeek 账户余额不足`;
  if (status === 429) return `${opLabel}失败：DeepSeek 请求过于频繁，请稍后重试`;
  if (status === 400) return `${opLabel}失败：请求参数不被上游接受`;
  if (status === 503 || status === 504) return `${opLabel}失败：DeepSeek 服务繁忙或超时，请稍后重试`;
  return `${opLabel}失败（上游状态 ${status}），请稍后重试`;
}

export async function streamDeepSeekTurn(params: {
  env: Bindings;
  model: DeepSeekModelId;
  messages: DeepSeekMessage[];
  tools?: DeepSeekToolSpec[];
  thinking: boolean;
  maxTokens?: number;
  timeoutMs?: number;
  signal?: AbortSignal;
  onReasoningDelta?: (text: string) => void;
  onContentDelta?: (text: string) => void;
}): Promise<DeepSeekTurnResult> {
  const apiKey = (params.env.DEEPSEEK_API_KEY || "").trim();
  if (!apiKey) {
    throw new DeepSeekApiError(503, "DEEPSEEK_KEY_MISSING", "未配置 DEEPSEEK_API_KEY");
  }

  const baseUrl = getDeepSeekBaseUrl(params.env);
  const payload: Record<string, unknown> = {
    model: params.model,
    messages: params.messages,
    stream: true,
    stream_options: { include_usage: true },
    max_tokens: params.maxTokens ?? 4096,
    thinking: { type: params.thinking ? "enabled" : "disabled" },
  };
  if (params.tools && params.tools.length > 0) {
    payload.tools = params.tools;
  }
  if (params.thinking) {
    payload.reasoning_effort = "high";
  } else {
    payload.temperature = 0.2;
  }

  const guard = withTimeoutSignal(params.signal, params.timeoutMs ?? 90_000);
  let resp: Response;
  try {
    resp = await fetch(`${baseUrl}/chat/completions`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal: guard.signal,
    });
  } catch (err) {
    guard.cleanup();
    if (guard.didTimeout()) {
      throw new DeepSeekApiError(504, "UPSTREAM_TIMEOUT", "DeepSeek 响应超时，请稍后重试或切换 Flash 模型");
    }
    throw err;
  }

  if (!resp.ok) {
    const errText = await resp.text().catch(() => "");
    guard.cleanup();
    console.error("DeepSeek chat error", resp.status, errText.slice(0, 300));
    throw new DeepSeekApiError(
      resp.status,
      mapDeepSeekErrorCode(resp.status),
      safeUpstreamErrorMessage(resp.status, "DeepSeek 对话"),
    );
  }

  if (!resp.body) {
    guard.cleanup();
    throw new DeepSeekApiError(502, "EMPTY_STREAM", "DeepSeek 返回空响应流");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let content = "";
  let reasoning = "";
  let finishReason = "stop";
  const toolMap = new Map<
    number,
    { id: string; name: string; arguments: string }
  >();
  const usage: DeepSeekUsage = {
    prompt_tokens: 0,
    completion_tokens: 0,
    total_tokens: 0,
    prompt_cache_hit_tokens: 0,
    prompt_cache_miss_tokens: 0,
    reasoning_tokens: 0,
  };

  const processLine = (rawLine: string) => {
    const line = rawLine.trim();
    if (!line || line.startsWith(":")) return;
    if (!line.startsWith("data:")) return;
    const dataStr = line.slice(5).trim();
    if (!dataStr || dataStr === "[DONE]") return;

    let chunk: any;
    try {
      chunk = JSON.parse(dataStr);
    } catch {
      return;
    }

    if (chunk?.usage) {
      usage.prompt_tokens = Number(chunk.usage.prompt_tokens ?? usage.prompt_tokens);
      usage.completion_tokens = Number(
        chunk.usage.completion_tokens ?? usage.completion_tokens,
      );
      usage.total_tokens = Number(
        chunk.usage.total_tokens ?? usage.prompt_tokens + usage.completion_tokens,
      );
      usage.prompt_cache_hit_tokens = Number(
        chunk.usage.prompt_cache_hit_tokens ??
          chunk.usage.prompt_tokens_details?.cached_tokens ??
          usage.prompt_cache_hit_tokens,
      );
      usage.prompt_cache_miss_tokens = Number(
        chunk.usage.prompt_cache_miss_tokens ??
          Math.max(0, usage.prompt_tokens - usage.prompt_cache_hit_tokens),
      );
      usage.reasoning_tokens = Number(
        chunk.usage.completion_tokens_details?.reasoning_tokens ??
          usage.reasoning_tokens,
      );
    }

    const choice = chunk?.choices?.[0];
    if (!choice) return;
    if (choice.finish_reason) {
      finishReason = String(choice.finish_reason);
    }

    const delta = choice.delta;
    if (!delta) return;

    if (typeof delta.reasoning_content === "string" && delta.reasoning_content) {
      reasoning += delta.reasoning_content;
      params.onReasoningDelta?.(delta.reasoning_content);
    }
    if (typeof delta.content === "string" && delta.content) {
      content += delta.content;
      params.onContentDelta?.(delta.content);
    }

    if (Array.isArray(delta.tool_calls)) {
      for (const tc of delta.tool_calls) {
        const idx = typeof tc.index === "number" ? tc.index : 0;
        const cur = toolMap.get(idx) ?? {
          id: `call_${idx}_${Date.now()}`,
          name: "",
          arguments: "",
        };
        if (typeof tc.id === "string" && tc.id) cur.id = tc.id;
        if (typeof tc.function?.name === "string" && tc.function.name) {
          cur.name += tc.function.name;
        }
        if (typeof tc.function?.arguments === "string" && tc.function.arguments) {
          cur.arguments += tc.function.arguments;
        }
        toolMap.set(idx, cur);
      }
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() ?? "";
      for (const line of lines) processLine(line);
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      for (const line of buffer.split(/\r?\n/)) processLine(line);
    }
  } catch (err) {
    if (guard.didTimeout()) {
      throw new DeepSeekApiError(504, "UPSTREAM_TIMEOUT", "DeepSeek 流式响应超时，已中止");
    }
    throw err;
  } finally {
    guard.cleanup();
    try {
      reader.releaseLock();
    } catch {
      // ignore
    }
  }

  const toolCalls: DeepSeekToolCall[] = Array.from(toolMap.entries())
    .sort((a, b) => a[0] - b[0])
    .filter(([, item]) => Boolean(item.name))
    .map(([, item]) => ({
      id: item.id,
      type: "function" as const,
      function: {
        name: item.name,
        arguments: item.arguments || "{}",
      },
    }));

  return {
    content,
    reasoning_content: reasoning,
    tool_calls: toolCalls,
    finish_reason: finishReason,
    usage,
  };
}

export interface DeepSeekSearchResultItem {
  rerank_score: number;
  title: string;
  url: string;
  snippet: string;
  summary: string;
  site_name: string | null;
  site_icon: string | null;
  date: string | null;
  authority: number;
}

export async function deepseekWebSearch(params: {
  env: Bindings;
  query: string;
  count?: number;
  oriQuestion?: string;
  signal?: AbortSignal;
}): Promise<DeepSeekSearchResultItem[]> {
  const apiKey = (params.env.DEEPSEEK_API_KEY || "").trim();
  if (!apiKey) {
    throw new DeepSeekApiError(503, "DEEPSEEK_KEY_MISSING", "未配置 DEEPSEEK_API_KEY");
  }
  const baseUrl = getDeepSeekBaseUrl(params.env);
  const query = params.query.trim().slice(0, 128);
  if (!query) return [];
  const count = Math.max(1, Math.min(10, Math.round(params.count ?? 6)));
  const body: Record<string, unknown> = {
    query,
    count,
    need_content: false,
  };
  if (params.oriQuestion?.trim()) {
    body.ori_question = params.oriQuestion.trim().slice(0, 128);
  }
  const guard = withTimeoutSignal(params.signal, 20_000);
  try {
    const resp = await fetch(`${baseUrl}/v1/tools/search`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
      signal: guard.signal,
    });
    if (!resp.ok) {
      const t = await resp.text().catch(() => "");
      console.error("DeepSeek search error", resp.status, t.slice(0, 200));
      throw new DeepSeekApiError(
        resp.status,
        "DEEPSEEK_SEARCH_FAILED",
        safeUpstreamErrorMessage(resp.status, "DeepSeek 联网搜索"),
      );
    }
    const json = (await resp.json()) as { results?: DeepSeekSearchResultItem[] };
    return Array.isArray(json.results) ? json.results : [];
  } catch (err) {
    if (guard.didTimeout()) {
      throw new DeepSeekApiError(504, "UPSTREAM_TIMEOUT", "DeepSeek 联网搜索超时");
    }
    throw err;
  } finally {
    guard.cleanup();
  }
}

export async function deepseekFetchUrl(params: {
  env: Bindings;
  url: string;
  signal?: AbortSignal;
}): Promise<{ title: string; content: string }> {
  const apiKey = (params.env.DEEPSEEK_API_KEY || "").trim();
  if (!apiKey) {
    throw new DeepSeekApiError(503, "DEEPSEEK_KEY_MISSING", "未配置 DEEPSEEK_API_KEY");
  }
  const checked = validatePublicFetchUrl(params.url);
  if (!checked.ok) {
    throw new DeepSeekApiError(400, "INVALID_URL", checked.error);
  }
  const baseUrl = getDeepSeekBaseUrl(params.env);
  const guard = withTimeoutSignal(params.signal, 20_000);
  try {
    const resp = await fetch(`${baseUrl}/v1/tools/fetch`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ url: checked.url }),
      signal: guard.signal,
    });
    if (!resp.ok) {
      const t = await resp.text().catch(() => "");
      console.error("DeepSeek fetch error", resp.status, t.slice(0, 200));
      throw new DeepSeekApiError(
        resp.status,
        "DEEPSEEK_FETCH_FAILED",
        safeUpstreamErrorMessage(resp.status, "DeepSeek 网页读取"),
      );
    }
    const json = (await resp.json()) as { title?: string; content?: string };
    return {
      title: String(json.title || ""),
      content: String(json.content || ""),
    };
  } catch (err) {
    if (guard.didTimeout()) {
      throw new DeepSeekApiError(504, "UPSTREAM_TIMEOUT", "DeepSeek 网页读取超时");
    }
    throw err;
  } finally {
    guard.cleanup();
  }
}

export async function deepseekAsrTranscribe(params: {
  env: Bindings;
  file: Blob;
  filename?: string;
  signal?: AbortSignal;
}): Promise<{ request_id: string; text: string; duration_ms: number }> {
  const apiKey = (params.env.DEEPSEEK_API_KEY || "").trim();
  if (!apiKey) {
    throw new DeepSeekApiError(503, "DEEPSEEK_KEY_MISSING", "未配置 DEEPSEEK_API_KEY");
  }
  const baseUrl = getDeepSeekBaseUrl(params.env);
  const form = new FormData();
  form.append("file", params.file, params.filename || "voice.wav");
  const guard = withTimeoutSignal(params.signal, 45_000);
  try {
    const resp = await fetch(`${baseUrl}/v1/tools/asr`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
      },
      body: form,
      signal: guard.signal,
    });
    if (!resp.ok) {
      const t = await resp.text().catch(() => "");
      console.error("DeepSeek ASR error", resp.status, t.slice(0, 200));
      throw new DeepSeekApiError(
        resp.status,
        mapDeepSeekErrorCode(resp.status),
        safeUpstreamErrorMessage(resp.status, "DeepSeek 语音识别"),
      );
    }
    const json = (await resp.json()) as {
      request_id?: string;
      text?: string;
      duration_ms?: number;
    };
    return {
      request_id: String(json.request_id || ""),
      text: String(json.text || ""),
      duration_ms: Math.max(0, Math.round(Number(json.duration_ms || 0))),
    };
  } catch (err) {
    if (guard.didTimeout()) {
      throw new DeepSeekApiError(504, "UPSTREAM_TIMEOUT", "DeepSeek 语音识别超时");
    }
    throw err;
  } finally {
    guard.cleanup();
  }
}

export async function deepseekTtsSynthesize(params: {
  env: Bindings;
  text: string;
  voiceId?: "stella" | "tide";
  format?: "wav" | "pcm";
  signal?: AbortSignal;
}): Promise<Response> {
  const apiKey = (params.env.DEEPSEEK_API_KEY || "").trim();
  if (!apiKey) {
    throw new DeepSeekApiError(503, "DEEPSEEK_KEY_MISSING", "未配置 DEEPSEEK_API_KEY");
  }
  const baseUrl = getDeepSeekBaseUrl(params.env);
  const audioFormat = params.format === "pcm" ? "pcm" : "wav";
  const guard = withTimeoutSignal(params.signal, 35_000);
  try {
    const resp = await fetch(`${baseUrl}/v1/tools/tts`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        text: params.text,
        voice_id: params.voiceId === "tide" ? "tide" : "stella",
        format: audioFormat,
        filter_markdown: true,
      }),
      signal: guard.signal,
    });
    if (!resp.ok) {
      const t = await resp.text().catch(() => "");
      console.error("DeepSeek TTS error", resp.status, t.slice(0, 200));
      throw new DeepSeekApiError(
        resp.status,
        mapDeepSeekErrorCode(resp.status),
        safeUpstreamErrorMessage(resp.status, "DeepSeek 语音合成"),
      );
    }
    return resp;
  } catch (err) {
    if (guard.didTimeout()) {
      throw new DeepSeekApiError(504, "UPSTREAM_TIMEOUT", "DeepSeek 语音合成超时");
    }
    throw err;
  } finally {
    guard.cleanup();
  }
}

export class DeepSeekApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function mapDeepSeekErrorCode(status: number): string {
  if (status === 401) return "DEEPSEEK_AUTH_ERROR";
  if (status === 402) return "DEEPSEEK_INSUFFICIENT_BALANCE";
  if (status === 429) return "DEEPSEEK_RATE_LIMITED";
  if (status === 503 || status === 504) return "DEEPSEEK_UPSTREAM_BUSY";
  return `DEEPSEEK_HTTP_${status}`;
}
