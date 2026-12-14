import type { PageView } from '../components/TopBar';

export type DeepSeekModelId = 'deepseek-v4-pro' | 'deepseek-flash';

export interface CopilotQuota {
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
  est_cny: number;
}

export interface CopilotStatusResponse {
  configured: boolean;
  authenticated: boolean;
  auth_mode: 'access' | 'passphrase' | 'anonymous' | 'unconfigured';
  auth_hint?: string | null;
  default_model: DeepSeekModelId;
  models: DeepSeekModelId[];
  capabilities: {
    web_search: boolean;
    asr: boolean;
    tts: boolean;
    task_proposal: boolean;
  };
  quota: CopilotQuota | null;
}

export interface CopilotEvidence {
  id: string;
  tool: string;
  label: string;
  as_of: string;
  source: string;
  summary: string;
  jump_view?: PageView;
  jump_id?: string;
  links?: Array<{ title: string; url: string; site?: string; date?: string | null }>;
  preview?: unknown;
}

export interface CopilotActionProposal {
  proposal_id: string;
  proposal_token: string;
  kind: 'job' | 'sweep';
  title: string;
  point_count: number;
  payload: Record<string, unknown>;
}

export interface CopilotUsageSummary {
  model: string;
  prompt_tokens: number;
  cache_hit_tokens: number;
  completion_tokens: number;
  reasoning_tokens: number;
  web_searches: number;
  web_fetches: number;
  est_usd: number;
  est_cny: number;
  quota?: CopilotQuota | null;
}

export interface CopilotVerifyResult {
  checked_count: number;
  unverified_numbers: string[];
  has_internal_evidence?: boolean;
}

export interface CopilotPageContext {
  view: PageView;
  portfolio_id?: string | null;
  job_id?: string | null;
  compare_ids?: string[];
}

export interface CopilotRealSnapshot {
  portfolio_id: string;
  cash: number;
  weight_mode?: string;
  min_trade_yuan?: number;
  cash_reserve_pct?: number;
  holdings: Array<{
    code: string;
    name?: string;
    shares: number;
    manual_price?: number;
  }>;
}

export interface CopilotHistoryItem {
  role: 'user' | 'assistant';
  content: string;
  reasoning_content?: string;
}

export interface CopilotStreamCallbacks {
  onMeta?: (data: { request_id: string; model: string; thinking: boolean; web_search: boolean }) => void;
  onStatus?: (data: { stage: string; label: string; tool?: string }) => void;
  onEvidence?: (ev: CopilotEvidence) => void;
  onActionProposal?: (prop: CopilotActionProposal) => void;
  onReasoning?: (text: string) => void;
  onDelta?: (text: string) => void;
  onVerify?: (v: CopilotVerifyResult) => void;
  onUsage?: (u: CopilotUsageSummary) => void;
  onDone?: (d: { finish_reason: string }) => void;
  onError?: (e: { code: string; message: string }) => void;
}

export async function getCopilotStatus(): Promise<CopilotStatusResponse> {
  const res = await fetch('/api/copilot/status', { credentials: 'same-origin' });
  const json = await res.json();
  if (!res.ok) {
    throw new Error(json?.error?.message || `HTTP ${res.status}`);
  }
  return json as CopilotStatusResponse;
}

export async function loginCopilot(passphrase: string): Promise<void> {
  const res = await fetch('/api/copilot/auth', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ passphrase }),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(json?.error?.message || `解锁失败 (${res.status})`);
  }
}

export async function logoutCopilot(): Promise<void> {
  await fetch('/api/copilot/auth', {
    method: 'DELETE',
    credentials: 'same-origin',
  });
}

