/**
 * Browser microphone recorder + pure-TS 16-bit mono 16kHz PCM WAV encoder.
 * DeepSeek Official ASR (`POST /v1/tools/asr`) accepts 16-bit PCM WAV or Ogg Opus.
 * Encoding via AudioContext.decodeAudioData guarantees 100% compatibility across
 * Chrome, macOS Safari, iPad Safari, and iPhone PWA (where MediaRecorder outputs MP4/WebM).
 */

export interface AudioRecorderSession {
  stopAndEncodeWav: () => Promise<{ blob: Blob; durationMs: number }>;
  cancel: () => void;
}

function encodeMonoPcm16Wav(samples: Float32Array, sampleRate: number): Blob {
  const numSamples = samples.length;
  const buffer = new ArrayBuffer(44 + numSamples * 2);
  const view = new DataView(buffer);

  const writeStr = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + numSamples * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // AudioFormat = PCM
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // ByteRate
  view.setUint16(32, 2, true); // BlockAlign
  view.setUint16(34, 16, true); // BitsPerSample
  writeStr(36, 'data');
  view.setUint32(40, numSamples * 2, true);

  let offset = 44;
  for (let i = 0; i < numSamples; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: 'audio/wav' });
}

function downsampleTo16k(
  channelData: Float32Array,
  inputSampleRate: number,
  targetRate = 16000,
): { samples: Float32Array; sampleRate: number } {
  if (inputSampleRate === targetRate || inputSampleRate < targetRate) {
    return { samples: channelData, sampleRate: inputSampleRate };
  }
  const ratio = inputSampleRate / targetRate;
  const outLen = Math.max(1, Math.floor(channelData.length / ratio));
  const out = new Float32Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(channelData.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    let cnt = 0;
    for (let j = start; j < end; j++) {
      sum += channelData[j];
      cnt += 1;
    }
    out[i] = cnt > 0 ? sum / cnt : channelData[start] ?? 0;
  }
  return { samples: out, sampleRate: targetRate };
}

export async function startWavRecording(): Promise<AudioRecorderSession> {
  if (
    typeof navigator === 'undefined' ||
    !navigator.mediaDevices ||
    typeof navigator.mediaDevices.getUserMedia !== 'function' ||
    typeof MediaRecorder === 'undefined'
  ) {
    throw new Error('当前浏览器不支持麦克风录音（需 HTTPS/localhost 及现代 Safari/Chrome）');
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
  });

  const startedAt = Date.now();
  const chunks: Blob[] = [];
  const preferredMime =
    MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : MediaRecorder.isTypeSupported('audio/mp4')
        ? 'audio/mp4'
        : '';

  const recorder = preferredMime
    ? new MediaRecorder(stream, { mimeType: preferredMime })
    : new MediaRecorder(stream);

  recorder.ondataavailable = (ev) => {
    if (ev.data && ev.data.size > 0) chunks.push(ev.data);
  };

  const cleanup = () => {
    stream.getTracks().forEach((t) => t.stop());
  };

  recorder.start(250);

  return {
    cancel() {
      try {
        if (recorder.state !== 'inactive') recorder.stop();
      } catch {
        // ignore
      }
      cleanup();
    },
    async stopAndEncodeWav() {
      const durationMs = Math.max(200, Date.now() - startedAt);
      const rawBlob = await new Promise<Blob>((resolve, reject) => {
        let settled = false;
        const finish = (fn: () => void) => {
          if (settled) return;
          settled = true;
          window.clearTimeout(timer);
          fn();
        };
        const timer = window.setTimeout(() => {
          finish(() => {
            if (chunks.length > 0) {
              resolve(new Blob(chunks, { type: recorder.mimeType || 'audio/webm' }));
            } else {
              reject(new Error('录音停止超时，请重试'));
            }
          });
        }, 3000);
        recorder.onerror = () => finish(() => reject(new Error('录音过程中发生错误')));
        recorder.onstop = () => {
          finish(() => resolve(new Blob(chunks, { type: recorder.mimeType || 'audio/webm' })));
        };
        if (recorder.state !== 'inactive') {
          recorder.stop();
        } else {
          finish(() => resolve(new Blob(chunks, { type: recorder.mimeType || 'audio/webm' })));
        }
      });
      cleanup();

      const arrBuf = await rawBlob.arrayBuffer();
      if (arrBuf.byteLength === 0) {
        throw new Error('录音数据为空，请重试');
      }
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      try {
        const decoded = await ctx.decodeAudioData(arrBuf.slice(0));
        const mono = decoded.getChannelData(0);
        const { samples, sampleRate } = downsampleTo16k(mono, decoded.sampleRate, 16000);
        const wavBlob = encodeMonoPcm16Wav(samples, sampleRate);
        return { blob: wavBlob, durationMs };
      } finally {
        await ctx.close().catch(() => undefined);
      }
    },
  };
}
