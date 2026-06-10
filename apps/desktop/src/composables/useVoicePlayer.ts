import { ref } from 'vue'
import { apiBaseUrl } from '@/config'
import {
  fetchVoiceConfig,
  synthesizeVoice,
  synthesizeVoiceStream,
  type VoicePublicConfig,
} from '@/api/client'

/** 当前正在朗读（合成或播放）的助手消息 id。 */
const speakingMessageId = ref<string | null>(null)
const synthesizing = ref(false)
const speakError = ref('')
const failedSpeakMessageId = ref<string | null>(null)
let playGeneration = 0
let currentAudio: HTMLAudioElement | null = null
let abortController: AbortController | null = null
let streamGateTimer: ReturnType<typeof setTimeout> | null = null
let streamChunkFlushTimer: ReturnType<typeof setTimeout> | null = null
let voiceConfigCache: VoicePublicConfig | null = null

/** Web Audio API 上下文，惰性初始化 */
let audioCtx: AudioContext | null = null
/** 当前已调度的所有 AudioBufferSourceNode */
const scheduledSources = new Set<AudioBufferSourceNode>()

function getAudioContext(): AudioContext {
  if (!audioCtx) {
    audioCtx = new AudioContext()
  }
  return audioCtx
}

async function ensureAudioContextReady(): Promise<AudioContext> {
  const ctx = getAudioContext()
  if (ctx.state === 'suspended') {
    await ctx.resume()
  }
  return ctx
}

function stopAllSources() {
  for (const src of scheduledSources) {
    try { src.stop() } catch { /* 可能已停止 */ }
    try { src.disconnect() } catch { /* 可能已断开 */ }
  }
  scheduledSources.clear()
}

function resolveMediaUrl(path: string): string {
  return path.startsWith('http') ? path : `${apiBaseUrl}${path}`
}

function clearStreamGateTimer() {
  if (streamGateTimer) {
    clearTimeout(streamGateTimer)
    streamGateTimer = null
  }
}

function clearStreamChunkFlushTimer() {
  if (streamChunkFlushTimer) {
    clearTimeout(streamChunkFlushTimer)
    streamChunkFlushTimer = null
  }
}

function stopPlayback() {
  playGeneration += 1
  clearStreamGateTimer()
  clearStreamChunkFlushTimer()
  abortController?.abort()
  abortController = null
  stopAllSources()
  if (currentAudio) {
    currentAudio.pause()
    currentAudio.src = ''
    currentAudio = null
  }
  speakingMessageId.value = null
  synthesizing.value = false
  failedSpeakMessageId.value = null
}

async function loadVoiceConfig(): Promise<VoicePublicConfig> {
  if (!voiceConfigCache) {
    voiceConfigCache = await fetchVoiceConfig()
  }
  return voiceConfigCache
}

export function invalidateVoiceConfigCache() {
  voiceConfigCache = null
}

function isQwenTtsProvider(provider: string): boolean {
  const p = provider.toLowerCase()
  return p === 'qwen-tts' || p === 'qwen_tts' || p === 'aliyun-qwen-tts'
}

function isQwenTtsRealtimeProvider(provider: string): boolean {
  const p = provider.toLowerCase()
  return p === 'qwen-tts-realtime' || p === 'qwen_tts_realtime' || p === 'aliyun-qwen-tts-realtime'
}

async function decodeVoiceChunk(
  blob: Blob,
  format: string,
  sampleRate: number,
  ctx: AudioContext,
): Promise<AudioBuffer> {
  const fmt = format.toLowerCase()
  const arrayBuf = await blob.arrayBuffer()
  if (fmt === 'pcm') {
    const samples = new Int16Array(arrayBuf)
    const audioBuf = ctx.createBuffer(1, samples.length, sampleRate)
    const channel = audioBuf.getChannelData(0)
    for (let i = 0; i < samples.length; i++) {
      channel[i] = samples[i] / 32768
    }
    return audioBuf
  }
  return ctx.decodeAudioData(arrayBuf)
}

function playBlob(blob: Blob, generation: number): Promise<void> {
  return new Promise((resolve, reject) => {
    if (generation !== playGeneration) {
      resolve()
      return
    }
    ensureAudioContextReady()
      .then(ctx =>
        blob.arrayBuffer()
      .then(buf => ctx.decodeAudioData(buf))
      .then(audioBuf => {
        if (generation !== playGeneration) { resolve(); return }
        const source = ctx.createBufferSource()
        source.buffer = audioBuf
        source.connect(ctx.destination)
        scheduledSources.add(source)
        source.onended = () => {
          scheduledSources.delete(source)
          resolve()
        }
        source.start()
      })
      )
      .catch(reject)
  })
}

