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

export async function streamDeepSeekTurn(params: {
  env: Bindings;
  model: DeepSeekModelId;
  messages: DeepSeekMessage[];
  tools: DeepSeekToolSpec[];
  thinking: boolean;
  maxTokens?: number;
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
    tools: params.tools,
    stream: true,
    stream_options: { include_usage: true },
    max_tokens: params.maxTokens ?? 4096,
    thinking: { type: params.thinking ? "enabled" : "disabled" },
  };
  if (params.thinking) {
    payload.reasoning_effort = "high";
  } else {
    payload.temperature = 0.2;
  }

  const resp = await fetch(`${baseUrl}/chat/completions`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal: params.signal,
  });

  if (!resp.ok) {
    const errText = await resp.text().catch(() => "");
    let msg = `DeepSeek API HTTP ${resp.status}`;
    try {
      const parsed = JSON.parse(errText);
      if (parsed?.error?.message) msg = String(parsed.error.message);
    } catch {
      if (errText.trim()) msg = `${msg}: ${errText.slice(0, 240)}`;
    }
    throw new DeepSeekApiError(resp.status, mapDeepSeekErrorCode(resp.status), msg);
  }

  if (!resp.body) {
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
  } finally {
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
  const count = Math.max(1, Math.min(12, Math.round(params.count ?? 6)));
  const body: Record<string, unknown> = {
    query,
    count,
    need_content: false,
  };
  if (params.oriQuestion?.trim()) {
    body.ori_question = params.oriQuestion.trim().slice(0, 128);
  }
  const resp = await fetch(`${baseUrl}/v1/tools/search`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
    signal: params.signal,
  });
  if (!resp.ok) {
    const t = await resp.text().catch(() => "");
    throw new DeepSeekApiError(
      resp.status,
      "DEEPSEEK_SEARCH_FAILED",
      `DeepSeek 联网搜索失败 (${resp.status}): ${t.slice(0, 180)}`,
    );
  }
  const json = (await resp.json()) as { results?: DeepSeekSearchResultItem[] };
  return Array.isArray(json.results) ? json.results : [];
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
  const baseUrl = getDeepSeekBaseUrl(params.env);
  const cleaned = params.url.trim();
  if (!/^https?:\/\/[^/\s@]+/i.test(cleaned)) {
    throw new DeepSeekApiError(400, "INVALID_URL", "仅支持 http/https 公网链接");
  }
  const resp = await fetch(`${baseUrl}/v1/tools/fetch`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ url: cleaned.slice(0, 8192) }),
    signal: params.signal,
  });
  if (!resp.ok) {
    const t = await resp.text().catch(() => "");
    throw new DeepSeekApiError(
      resp.status,
      "DEEPSEEK_FETCH_FAILED",
      `DeepSeek 网页读取失败 (${resp.status}): ${t.slice(0, 180)}`,
    );
  }
  const json = (await resp.json()) as { title?: string; content?: string };
  return {
    title: String(json.title || ""),
    content: String(json.content || ""),
  };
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
  const resp = await fetch(`${baseUrl}/v1/tools/asr`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
    },
    body: form,
    signal: params.signal,
  });
  if (!resp.ok) {
    const t = await resp.text().catch(() => "");
    throw new DeepSeekApiError(
      resp.status,
      mapDeepSeekErrorCode(resp.status),
      `DeepSeek 语音识别失败 (${resp.status}): ${t.slice(0, 200)}`,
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
}

export async function deepseekTtsSynthesize(params: {
  env: Bindings;
  text: string;
  voiceId?: "stella" | "tide";
  signal?: AbortSignal;
}): Promise<Response> {
  const apiKey = (params.env.DEEPSEEK_API_KEY || "").trim();
  if (!apiKey) {
    throw new DeepSeekApiError(503, "DEEPSEEK_KEY_MISSING", "未配置 DEEPSEEK_API_KEY");
  }
  const baseUrl = getDeepSeekBaseUrl(params.env);
  const resp = await fetch(`${baseUrl}/v1/tools/tts`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      text: params.text,
      voice_id: params.voiceId === "tide" ? "tide" : "stella",
      format: "wav",
      filter_markdown: true,
    }),
    signal: params.signal,
  });
  if (!resp.ok) {
    const t = await resp.text().catch(() => "");
    throw new DeepSeekApiError(
      resp.status,
      mapDeepSeekErrorCode(resp.status),
      `DeepSeek 语音合成失败 (${resp.status}): ${t.slice(0, 200)}`,
    );
  }
  return resp;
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
