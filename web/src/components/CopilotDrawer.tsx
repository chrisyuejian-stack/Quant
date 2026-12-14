import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import {
  AlertTriangle,
  Bot,
  Brain,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  ExternalLink,
  Globe,
  Lock,
  LogOut,
  Maximize2,
  Mic,
  Minimize2,
  Play,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import {
  dispatchSignedProposal,
  getCopilotStatus,
  listLocalRealSnapshots,
  loadLocalRealSnapshot,
  loginCopilot,
  logoutCopilot,
  streamCopilotChat,
  streamCopilotSpeechPcm,
  transcribeCopilotAudio,
  type CopilotActionProposal,
  type CopilotEvidence,
  type CopilotHistoryItem,
  type CopilotPageContext,
  type CopilotStatusResponse,
  type CopilotUsageSummary,
  type CopilotVerifyResult,
  type DeepSeekModelId,
} from '../api/copilot';
import { startWavRecording, type AudioRecorderSession } from '../utils/audioWav';
import {
  createPcmStreamPlayer,
  prepareTextForTts,
  type PcmStreamPlayer,
} from '../utils/pcmPlayer';
import type { PageView } from './TopBar';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  reasoning?: string;
  evidences?: CopilotEvidence[];
  proposals?: CopilotActionProposal[];
  verify?: CopilotVerifyResult;
  usage?: CopilotUsageSummary;
  error?: string;
  streaming?: boolean;
  statusLabel?: string;
  model?: string;
}

interface CopilotDrawerProps {
  open: boolean;
  onClose: () => void;
  pageContext: CopilotPageContext;
  demoMode: boolean;
  onNavigateView: (view: PageView) => void;
  onSelectJob: (jobId: string) => void;
  onDispatched?: () => void;
}

const VIEW_LABELS: Record<PageView, string> = {
  today: '今日市场',
  paper: '模拟盘',
  detail: '任务详情',
  compare: 'A/B 对比',
  jobs: '任务队列',
};

function shortPidLabel(pid: string): string {
  return pid.replace(/^paper_/, '').replace(/_250k$/, '');
}

function getQuickPrompts(view: PageView): string[] {
  switch (view) {
    case 'today':
      return [
        '拆解今天模拟盘跑赢或跑输沪深300的真正原因（谁贡献、谁拖累）',
        '结合联网资讯，看看今天领涨/领跌的行业和持仓 ETF 有什么宏观催化？',
        '检查今天各持仓有无停牌、QDII 滞后或异常偏离风险',
        '结合今日盘面与次日预估调仓指令单，给出操作注意事项',
      ];
    case 'paper':
      return [
        '结合 5 大资产桶雷达与当前持仓，做一次一屏风险体检',
        '对比 Agg 与 Safe 模拟盘近期表现和持仓权重差异',
        '核对我的本机实盘持仓与模拟盘的偏离风险（需勾选实盘快照）',
        '帮我针对当前策略设计一组 2020–2025 参数敏感度扫描并生成派发卡片',
      ];
    case 'detail':
      return [
        '拆解当前回测的最大回撤区间是怎么亏的，是否过度依赖单一年度？',
        '对比当前回测与冻结实盘基准 V1.2.1 的优劣势',
        '围绕当前策略给我出一组 1D/2D 参数高原扫描提案，准备发给 Mac mini',
      ];
    case 'compare':
      return [
        '从年化、回撤、Sharpe 和年度稳定性对比已选方案，给出明确取舍建议',
        '检查这些方案的参数差异，是否存在过拟合或换手拖累隐患？',
      ];
    default:
      return [
        '总结当前模拟盘状态、今日市场温度以及近期研究主线结论',
        '检索近半年表现最稳健的历史回测（排除 2026 封存箱）',
        '结合今日宏观财经新闻，点评当前大类资产配置（权益/债/黄金/QDII）环境',
      ];
  }
}