function playOne(url: string, generation: number): Promise<void> {
  return new Promise((resolve, reject) => {
    if (generation !== playGeneration) {
      resolve()
      return
    }
    ensureAudioContextReady()
      .then(ctx =>
        fetch(resolveMediaUrl(url))
      .then(res => res.arrayBuffer())
      .then(buf => ctx.decodeAudioData(buf))
      .then(audioBuf => {
        if (generation !== playGeneration) { resolve(); return }
        const source = ctx.createBufferSource()
        source.buffer = audioBuf
        source.connect(ctx.destination)
        scheduledSources.add(source)
        source.onended = () => {
          scheduledSources.delete(source)
          resolve()
        }
        source.start()
      })
      )
      .catch(reject)
  })
}

async function speakBatch(text: string, generation: number): Promise<void> {
  const { segments } = await synthesizeVoice(text)
  if (generation !== playGeneration) return
  if (!segments.length) throw new Error('未生成语音片段')
  synthesizing.value = false
  for (const url of segments) {
    if (generation !== playGeneration) return
    await playOne(url, generation)
  }
}

async function speakStream(
  text: string,
  generation: number,
  bufferMs: number,
  cfg: VoicePublicConfig,
): Promise<void> {
  abortController = new AbortController()
  const queue: Blob[] = []
  const pendingParts: Blob[] = []
  let processing = false
  let streamError: Error | null = null
  let gateOpen = bufferMs <= 0
  let firstChunkAt = 0
  let pendingBytes = 0
  let pendingSince = 0
  let streamSampleRate = 24000
  let streamChunkFormat = (cfg.streamFormat || cfg.common?.streamFormat || 'wav').toLowerCase()
  let receivedChunks = 0

  const ctx = await ensureAudioContextReady()
  // 全局时间线指针：记录已调度到的播放时刻
  let scheduledUntil = ctx.currentTime
  const provider = (cfg.provider || '').toLowerCase()
  const format = (cfg.streamFormat || cfg.common?.streamFormat || 'wav').toLowerCase()
  const shouldCoalesceSmallChunks =
    format === 'mp3' &&
    (provider === 'xfyun-super' || provider === 'xfyun_super' || provider === 'spark-super-tts' ||
      provider === 'xfyun' || provider === 'spark-tts' || provider === 'iflytek')
  const minCoalesceBytes = shouldCoalesceSmallChunks ? 48 * 1024 : 0
  const minCoalesceChunks = shouldCoalesceSmallChunks ? 4 : 1
  const maxCoalesceWaitMs = shouldCoalesceSmallChunks ? 160 : 0

  const flushPending = () => {
    if (!pendingParts.length) return
    queue.push(new Blob(pendingParts, { type: `audio/${format === 'mp3' ? 'mpeg' : format}` }))
    pendingParts.length = 0
    pendingBytes = 0
    pendingSince = 0
  }

  const schedulePendingFlush = () => {
    if (!shouldCoalesceSmallChunks || !pendingParts.length || !pendingSince) return
    const remaining = maxCoalesceWaitMs - (Date.now() - pendingSince)
    if (remaining <= 0) {
      flushPending()
      return
    }
    clearStreamChunkFlushTimer()
    streamChunkFlushTimer = setTimeout(() => {
      if (generation !== playGeneration) return
      flushPending()
      if (gateOpen) void processNext()
    }, remaining)
  }

  const processNext = async () => {
    if (processing || !gateOpen) return
    processing = true
    synthesizing.value = false

    try {
      while (queue.length && generation === playGeneration && !streamError) {
        const blob = queue.shift()!
        const audioBuf = await decodeVoiceChunk(blob, streamChunkFormat, streamSampleRate, ctx)

        if (generation !== playGeneration) return

        const source = ctx.createBufferSource()
        source.buffer = audioBuf
        source.connect(ctx.destination)

        // 动态追加到时间线末尾，避免微间隙
        const startTime = Math.max(ctx.currentTime, scheduledUntil)
        source.start(startTime)
        scheduledUntil = startTime + audioBuf.duration
        scheduledSources.add(source)

        source.onended = () => {
          scheduledSources.delete(source)
        }
      }
    } catch (e) {
      streamError = e instanceof Error ? e : new Error('音频解码/播放失败')
    } finally {
      processing = false
      if (queue.length && generation === playGeneration && !streamError) {
        void processNext()
      }
    }
  }

  const openGateAndDrain = () => {
    if (gateOpen || generation !== playGeneration) return
    gateOpen = true
    clearStreamGateTimer()
    void processNext()
  }

  const scheduleGate = () => {
    if (gateOpen || !firstChunkAt) return
    const remaining = bufferMs - (Date.now() - firstChunkAt)
    if (remaining <= 0) {
      openGateAndDrain()
      return
    }
    clearStreamGateTimer()
    streamGateTimer = setTimeout(openGateAndDrain, remaining)
  }

  const onFirstChunk = () => {
    if (firstChunkAt) return
    firstChunkAt = Date.now()
    if (bufferMs > 0) scheduleGate()
    else openGateAndDrain()
  }

  const enqueueChunk = (blob: Blob) => {
    if (!shouldCoalesceSmallChunks) {
      queue.push(blob)
      return
    }
    if (!pendingParts.length) pendingSince = Date.now()
    pendingParts.push(blob)
    pendingBytes += blob.size
    if (pendingParts.length >= minCoalesceChunks || pendingBytes >= minCoalesceBytes) {
      flushPending()
      return
    }
    schedulePendingFlush()
  }

  try {
    await synthesizeVoiceStream(
      text,
      {
        onStart: (meta) => {
          if (meta.sample_rate) streamSampleRate = meta.sample_rate
          if (meta.format) streamChunkFormat = meta.format.toLowerCase()
        },
        onChunk: async (_index, blob) => {
          if (generation !== playGeneration) return
          receivedChunks += 1
          enqueueChunk(blob)
          onFirstChunk()
          if (gateOpen) void processNext()
        },
        onError: (message) => {
          streamError = new Error(message)
        },
      },
      abortController.signal,
    )
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') return
    throw e
  } finally {
    clearStreamGateTimer()
    clearStreamChunkFlushTimer()
    flushPending()
    if (!gateOpen && queue.length) {
      openGateAndDrain()
    }
  }

  while ((queue.length || processing) && generation === playGeneration && !streamError) {
    await new Promise((r) => setTimeout(r, 40))
  }
  if (receivedChunks === 0 && generation === playGeneration) {
    throw new Error('语音服务未返回音频数据，请检查 voice 配置与 API Key。')
  }
  if (streamError) throw streamError
}

