/**
 * Real-time streaming 24kHz 16-bit signed mono PCM player for DeepSeek Official TTS (`format: "pcm"`).
 * Starts gapless playback as soon as the first ~200ms chunk arrives (~1s TTFA) instead of
 * blocking on `res.blob()` for the entire multi-minute audio response.
 */

const PCM_SAMPLE_RATE = 24000;
const MIN_CHUNK_BYTES = 9600; // 200ms of 24kHz 16-bit mono PCM (24000 * 2 * 0.2)

export interface PcmStreamPlayer {
  pushBytes: (chunk: Uint8Array) => void;
  finish: () => Promise<void>;
  stop: () => void;
}

/**
 * Clean Markdown/citations so DeepSeek TTS reads naturally and never hits HTTP 400 ("no readable text").
 */
export function prepareTextForTts(raw: string): string {
  return raw
    .replace(/```[\s\S]*?```/g, ' 代码块略。 ')
    .replace(/\[([^\]]+)\]\(https?:\/\/[^\s)]+\)/g, '$1')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\[E\d+\]/g, '')
    .replace(/^\s*\|?[\s:-]+\|[\s|:-]*$/gm, '')
    .replace(/\|/g, '，')
    .replace(/[#*_`>~]+/g, '')
    .replace(/\n{2,}/g, '。\n')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 3800);
}

/**
 * Create & synchronously unlock an AudioContext inside the user tap/click gesture
 * so playback starts reliably on iOS Safari, iPad Safari, macOS Safari, and Chrome.
 */
export function createPcmStreamPlayer(callbacks?: {
  onFirstAudio?: () => void;
  onEnded?: () => void;
}): PcmStreamPlayer {
  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  const ctx = new AudioCtx();
  // Synchronously resume inside click gesture
  void ctx.resume().catch(() => undefined);

  let stopped = false;
  let startedAudio = false;
  let nextPlayTime = 0;
  let pending: Uint8Array = new Uint8Array(0);
  const activeNodes = new Set<AudioBufferSourceNode>();
  let finishResolver: (() => void) | null = null;
  let streamDone = false;

  const maybeComplete = () => {
    if (streamDone && activeNodes.size === 0) {
      finishResolver?.();
      finishResolver = null;
      callbacks?.onEnded?.();
    }
  };

  const schedulePcm = (pcmBytes: Uint8Array) => {
    if (stopped || pcmBytes.byteLength < 2) return;
    const sampleCount = Math.floor(pcmBytes.byteLength / 2);
    if (sampleCount <= 0) return;

    const float32 = new Float32Array(sampleCount);
    const view = new DataView(pcmBytes.buffer, pcmBytes.byteOffset, sampleCount * 2);
    for (let i = 0; i < sampleCount; i++) {
      float32[i] = view.getInt16(i * 2, true) / 32768;
    }

    const buffer = ctx.createBuffer(1, sampleCount, PCM_SAMPLE_RATE);
    buffer.copyToChannel(float32, 0);

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(ctx.destination);

    const now = ctx.currentTime;
    if (nextPlayTime < now + 0.03) {
      nextPlayTime = now + 0.04;
    }
    const startAt = nextPlayTime;
    nextPlayTime = startAt + buffer.duration;

    activeNodes.add(src);
    src.onended = () => {
      activeNodes.delete(src);
      maybeComplete();
    };

    if (!startedAudio) {
      startedAudio = true;
      void ctx.resume().catch(() => undefined);
      callbacks?.onFirstAudio?.();
    }
    src.start(startAt);
  };

  const concatBytes = (a: Uint8Array, b: Uint8Array): Uint8Array => {
    if (a.byteLength === 0) return b;
    if (b.byteLength === 0) return a;
    const merged = new Uint8Array(a.byteLength + b.byteLength);
    merged.set(a, 0);
    merged.set(b, a.byteLength);
    return merged;
  };

  return {
    pushBytes(chunk: Uint8Array) {
      if (stopped || !chunk || chunk.byteLength === 0) return;
      pending = concatBytes(pending, chunk);
      // Schedule once we have >= 200ms (even byte boundary for 16-bit samples)
      if (pending.byteLength >= MIN_CHUNK_BYTES) {
        const evenLen = pending.byteLength & ~1;
        const toPlay = pending.subarray(0, evenLen);
        const rem = pending.subarray(evenLen);
        pending = rem.byteLength > 0 ? new Uint8Array(rem) : new Uint8Array(0);
        schedulePcm(toPlay);
      }
    },
    finish() {
      if (stopped) return Promise.resolve();
      streamDone = true;
      const evenLen = pending.byteLength & ~1;
      if (evenLen >= 2) {
        schedulePcm(pending.subarray(0, evenLen));
      }
      pending = new Uint8Array(0);
      if (activeNodes.size === 0) {
        callbacks?.onEnded?.();
        return Promise.resolve();
      }
      return new Promise<void>((resolve) => {
        finishResolver = resolve;
      });
    },
    stop() {
      if (stopped) return;
      stopped = true;
      streamDone = true;
      pending = new Uint8Array(0);
      for (const node of activeNodes) {
        try {
          node.onended = null;
          node.stop();
        } catch {
          // ignore
        }
      }
      activeNodes.clear();
      finishResolver?.();
      finishResolver = null;
      void ctx.close().catch(() => undefined);
    },
  };
}