/** Pure-TS XSS-safe inline Markdown renderer (bold, code, https links, [E#] tags). */
function renderInline(text: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const regex =
    /(\*\*[^*]+\*\*|`[^`]+`|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\[E\d+\])/g;
  let last = 0;
  let match: RegExpExecArray | null;
  let idx = 0;
  while ((match = regex.exec(text)) !== null) {
    if (match.index > last) {
      nodes.push(text.slice(last, match.index));
    }
    const token = match[0];
    if (token.startsWith('**') && token.endsWith('**')) {
      nodes.push(<strong key={`${keyPrefix}-b-${idx}`}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith('`') && token.endsWith('`')) {
      nodes.push(
        <code key={`${keyPrefix}-c-${idx}`} className="copilot-inline-code">
          {token.slice(1, -1)}
        </code>,
      );
    } else if (match[2] && match[3]) {
      nodes.push(
        <a
          key={`${keyPrefix}-a-${idx}`}
          href={match[3]}
          target="_blank"
          rel="noopener noreferrer"
          className="copilot-link"
        >
          {match[2]}
          <ExternalLink size={10} style={{ marginLeft: 2, verticalAlign: 'middle' }} />
        </a>,
      );
    } else if (/^\[E\d+\]$/.test(token)) {
      nodes.push(
        <span key={`${keyPrefix}-e-${idx}`} className="copilot-cite-tag mono">
          {token}
        </span>,
      );
    }
    last = match.index + token.length;
    idx += 1;
  }
  if (last < text.length) {
    nodes.push(text.slice(last));
  }
  return nodes;
}

const TABLE_SEP_RE = /^\s*\|?[\s:-]+\|[\s|:-]*$/;

function ResponsiveMarkdownTable({
  headers,
  rows,
  wide,
  keyPrefix,
}: {
  headers: string[];
  rows: string[][];
  wide: boolean;
  keyPrefix: string;
}) {
  const defaultCardMode = headers.length >= 4 && !wide;
  const [cardMode, setCardMode] = useState<boolean>(defaultCardMode);

  return (
    <div className="copilot-tbl-block">
      {headers.length >= 3 && (
        <div className="copilot-tbl-bar">
          <span className="mono">
            {rows.length} 行 × {headers.length} 列
          </span>
          <button
            type="button"
            className="copilot-mini-btn"
            onClick={() => setCardMode((v) => !v)}
          >
            {cardMode ? '切换表格视图' : '切换卡片视图'}
          </button>
        </div>
      )}
      {cardMode ? (
        <div className="copilot-kv-cards">
          {rows.map((row, ri) => (
            <div key={`${keyPrefix}-c-${ri}`} className="copilot-kv-card">
              <div className="copilot-kv-head">
                {renderInline(row[0] ?? '—', `${keyPrefix}-ch-${ri}`)}
              </div>
              <div className="copilot-kv-grid">
                {headers.slice(1).map((h, ci) => {
                  const val = row[ci + 1] ?? '—';
                  const isLong = val.length > 18;
                  return (
                    <div
                      key={`${keyPrefix}-ci-${ri}-${ci}`}
                      className={`copilot-kv-item ${isLong ? 'full' : ''}`}
                    >
                      <span className="copilot-kv-label">{h}</span>
                      <span className="copilot-kv-val">
                        {renderInline(val, `${keyPrefix}-cv-${ri}-${ci}`)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="copilot-table-wrap">
          <table className="copilot-table">
            <thead>
              <tr>
                {headers.map((h, hi) => (
                  <th key={hi}>{renderInline(h, `${keyPrefix}-th-${hi}`)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri}>
                  {headers.map((_, ci) => (
                    <td key={ci}>{renderInline(row[ci] ?? '', `${keyPrefix}-td-${ri}-${ci}`)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/** Pure-TS XSS-safe Markdown block renderer (headings, lists, responsive card/wrapped tables, fenced code). */
function SafeMarkdown({ text, wide = false }: { text: string; wide?: boolean }) {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const blocks: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Fenced code block
    if (line.trim().startsWith('```')) {
      const lang = line.trim().slice(3).trim();
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      i += 1;
      blocks.push(
        <pre key={`code-${i}`} className="copilot-code-block mono" data-lang={lang}>
          <code>{codeLines.join('\n')}</code>
        </pre>,
      );
      continue;
    }

    // Markdown pipe table -> zero-scroll wrapped table or stacked KV cards for >=4 cols
    if (line.includes('|') && i + 1 < lines.length && TABLE_SEP_RE.test(lines[i + 1])) {
      const parseRow = (r: string) =>
        r
          .trim()
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim());
      const headers = parseRow(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        rows.push(parseRow(lines[i]));
        i += 1;
      }
      blocks.push(
        <ResponsiveMarkdownTable
          key={`tbl-${i}`}
          headers={headers}
          rows={rows}
          wide={wide}
          keyPrefix={`tbl-${i}`}
        />,
      );
      continue;
    }

    // Heading
    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      blocks.push(
        <div key={`h-${i}`} className={`copilot-h copilot-h${level}`}>
          {renderInline(headingMatch[2], `h-${i}`)}
        </div>,
      );
      i += 1;
      continue;
    }

    // Unordered list
    if (/^\s*[-*•]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*•]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*•]\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="copilot-list">
          {items.map((it, li) => (
            <li key={li}>{renderInline(it, `ul-${i}-${li}`)}</li>
          ))}
        </ul>,
      );
      continue;
    }

    // Ordered list
    if (/^\s*\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="copilot-list copilot-list-ordered">
          {items.map((it, li) => (
            <li key={li}>{renderInline(it, `ol-${i}-${li}`)}</li>
          ))}
        </ol>,
      );
      continue;
    }

    // Blank line
    if (!line.trim()) {
      i += 1;
      continue;
    }

    // Paragraph (stop before tables too — fixes R5-4)
    const para: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('```') &&
      !/^#{1,4}\s+/.test(lines[i]) &&
      !/^\s*[-*•]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i]) &&
      !(lines[i].includes('|') && i + 1 < lines.length && TABLE_SEP_RE.test(lines[i + 1]))
    ) {
      para.push(lines[i]);
      i += 1;
    }
    blocks.push(
      <p key={`p-${i}`} className="copilot-p">
        {renderInline(para.join(' '), `p-${i}`)}
      </p>,
    );
  }

  return <div className="copilot-md">{blocks}</div>;
}