/**
 * 朗读助手正文。流式模式默认预缓冲数秒再播，减轻块间卡顿。
 */
export async function speakAssistantText(
  text: string,
  messageId: string,
): Promise<void> {
  const content = text.trim()
  if (!content) return

  stopPlayback()
  const generation = playGeneration
  speakingMessageId.value = messageId
  synthesizing.value = true
  speakError.value = ''
  failedSpeakMessageId.value = null

  // 须在用户点击的同一手势链里唤醒 AudioContext，否则异步 SSE 回来后可能无声。
  await ensureAudioContextReady()

  try {
    const cfg = await loadVoiceConfig()
    const useStream =
      cfg.streamEnabled &&
      cfg.mode !== 'batch' &&
      cfg.provider !== 'openai'

    if (useStream) {
      const provider = (cfg.provider || '').toLowerCase()
      const streamFormat = (cfg.streamFormat || cfg.common?.streamFormat || 'wav').toLowerCase()
      const isQwenFamily = isQwenTtsProvider(provider) || isQwenTtsRealtimeProvider(provider)
      const defaultBufferSeconds =
        isQwenFamily
          ? (streamFormat === 'wav' || streamFormat === 'pcm' ? 0.35 : 1.2)
          : 3
      const configuredBufferSeconds = cfg.streamBufferSeconds ?? defaultBufferSeconds
      const effectiveBufferSeconds =
        isQwenFamily
          ? Math.min(configuredBufferSeconds, defaultBufferSeconds)
          : configuredBufferSeconds
      const bufferMs = Math.max(0, effectiveBufferSeconds * 1000)
      await speakStream(content, generation, bufferMs, cfg)
    } else {
      await speakBatch(content, generation)
    }
  } catch (e) {
    if (generation === playGeneration) {
      if (e instanceof DOMException && e.name === 'AbortError') return
      speakError.value = e instanceof Error ? e.message : '朗读失败'
      failedSpeakMessageId.value = messageId
    }
    throw e
  } finally {
    if (generation === playGeneration) {
      speakingMessageId.value = null
      synthesizing.value = false
      currentAudio = null
      abortController = null
      clearStreamGateTimer()
      clearStreamChunkFlushTimer()
    }
  }
}

export function useVoicePlayer() {
  return {
    speakingMessageId,
    synthesizing,
    speakError,
    failedSpeakMessageId,
    speakAssistantText,
    stopPlayback,
    invalidateVoiceConfigCache,
  }
}