export async function streamCopilotChat(
  req: {
    message: string;
    history: CopilotHistoryItem[];
    model: DeepSeekModelId;
    thinking: boolean;
    web_search: boolean;
    page_context: CopilotPageContext;
    real_snapshot?: CopilotRealSnapshot | null;
  },
  callbacks: CopilotStreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch('/api/copilot/chat', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
    signal,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const msg = err?.error?.message || `请求失败 (${res.status})`;
    const code = err?.error?.code || `HTTP_${res.status}`;
    callbacks.onError?.({ code, message: msg });
    throw new Error(msg);
  }
  if (!res.body) {
    throw new Error('后端未返回流式响应');
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const dispatchFrame = (rawFrame: string) => {
    const lines = rawFrame.split(/\r?\n/);
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const line of lines) {
      if (!line || line.startsWith(':')) continue;
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    let payload: any;
    try {
      payload = JSON.parse(dataLines.join('\n'));
    } catch {
      return;
    }
    switch (eventName) {
      case 'meta':
        callbacks.onMeta?.(payload);
        break;
      case 'status':
        callbacks.onStatus?.(payload);
        break;
      case 'evidence':
        callbacks.onEvidence?.(payload);
        break;
      case 'action_proposal':
        callbacks.onActionProposal?.(payload);
        break;
      case 'reasoning':
        if (typeof payload?.text === 'string') callbacks.onReasoning?.(payload.text);
        break;
      case 'delta':
        if (typeof payload?.text === 'string') callbacks.onDelta?.(payload.text);
        break;
      case 'verify':
        callbacks.onVerify?.(payload);
        break;
      case 'usage':
        callbacks.onUsage?.(payload);
        break;
      case 'done':
        callbacks.onDone?.(payload);
        break;
      case 'error':
        callbacks.onError?.(payload);
        break;
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? '';
      for (const frame of frames) dispatchFrame(frame);
    }
    buffer += decoder.decode();
    if (buffer.trim()) dispatchFrame(buffer);
  } finally {
    try {
      reader.releaseLock();
    } catch {
      // ignore
    }
  }
}

export async function transcribeCopilotAudio(
  wavBlob: Blob,
): Promise<{ text: string; duration_ms: number; request_id: string }> {
  const form = new FormData();
  form.append('file', wavBlob, 'voice.wav');
  const res = await fetch('/api/copilot/asr', {
    method: 'POST',
    credentials: 'same-origin',
    body: form,
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(json?.error?.message || `语音识别失败 (${res.status})`);
  }
  return json as { text: string; duration_ms: number; request_id: string };
}

export async function synthesizeCopilotSpeech(
  text: string,
  voiceId: 'stella' | 'tide' = 'stella',
  signal?: AbortSignal,
): Promise<Blob> {
  const res = await fetch('/api/copilot/tts', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: text.slice(0, 4000), voice_id: voiceId, format: 'wav' }),
    signal,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.error?.message || `语音合成失败 (${res.status})`);
  }
  return await res.blob();
}

/**
 * Stream raw 24kHz 16-bit mono PCM chunks from DeepSeek TTS (`format: "pcm"`) so playback
 * starts on the first ~200ms chunk instead of waiting for the entire audio to finish synthesizing.
 */
export async function streamCopilotSpeechPcm(
  text: string,
  voiceId: 'stella' | 'tide',
  onChunk: (chunk: Uint8Array) => void,
  signal?: AbortSignal,
  firstByteTimeoutMs = 25_000,
): Promise<number> {
  const localCtrl = new AbortController();
  let timedOut = false;
  let gotAnyBytes = false;

  const onParentAbort = () => localCtrl.abort();
  if (signal) {
    if (signal.aborted) localCtrl.abort();
    else signal.addEventListener('abort', onParentAbort, { once: true });
  }

  const timer = window.setTimeout(() => {
    if (!gotAnyBytes) {
      timedOut = true;
      localCtrl.abort();
    }
  }, firstByteTimeoutMs);

  try {
    const res = await fetch('/api/copilot/tts', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: text.slice(0, 4000), voice_id: voiceId, format: 'pcm' }),
      signal: localCtrl.signal,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err?.error?.message || `语音合成失败 (${res.status})`);
    }
    if (!res.body) {
      const buf = new Uint8Array(await res.arrayBuffer());
      if (buf.byteLength > 0) {
        gotAnyBytes = true;
        window.clearTimeout(timer);
        onChunk(buf);
      }
      return buf.byteLength;
    }

    const reader = res.body.getReader();
    let totalBytes = 0;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        if (value && value.byteLength > 0) {
          if (!gotAnyBytes) {
            gotAnyBytes = true;
            window.clearTimeout(timer);
          }
          totalBytes += value.byteLength;
          onChunk(value);
        }
      }
    } finally {
      try {
        reader.releaseLock();
      } catch {
        // ignore
      }
    }
    return totalBytes;
  } catch (err) {
    if (timedOut) {
      throw new Error('DeepSeek 语音合成首包超时（25秒无音频返回），请稍后重试');
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener('abort', onParentAbort);
  }
}