export function CopilotDrawer({
  open,
  onClose,
  pageContext,
  demoMode,
  onNavigateView,
  onSelectJob,
  onDispatched,
}: CopilotDrawerProps) {
  const [status, setStatus] = useState<CopilotStatusResponse | null>(null);
  const [statusLoading, setStatusLoading] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  const [passphrase, setPassphrase] = useState('');
  const [authBusy, setAuthBusy] = useState(false);
  const [authErr, setAuthErr] = useState<string | null>(null);

  const [model, setModel] = useState<DeepSeekModelId>('deepseek-v4-pro');
  const [thinking, setThinking] = useState<boolean>(true);
  const [webSearch, setWebSearch] = useState<boolean>(true);
  const [ttsVoice, setTtsVoice] = useState<'stella' | 'tide'>('stella');
  const [attachReal, setAttachReal] = useState<boolean>(false);
  const [snapshotPidOverride, setSnapshotPidOverride] = useState<string>('');
  const [wide, setWide] = useState<boolean>(false);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  // Voice ASR state (ref-driven to eliminate 115s stale closure bug R7-1)
  const [recording, setRecording] = useState(false);
  const [recordSec, setRecordSec] = useState(0);
  const [asrBusy, setAsrBusy] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const recorderRef = useRef<AudioRecorderSession | null>(null);
  const recordTimerRef = useRef<number | null>(null);

  // Voice TTS state (real-time 24kHz PCM streaming via AudioContext — ~1s TTFA, iOS/Desktop compatible)
  const [speakingMsgId, setSpeakingMsgId] = useState<string | null>(null);
  const [ttsLoadingId, setTtsLoadingId] = useState<string | null>(null);
  const pcmPlayerRef = useRef<PcmStreamPlayer | null>(null);
  const ttsAbortRef = useRef<AbortController | null>(null);

  // Expanded reasoning / evidence / dispatched proposals
  const [openReasoning, setOpenReasoning] = useState<Record<string, boolean>>({});
  const [activeEvidence, setActiveEvidence] = useState<{ msgId: string; ev: CopilotEvidence } | null>(null);
  const [dispatchState, setDispatchState] = useState<
    Record<string, { state: 'idle' | 'busy' | 'done' | 'error'; detail?: string; jobId?: string }>
  >({});
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement | null>(null);

  // Strict per-portfolio snapshot resolution with explicit picker (fixes R5-1)
  const allSavedSnapshots = useMemo(() => (open ? listLocalRealSnapshots() : []), [open]);
  const targetSnapshotPid = pageContext.portfolio_id || snapshotPidOverride || (allSavedSnapshots.length === 1 ? allSavedSnapshots[0].portfolio_id : '');
  const localRealSnapshot = useMemo(
    () => (open && targetSnapshotPid ? loadLocalRealSnapshot(targetSnapshotPid) : null),
    [open, targetSnapshotPid],
  );

  const refreshStatus = useCallback(async () => {
    setStatusLoading(true);
    setStatusError(null);
    try {
      const s = await getCopilotStatus();
      setStatus(s);
      if (s.default_model) setModel(s.default_model);
    } catch (err) {
      setStatusError((err as Error).message || '无法获取副驾状态');
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    if (open) {
      void refreshStatus();
    }
  }, [open, refreshStatus]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const stopTts = useCallback(() => {
    ttsAbortRef.current?.abort();
    ttsAbortRef.current = null;
    if (pcmPlayerRef.current) {
      pcmPlayerRef.current.stop();
      pcmPlayerRef.current = null;
    }
    setSpeakingMsgId(null);
    setTtsLoadingId(null);
  }, []);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
      recorderRef.current?.cancel();
      if (recordTimerRef.current) window.clearInterval(recordTimerRef.current);
      stopTts();
    };
  }, [stopTts]);

  const stopRecordingAndTranscribe = useCallback(async () => {
    const session = recorderRef.current;
    if (!session) return;
    recorderRef.current = null;
    if (recordTimerRef.current) {
      window.clearInterval(recordTimerRef.current);
      recordTimerRef.current = null;
    }
    setRecording(false);
    setAsrBusy(true);
    setVoiceError(null);
    try {
      const { blob } = await session.stopAndEncodeWav();
      const res = await transcribeCopilotAudio(blob);
      if (res.text.trim()) {
        setInputText((prev) => (prev ? `${prev} ${res.text.trim()}` : res.text.trim()));
      } else {
        setVoiceError('未识别到有效语音内容，请靠近麦克风重试');
      }
    } catch (err) {
      setVoiceError((err as Error).message || 'DeepSeek 语音识别失败');
    } finally {
      setAsrBusy(false);
      setRecordSec(0);
    }
  }, []);

  // Safe auto-stop before DeepSeek 120s ASR limit without stale closure or updater side-effects (R7-1)
  useEffect(() => {
    if (recording && recordSec >= 115) {
      void stopRecordingAndTranscribe();
    }
  }, [recording, recordSec, stopRecordingAndTranscribe]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!passphrase.trim()) return;
    setAuthBusy(true);
    setAuthErr(null);
    try {
      await loginCopilot(passphrase.trim());
      setPassphrase('');
      await refreshStatus();
    } catch (err) {
      setAuthErr((err as Error).message || '解锁失败');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    await logoutCopilot();
    setMessages([]);
    await refreshStatus();
  };

  const handleStopStream = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStreaming(false);
  };

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? inputText).trim();
    if (!text || streaming) return;
    if (!overrideText) setInputText('');
    setVoiceError(null);

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      content: text,
    };
    const assistantId = `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const assistantPlaceholder: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      reasoning: '',
      evidences: [],
      proposals: [],
      streaming: true,
      statusLabel: `正在连接 DeepSeek ${model === 'deepseek-v4-pro' ? 'V4-Pro' : 'Flash'}...`,
      model,
    };

    // Truncate long history items upfront to prevent 400 validation errors (R3-1)
    const historyPayload: CopilotHistoryItem[] = messages
      .filter((m) => !m.streaming && !m.error && m.content.trim())
      .slice(-10)
      .map((m) => ({
        role: m.role,
        content: m.content.slice(0, 12000),
        ...(m.role === 'assistant' && m.reasoning
          ? { reasoning_content: m.reasoning.slice(0, 16000) }
          : {}),
      }));

    setMessages((prev) => [...prev, userMsg, assistantPlaceholder]);
    setStreaming(true);

    const ctrl = new AbortController();
    abortRef.current = ctrl;

    const patchAssistant = (updater: (cur: ChatMessage) => ChatMessage) => {
      setMessages((prev) => prev.map((m) => (m.id === assistantId ? updater(m) : m)));
    };

    try {
      await streamCopilotChat(
        {
          message: text,
          history: historyPayload,
          model,
          thinking,
          web_search: webSearch,
          page_context: {
            ...pageContext,
            portfolio_id: targetSnapshotPid || pageContext.portfolio_id || null,
          },
          real_snapshot: attachReal && localRealSnapshot ? localRealSnapshot : null,
        },
        {
          onStatus: (s) => {
            patchAssistant((cur) => ({ ...cur, statusLabel: s.label }));
          },
          onEvidence: (ev) => {
            patchAssistant((cur) => ({
              ...cur,
              evidences: [...(cur.evidences || []), ev],
            }));
          },
          onActionProposal: (prop) => {
            patchAssistant((cur) => ({
              ...cur,
              proposals: [...(cur.proposals || []), prop],
            }));
          },
          onReasoning: (chunk) => {
            patchAssistant((cur) => ({
              ...cur,
              reasoning: (cur.reasoning || '') + chunk,
            }));
          },
          onDelta: (chunk) => {
            patchAssistant((cur) => ({
              ...cur,
              statusLabel: undefined,
              content: cur.content + chunk,
            }));
          },
          onVerify: (v) => {
            patchAssistant((cur) => ({ ...cur, verify: v }));
          },
          onUsage: (u) => {
            patchAssistant((cur) => ({ ...cur, usage: u }));
            if (u.quota) {
              setStatus((prev) => (prev ? { ...prev, quota: u.quota ?? prev.quota } : prev));
            }
          },
          onError: (e) => {
            patchAssistant((cur) => ({
              ...cur,
              streaming: false,
              statusLabel: undefined,
              error: e.message || e.code,
            }));
            if (e.code === 'COPILOT_AUTH_REQUIRED') {
              void refreshStatus();
            }
          },
          onDone: (d) => {
            patchAssistant((cur) => ({
              ...cur,
              streaming: false,
              statusLabel: undefined,
              error:
                d.finish_reason === 'length'
                  ? '回复达到单次最大长度限制，可继续追问展开。'
                  : cur.error,
            }));
          },
        },
        ctrl.signal,
      );
    } catch (err) {
      if (!ctrl.signal.aborted) {
        patchAssistant((cur) => ({
          ...cur,
          streaming: false,
          statusLabel: undefined,
          error: (err as Error).message || '流式对话中断',
        }));
      }
    } finally {
      patchAssistant((cur) => ({ ...cur, streaming: false, statusLabel: undefined }));
      setStreaming(false);
      abortRef.current = null;
    }
  };

  // DeepSeek Official ASR voice input
  const handleToggleVoiceRecord = async () => {
    setVoiceError(null);
    if (recorderRef.current) {
      await stopRecordingAndTranscribe();
      return;
    }
    try {
      const session = await startWavRecording();
      recorderRef.current = session;
      setRecording(true);
      setRecordSec(0);
      recordTimerRef.current = window.setInterval(() => {
        setRecordSec((s) => s + 1);
      }, 1000);
    } catch (err) {
      setVoiceError((err as Error).message || '无法启动麦克风');
    }
  };

  const handleCancelVoiceRecord = () => {
    if (recordTimerRef.current) {
      window.clearInterval(recordTimerRef.current);
      recordTimerRef.current = null;
    }
    recorderRef.current?.cancel();
    recorderRef.current = null;
    setRecording(false);
    setRecordSec(0);
  };

  // DeepSeek Official TTS read-aloud via real-time 24kHz PCM streaming (AudioContext unlocked synchronously on click)
  const handleToggleSpeak = async (msg: ChatMessage) => {
    if (speakingMsgId === msg.id || ttsLoadingId === msg.id) {
      stopTts();
      return;
    }
    stopTts();
    const cleanedText = prepareTextForTts(msg.content);
    if (!cleanedText) {
      setVoiceError('本条回复没有可朗读的正文内容');
      return;
    }

    setTtsLoadingId(msg.id);
    setVoiceError(null);

    const ctrl = new AbortController();
    ttsAbortRef.current = ctrl;

    let player: PcmStreamPlayer;
    try {
      player = createPcmStreamPlayer({
        onFirstAudio: () => {
          if (ctrl.signal.aborted) return;
          setTtsLoadingId(null);
          setSpeakingMsgId(msg.id);
        },
        onEnded: () => {
          if (pcmPlayerRef.current === player) {
            pcmPlayerRef.current = null;
            setSpeakingMsgId(null);
            setTtsLoadingId(null);
          }
        },
      });
      pcmPlayerRef.current = player;
    } catch {
      setTtsLoadingId(null);
      setVoiceError('当前浏览器不支持 Web Audio 语音播放');
      return;
    }

    try {
      const totalBytes = await streamCopilotSpeechPcm(
        cleanedText,
        ttsVoice,
        (chunk) => {
          if (!ctrl.signal.aborted) player.pushBytes(chunk);
        },
        ctrl.signal,
        25_000,
      );
      if (ctrl.signal.aborted) return;
      if (totalBytes < 2) {
        setVoiceError('DeepSeek 未返回有效语音音频，请稍后重试');
        stopTts();
        return;
      }
      await player.finish();
    } catch (err) {
      if (!ctrl.signal.aborted) {
        setVoiceError((err as Error).message || 'DeepSeek 语音合成失败');
      }
      stopTts();
    }
  };

  // Human-in-the-loop Mac mini task dispatch via server-signed POST /api/copilot/dispatch (fixes R4-1)
  const handleDispatchProposal = async (prop: CopilotActionProposal) => {
    setDispatchState((prev) => ({ ...prev, [prop.proposal_id]: { state: 'busy' } }));
    try {
      const res = await dispatchSignedProposal(prop);
      if (res.kind === 'sweep') {
        setDispatchState((prev) => ({
          ...prev,
          [prop.proposal_id]: {
            state: 'done',
            detail: `已派发参数扫描 ${res.sweep_id}（共 ${res.count} 项），Mac mini 约 30 秒内自动开跑`,
            jobId: res.job_ids?.[0],
          },
        }));
      } else {
        setDispatchState((prev) => ({
          ...prev,
          [prop.proposal_id]: {
            state: 'done',
            detail: `已派发回测 ${res.job?.job_id}，Mac mini 约 30 秒内自动开跑`,
            jobId: res.job?.job_id,
          },
        }));
      }
      onDispatched?.();
    } catch (err) {
      setDispatchState((prev) => ({
        ...prev,
        [prop.proposal_id]: {
          state: 'error',
          detail: (err as Error).message || '派发失败',
        },
      }));
    }
  };

  const handleCopy = async (msg: ChatMessage) => {
    try {
      await navigator.clipboard.writeText(msg.content);
      setCopiedId(msg.id);
      window.setTimeout(() => setCopiedId(null), 1600);
    } catch {
      // ignore
    }
  };

  if (!open) return null;

  const quickPrompts = getQuickPrompts(pageContext.view);
  const canChat = Boolean(status?.configured && status?.authenticated && !demoMode);

  return (
    <div className="copilot-backdrop" onClick={onClose} role="presentation">
      <aside
        className={`copilot-drawer ${wide ? 'wide' : ''}`}
        onClick={(e) => e.stopPropagation()}
        aria-label="DeepSeek 量化分析副驾"
      >
        {/* Header */}
        <div className="copilot-header">
          <div className="copilot-title-row">
            <div className="copilot-title">
              <Sparkles size={15} style={{ color: 'var(--accent)' }} />
              <span>DeepSeek 副驾</span>
              <span className="badge badge-info mono">
                {model === 'deepseek-v4-pro' ? 'V4-Pro' : 'Flash'}
              </span>
            </div>
            <div className="copilot-header-actions">
              <button
                type="button"
                className="btn btn-sm copilot-icon-btn hide-mobile"
                onClick={() => setWide((w) => !w)}
                title={wide ? '恢复标准宽度' : '展开宽屏研报视图'}
              >
                {wide ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
              </button>
              {messages.length > 0 && (
                <button
                  type="button"
                  className="btn btn-sm copilot-icon-btn"
                  onClick={() => {
                    stopTts();
                    setMessages([]);
                  }}
                  title="清空当前对话"
                >
                  <Trash2 size={13} />
                </button>
              )}
              {status?.authenticated && status.auth_mode === 'passphrase' && (
                <button
                  type="button"
                  className="btn btn-sm copilot-icon-btn"
                  onClick={handleLogout}
                  title="锁定副驾会话并吊销已签发 Cookie"
                >
                  <LogOut size={13} />
                </button>
              )}
              <button
                type="button"
                className="btn btn-sm copilot-icon-btn"
                onClick={onClose}
                title="关闭 (Esc)"
                aria-label="关闭副驾"
              >
                <X size={15} />
              </button>
            </div>
          </div>

          {/* Controls strip: Model / Thinking / Web Search / TTS Voice / Quota */}
          <div className="copilot-controls">
            <div className="copilot-seg">
              <button
                type="button"
                className={`copilot-seg-btn ${model === 'deepseek-v4-pro' ? 'active' : ''}`}
                onClick={() => setModel('deepseek-v4-pro')}
                disabled={streaming}
                title="默认旗舰 DeepSeek-V4-Pro"
              >
                V4-Pro
              </button>
              <button
                type="button"
                className={`copilot-seg-btn ${model === 'deepseek-flash' ? 'active' : ''}`}
                onClick={() => setModel('deepseek-flash')}
                disabled={streaming}
                title="极速低成本 DeepSeek-V4.1-Flash"
              >
                Flash
              </button>
            </div>

            <button
              type="button"
              className={`copilot-pill-toggle ${thinking ? 'on' : ''}`}
              onClick={() => setThinking((v) => !v)}
              disabled={streaming}
              title="开启/关闭 DeepSeek 深度思考模式"
            >
              <Brain size={12} />
              深度思考
            </button>

            <button
              type="button"
              className={`copilot-pill-toggle ${webSearch ? 'on' : ''}`}
              onClick={() => setWebSearch((v) => !v)}
              disabled={streaming}
              title="开启/关闭 DeepSeek 官方联网搜索与网页抓取"
            >
              <Globe size={12} />
              联网
            </button>

            <button
              type="button"
              className="copilot-pill-toggle"
              onClick={() => setTtsVoice((v) => (v === 'stella' ? 'tide' : 'stella'))}
              title="切换 DeepSeek 官方语音朗读音色（Stella 女声 / Tide 男声）"
            >
              <Volume2 size={12} />
              {ttsVoice === 'stella' ? 'Stella' : 'Tide'}
            </button>

            {status?.quota && (
              <span className="copilot-quota mono" title="今日已用次数与估算费用（按北京时间重置）">
                {status.quota.req_count}/{status.quota.max_requests} · ¥{status.quota.est_cny.toFixed(2)}
              </span>
            )}
          </div>

          {/* Page Context & Strict Per-Portfolio Real Snapshot Opt-in Bar (R5-1) */}
          <div className="copilot-context-bar">
            <span className="copilot-ctx-chip">
              当前视角：{VIEW_LABELS[pageContext.view]}
              {pageContext.portfolio_id && (pageContext.view === 'today' || pageContext.view === 'paper')
                ? ` · ${shortPidLabel(pageContext.portfolio_id)}`
                : ''}
              {pageContext.job_id && pageContext.view === 'detail'
                ? ` · ${pageContext.job_id.slice(0, 14)}`
                : ''}
              {pageContext.compare_ids && pageContext.compare_ids.length > 0 && pageContext.view === 'compare'
                ? ` · ${pageContext.compare_ids.length}项`
                : ''}
            </span>
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
              {!pageContext.portfolio_id && allSavedSnapshots.length > 1 && (
                <select
                  className="input"
                  style={{ fontSize: 11, padding: '2px 5px', height: 22 }}
                  value={snapshotPidOverride}
                  onChange={(e) => setSnapshotPidOverride(e.target.value)}
                  aria-label="选择实盘快照对应组合"
                >
                  <option value="">选组合快照...</option>
                  {allSavedSnapshots.map((s) => (
                    <option key={s.portfolio_id} value={s.portfolio_id}>
                      {shortPidLabel(s.portfolio_id)}
                    </option>
                  ))}
                </select>
              )}
              <label
                className={`copilot-real-toggle ${!localRealSnapshot ? 'disabled' : ''}`}
                title={
                  localRealSnapshot
                    ? `组合 ${localRealSnapshot.portfolio_id} 本机快照（${localRealSnapshot.holdings.length}只持仓，现金 ¥${Math.round(localRealSnapshot.cash).toLocaleString()}），勾选后仅随本次请求发送，绝不落库`
                    : targetSnapshotPid
                      ? `组合 ${shortPidLabel(targetSnapshotPid)} 暂无本机实盘快照（可在模拟盘「实盘持仓对账器」录入）`
                      : '请先选择组合或在模拟盘「实盘持仓对账器」录入本机实盘持仓'
                }
              >
                <input
                  type="checkbox"
                  checked={attachReal && Boolean(localRealSnapshot)}
                  disabled={!localRealSnapshot}
                  onChange={(e) => setAttachReal(e.target.checked)}
                />
                <span>
                  附带实盘
                  {localRealSnapshot
                    ? ` [${shortPidLabel(localRealSnapshot.portfolio_id)} ${localRealSnapshot.holdings.length}只/¥${Math.round(localRealSnapshot.cash / 1000)}k]`
                    : ' (无快照)'}
                </span>
              </label>
            </div>
          </div>
        </div>

        {/* Body */}
        <div className="copilot-body" ref={scrollRef}>
          {demoMode ? (
            <div className="copilot-gate-card">
              <AlertTriangle size={20} style={{ color: 'var(--state-warn)' }} />
              <h4>演示模式已禁用 DeepSeek 副驾</h4>
              <p>移除 URL 中的 <code>?demo=1</code> 后即可连接真实量化数据与 DeepSeek API。</p>
            </div>
          ) : statusLoading && !status ? (
            <div className="copilot-gate-card">
              <span className="mono">正在检查 DeepSeek 副驾状态...</span>
            </div>
          ) : statusError ? (
            <div className="copilot-gate-card">
              <AlertTriangle size={20} style={{ color: 'var(--state-error)' }} />
              <h4>副驾状态读取失败</h4>
              <p>{statusError}</p>
              <button type="button" className="btn btn-sm" onClick={refreshStatus}>
                重试
              </button>
            </div>
          ) : !status?.configured || status.auth_mode === 'unconfigured' ? (
            <div className="copilot-gate-card">
              <Lock size={22} style={{ color: 'var(--accent)' }} />
              <h4>尚需完成两步密钥配置（防公网裸奔保护已生效）</h4>
              <p>
                为防止你的付费 DeepSeek Key 被公网匿名刷费，主站免登录模式下必须同时配置以下两个密钥：
              </p>
              <pre className="copilot-code-block mono">
                <code>{`# 方式 A：在 GitHub Repo → Settings → Secrets 添加（自动同步）：\nDEEPSEEK_API_KEY      = sk-...\nCOPILOT_PASSPHRASE    = 你自定义的解锁口令\n\n# 方式 B：或在本地 worker/ 目录执行：\nnpx wrangler secret put DEEPSEEK_API_KEY\nnpx wrangler secret put COPILOT_PASSPHRASE`}</code>
              </pre>
              <button type="button" className="btn btn-sm btn-primary" onClick={refreshStatus}>
                配置完成后点此刷新检查
              </button>
            </div>
          ) : !status.authenticated ? (
            <form className="copilot-gate-card" onSubmit={handleLogin}>
              <Lock size={22} style={{ color: 'var(--accent)' }} />
              <h4>解锁 DeepSeek V4-Pro 量化副驾</h4>
              <p>输入你设定的专属口令，解锁后本设备 30 天免重复输入（HttpOnly 加密会话）。</p>
              <input
                type="password"
                className="input copilot-pass-input"
                placeholder="输入副驾解锁口令..."
                value={passphrase}
                onChange={(e) => setPassphrase(e.target.value)}
                autoComplete="current-password"
              />
              {authErr && <div className="copilot-err-inline">{authErr}</div>}
              <button type="submit" className="btn btn-primary" disabled={authBusy || !passphrase.trim()}>
                {authBusy ? '校验中...' : '解锁进入'}
              </button>
            </form>
          ) : (
            <>
              {messages.length === 0 && (
                <div className="copilot-welcome">
                  <div className="copilot-welcome-head">
                    <Bot size={18} style={{ color: 'var(--accent)' }} />
                    <div>
                      <div className="copilot-welcome-title">
                        DeepSeek V4-Pro · 你的量化数据实时分析助手
                      </div>
                      <div className="copilot-welcome-sub">
                        只读锚定今日分时 / 模拟盘 / 历史回测（服务端硬隔离 2026 封存箱） · 支持 DeepSeek 官方联网、语音转文字与朗读、以及服务端签名确认派发 Mac mini 任务
                      </div>
                    </div>
                  </div>
                  <div className="copilot-quick-grid">
                    {quickPrompts.map((q) => (
                      <button
                        key={q}
                        type="button"
                        className="copilot-quick-btn"
                        onClick={() => void handleSend(q)}
                      >
                        <span>{q}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((msg) => (
                <div key={msg.id} className={`copilot-msg copilot-msg-${msg.role}`}>
                  {msg.role === 'user' ? (
                    <div className="copilot-bubble-user">{msg.content}</div>
                  ) : (
                    <div className="copilot-bubble-ai">
                      {/* Evidence Pills */}
                      {msg.evidences && msg.evidences.length > 0 && (
                        <div className="copilot-evidence-row">
                          {msg.evidences.map((ev) => (
                            <button
                              key={`${msg.id}-${ev.id}`}
                              type="button"
                              className={`copilot-ev-pill ${activeEvidence?.ev.id === ev.id && activeEvidence?.msgId === msg.id ? 'active' : ''}`}
                              onClick={() =>
                                setActiveEvidence((cur) =>
                                  cur && cur.msgId === msg.id && cur.ev.id === ev.id
                                    ? null
                                    : { msgId: msg.id, ev },
                                )
                              }
                              title={`${ev.summary} (${ev.as_of})`}
                            >
                              <span className="mono">[{ev.id}]</span> {ev.label}
                            </button>
                          ))}
                        </div>
                      )}

                      {/* Expanded Evidence Inspector */}
                      {activeEvidence && activeEvidence.msgId === msg.id && (
                        <div className="copilot-ev-detail">
                          <div className="copilot-ev-detail-head">
                            <strong>
                              [{activeEvidence.ev.id}] {activeEvidence.ev.label}
                            </strong>
                            <span className="mono">{activeEvidence.ev.as_of}</span>
                          </div>
                          <div className="copilot-ev-detail-meta">
                            来源：{activeEvidence.ev.source} · {activeEvidence.ev.summary}
                          </div>
                          {activeEvidence.ev.links && activeEvidence.ev.links.length > 0 && (
                            <div className="copilot-ev-links">
                              {activeEvidence.ev.links.map((lk, idx) => (
                                <a
                                  key={idx}
                                  href={lk.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="copilot-link"
                                >
                                  {lk.title} {lk.site ? `(${lk.site})` : ''}
                                  <ExternalLink size={10} style={{ marginLeft: 3 }} />
                                </a>
                              ))}
                            </div>
                          )}
                          <div className="copilot-ev-detail-actions">
                            {activeEvidence.ev.jump_view && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                onClick={() => {
                                  if (activeEvidence.ev.jump_view === 'detail' && activeEvidence.ev.jump_id) {
                                    onSelectJob(activeEvidence.ev.jump_id);
                                  } else if (activeEvidence.ev.jump_view) {
                                    onNavigateView(activeEvidence.ev.jump_view);
                                  }
                                }}
                              >
                                跳转到对应视图
                              </button>
                            )}
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setActiveEvidence(null)}
                            >
                              收起
                            </button>
                          </div>
                        </div>
                      )}

                      {/* Collapsible Thinking / Reasoning Content */}
                      {msg.reasoning && (
                        <div className="copilot-reasoning-box">
                          <button
                            type="button"
                            className="copilot-reasoning-toggle"
                            onClick={() =>
                              setOpenReasoning((prev) => ({
                                ...prev,
                                [msg.id]: !prev[msg.id],
                              }))
                            }
                          >
                            {openReasoning[msg.id] ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                            <Brain size={12} />
                            <span>
                              深度思考过程（{msg.reasoning.length} 字）
                            </span>
                          </button>
                          {openReasoning[msg.id] && (
                            <div className="copilot-reasoning-content">{msg.reasoning}</div>
                          )}
                        </div>
                      )}

                      {/* Live Status */}
                      {msg.streaming && msg.statusLabel && (
                        <div className="copilot-status-line">
                          <span className="copilot-pulse-dot" />
                          <span>{msg.statusLabel}</span>
                        </div>
                      )}

                      {/* Main Markdown Content */}
                      {msg.content && <SafeMarkdown text={msg.content} wide={wide} />}

                      {/* Human-in-the-Loop Server-Signed Mac mini Task Proposals */}
                      {msg.proposals && msg.proposals.length > 0 && (
                        <div className="copilot-proposals">
                          {msg.proposals.map((prop) => {
                            const ds = dispatchState[prop.proposal_id] || { state: 'idle' };
                            const p = prop.payload as Record<string, any>;
                            return (
                              <div key={prop.proposal_id} className="copilot-proposal-card">
                                <div className="copilot-proposal-head">
                                  <span className="badge badge-info">
                                    {prop.kind === 'sweep'
                                      ? `参数扫描 · ${prop.point_count} 项`
                                      : '单次回测'}
                                  </span>
                                  <strong>{prop.title}</strong>
                                </div>
                                <div className="copilot-proposal-meta mono">
                                  <div>策略：{String(p.strategy || '-')}</div>
                                  <div>
                                    区间：{String(p.start_date || '-')} ~ {String(p.end_date || '-')} · 资金 ¥
                                    {Number(p.initial_cash || 0).toLocaleString()}
                                  </div>
                                  {prop.kind === 'sweep' && p.axis_x && (
                                    <div>
                                      X 轴：{p.axis_x.key} = {JSON.stringify(p.axis_x.values)}
                                      {p.axis_y ? ` | Y 轴：${p.axis_y.key} = ${JSON.stringify(p.axis_y.values)}` : ''}
                                    </div>
                                  )}
                                  {prop.kind === 'job' &&
                                    p.params_override &&
                                    Object.keys(p.params_override).length > 0 && (
                                      <div>参数覆盖：{JSON.stringify(p.params_override)}</div>
                                    )}
                                  {p.notes && <div>备注：{String(p.notes)}</div>}
                                </div>
                                <div className="copilot-proposal-actions">
                                  {ds.state === 'done' ? (
                                    <div className="copilot-proposal-done">
                                      <CheckCircle2 size={14} style={{ color: 'var(--state-ok)' }} />
                                      <span>{ds.detail}</span>
                                      {ds.jobId && (
                                        <button
                                          type="button"
                                          className="btn btn-sm"
                                          onClick={() => onSelectJob(ds.jobId!)}
                                        >
                                          查看任务
                                        </button>
                                      )}
                                    </div>
                                  ) : (
                                    <>
                                      <button
                                        type="button"
                                        className="btn btn-primary btn-sm"
                                        disabled={ds.state === 'busy'}
                                        onClick={() => void handleDispatchProposal(prop)}
                                      >
                                        <Play size={12} />
                                        {ds.state === 'busy'
                                          ? '正在校验签名并派发...'
                                          : `确认派发到 Mac mini (${prop.point_count}项)`}
                                      </button>
                                      {ds.state === 'error' && (
                                        <span className="copilot-err-inline">{ds.detail}</span>
                                      )}
                                    </>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}

                      {/* Error */}
                      {msg.error && (
                        <div className="copilot-err-inline">
                          <AlertTriangle size={13} style={{ flexShrink: 0 }} />
                          <span>{msg.error}</span>
                        </div>
                      )}

                      {/* Footer: Verify + TTS Read Aloud + Copy + Token/Cost Usage */}
                      {!msg.streaming && msg.content && (
                        <div className="copilot-msg-footer">
                          <div className="copilot-msg-tools">
                            <button
                              type="button"
                              className={`copilot-mini-btn ${speakingMsgId === msg.id || ttsLoadingId === msg.id ? 'active' : ''}`}
                              onClick={() => void handleToggleSpeak(msg)}
                              title={
                                speakingMsgId === msg.id || ttsLoadingId === msg.id
                                  ? '点击停止朗读'
                                  : '使用 DeepSeek 官方实时语音流朗读'
                              }
                            >
                              {speakingMsgId === msg.id ? (
                                <>
                                  <VolumeX size={12} /> 停止朗读
                                </>
                              ) : ttsLoadingId === msg.id ? (
                                <>
                                  <VolumeX size={12} /> 连接中(点此取消)
                                </>
                              ) : (
                                <>
                                  <Volume2 size={12} /> 朗读
                                </>
                              )}
                            </button>

                            <button
                              type="button"
                              className="copilot-mini-btn"
                              onClick={() => void handleCopy(msg)}
                            >
                              {copiedId === msg.id ? <Check size={12} /> : <Copy size={12} />}
                              {copiedId === msg.id ? '已复制' : '复制'}
                            </button>

                            {msg.verify && msg.verify.has_internal_evidence === false ? (
                              <span
                                className="copilot-verify-warn"
                                title="本条回答未调用内部量化工具，数字未经内部事实包核对"
                              >
                                <AlertTriangle size={12} /> 未引用内部数据证据
                              </span>
                            ) : msg.verify && msg.verify.checked_count > 0 ? (
                              msg.verify.unverified_numbers.length === 0 ? (
                                <span
                                  className="copilot-verify-ok"
                                  title={`已自动抽查 ${msg.verify.checked_count} 个百分比数字与内部事实包一致`}
                                >
                                  <ShieldCheck size={12} /> 百分比抽查通过
                                </span>
                              ) : (
                                <span
                                  className="copilot-verify-warn"
                                  title={`以下百分比未在内部工具事实包中直接找到：${msg.verify.unverified_numbers.join(', ')}`}
                                >
                                  <AlertTriangle size={12} /> 未匹配: {msg.verify.unverified_numbers.slice(0, 3).join(', ')}
                                </span>
                              )
                            ) : null}
                          </div>

                          {msg.usage && (
                            <div className="copilot-usage-line mono">
                              {msg.usage.prompt_tokens + msg.usage.completion_tokens} tok
                              {msg.usage.cache_hit_tokens > 0
                                ? ` (缓存命中 ${Math.round((msg.usage.cache_hit_tokens / Math.max(1, msg.usage.prompt_tokens)) * 100)}%)`
                                : ''}
                              {msg.usage.web_searches > 0 ? ` · 联网×${msg.usage.web_searches}` : ''}
                              {' · '}¥{msg.usage.est_cny.toFixed(3)}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </>
          )}
        </div>

        {/* Input Composer */}
        {canChat && (
          <div className="copilot-composer">
            {voiceError && (
              <div className="copilot-err-inline" style={{ marginBottom: 6 }}>
                <AlertTriangle size={13} />
                <span>{voiceError}</span>
              </div>
            )}
            {recording && (
              <div className="copilot-recording-bar">
                <span className="copilot-rec-dot" />
                <span className="mono">
                  录音中 {String(Math.floor(recordSec / 60)).padStart(2, '0')}:
                  {String(recordSec % 60).padStart(2, '0')} · 再次点击麦克风转文字
                </span>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={handleCancelVoiceRecord}
                >
                  取消
                </button>
              </div>
            )}
            <div className="copilot-input-row">
              <button
                type="button"
                className={`btn btn-sm copilot-mic-btn ${recording ? 'recording' : ''}`}
                onClick={() => void handleToggleVoiceRecord()}
                disabled={streaming || asrBusy}
                title="DeepSeek 官方语音转文字（ASR）"
                aria-label="语音输入"
              >
                <Mic size={16} />
              </button>
              <textarea
                className="copilot-textarea"
                rows={1}
                placeholder={
                  asrBusy
                    ? 'DeepSeek 正在将语音转为文字...'
                    : '问今日分时、模拟盘体检、回测诊断、联网资讯，或让它提案发任务给 Mac mini...'
                }
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
                disabled={streaming || asrBusy}
              />
              {streaming ? (
                <button
                  type="button"
                  className="btn btn-sm copilot-stop-btn"
                  onClick={handleStopStream}
                  title="停止生成并中止上游计费"
                >
                  <Square size={14} />
                </button>
              ) : (
                <button
                  type="button"
                  className="btn btn-primary btn-sm copilot-send-btn"
                  onClick={() => void handleSend()}
                  disabled={!inputText.trim() || asrBusy}
                  aria-label="发送"
                >
                  <Send size={15} />
                </button>
              )}
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