/** Dispatch server-signed proposal via /api/copilot/dispatch (server re-verifies signature & 2026 seal, fixes R4-1). */
export async function dispatchSignedProposal(
  proposal: CopilotActionProposal,
): Promise<{
  kind: 'job' | 'sweep';
  job?: { job_id: string };
  sweep_id?: string;
  count?: number;
  job_ids?: string[];
}> {
  const res = await fetch('/api/copilot/dispatch', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      proposal_id: proposal.proposal_id,
      proposal_token: proposal.proposal_token,
      kind: proposal.kind,
      payload: proposal.payload,
    }),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(json?.error?.message || `派发失败 (${res.status})`);
  }
  return json;
}

function parseSnapshotRecord(pid: string, raw: string): CopilotRealSnapshot | null {
  try {
    const parsed = JSON.parse(raw);
    const holdings = Array.isArray(parsed?.holdings)
      ? parsed.holdings
          .filter((h: any) => h && h.code && Number(h.shares) > 0)
          .map((h: any) => ({
            code: String(h.code),
            name: h.name ? String(h.name) : undefined,
            shares: Number(h.shares) || 0,
            manual_price:
              Number(h.manualPrice ?? h.manual_price) > 0
                ? Number(h.manualPrice ?? h.manual_price)
                : undefined,
          }))
      : [];
    // Support RealAccountReconciler's persisted `availableCash` field (fixes R6-1)
    const cash = Number(parsed?.availableCash ?? parsed?.cash) || 0;
    if (holdings.length === 0 && cash <= 0) return null;
    return {
      portfolio_id: pid,
      cash,
      weight_mode: parsed?.weightMode || parsed?.weight_mode,
      min_trade_yuan: Number(parsed?.minTradeYuan ?? parsed?.min_trade_yuan) || 1000,
      cash_reserve_pct: Number(parsed?.cashReservePct ?? parsed?.cash_reserve_pct) || 0,
      holdings,
    };
  } catch {
    return null;
  }
}

/** List all saved localStorage real-account snapshots so user can see exact portfolio ownership (fixes R5-1). */
export function listLocalRealSnapshots(): CopilotRealSnapshot[] {
  if (typeof window === 'undefined' || !window.localStorage) return [];
  const out: CopilotRealSnapshot[] = [];
  for (let i = 0; i < window.localStorage.length; i++) {
    const k = window.localStorage.key(i);
    if (!k || !k.startsWith('quant_real_reconcile_v1:')) continue;
    const raw = window.localStorage.getItem(k);
    if (!raw) continue;
    const pid = k.slice('quant_real_reconcile_v1:'.length);
    const snap = parseSnapshotRecord(pid, raw);
    if (snap) out.push(snap);
  }
  return out.sort((a, b) => a.portfolio_id.localeCompare(b.portfolio_id));
}

/**
 * Read localStorage real-account reconciler snapshot strictly for the specified portfolioId (never silently crosses portfolios, R5-1).
 */
export function loadLocalRealSnapshot(portfolioId?: string | null): CopilotRealSnapshot | null {
  if (typeof window === 'undefined' || !window.localStorage) return null;
  if (!portfolioId) return null;
  const raw = window.localStorage.getItem(`quant_real_reconcile_v1:${portfolioId}`);
  if (!raw) return null;
  return parseSnapshotRecord(portfolioId, raw);
}
