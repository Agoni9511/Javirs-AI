import { apiBaseUrl } from '@/config'

export type ChatRole = 'user' | 'assistant' | 'system'

export interface ChatPayloadMessage {
  role: ChatRole
  content: string
}

export interface ChatResult {
  reply: string
  model?: string | null
  images?: string[]
  thinking?: string[]
  thinkingEnabled?: boolean
  totalRounds?: number
  messages?: {
    id: string
    role: 'user' | 'assistant'
    content: string
    createdAt: number
    images?: string[]
  }[]
  memoryOptimized?: boolean
}

export interface ChatHistoryResult {
  totalRounds: number
  messages: NonNullable<ChatResult['messages']>
}

export interface CreateTaskResult {
  taskId: string
  status: string
}

export interface McpStatus {
  enabled: boolean
  configured: boolean
  configuredServers: string[]
  active: boolean
  connected: string[]
  toolCount: number
  tools: { name: string; server: string; mcpTool: string; description?: string }[]
  errors: Record<string, string>
  ok: boolean
}

export interface LlmPublicConfig {
  enabled: boolean
  configured: boolean
  provider: string
  baseUrl: string
  model: string
  models: string[]
  temperature: number
  maxTokens: number | null
  topP: number | null
  timeoutSeconds: number
  thinkingEnabled: boolean
  reasoningEffort: string | null
  hasSystemPrompt: boolean
}

export interface VisionPublicConfig {
  enabled: boolean
  configured: boolean
  provider: string
  baseUrl: string
  understandModel: string
  generateModel: string
  timeoutSeconds: number
  hasDescribePrompt: boolean
}

export interface VoicePublicConfig {
  enabled: boolean
  provider: string
  mode: string
  common: {
    baseUrl: string
    timeoutSeconds: number
    streamUrl: string
    streamFormat: string
    streamBufferSeconds: number
    splitText: boolean
    maxSentencesPerRequest: number
    maxCharsPerSentence: number
  }
  openai: {
    voice: string
  }
  cosyvoice2: {
    baseUrl: string
    token: string
    model: string
    mode: string
    referenceAudioId: string
    outputFormat: string
    sampleRate: number
    bitRate: number
    volume: number
    speed: number
    instruct: string
  }
  qwenTts: {
    baseUrl: string
    apiKey: string
    model: string
    voice: string
    format: string
    sampleRate: number
    volume: number
    speed: number
    pitch: number
  }
  qwenTtsRealtime?: {
    wsUrl: string
    apiKey: string
    model: string
    voice: string
    mode: string
    languageType: string
    responseFormat: string
    sampleRate: number
    speechRate: number
    volume: number
    pitchRate: number
    workspaceId: string
  }
  xfyun: {
    appId: string
    apiKey: string
    apiSecret: string
    vcn: string
    aue: string
    auf: string
    tte: string
    speed: number
    volume: number
    pitch: number
    reg: string
    rdn: string
  }
  xfyunSuper: {
    appId: string
    apiKey: string
    apiSecret: string
    vcn: string
    oralLevel: string
    sparkAssist: number
    stopSplit: number
    remain: number
    speed: number
    volume: number
    pitch: number
    bgs: number
    reg: number
    rdn: number
    rhy: number
    audio: {
      encoding: string
      sampleRate: number
      channels: number
      bitDepth: number
      frameSize: number
    }
  }
  baseUrl: string
  streamUrl: string
  streamFormat: string
  streamBufferSeconds: number
  streamEnabled: boolean
  timeoutSeconds: number
  maxSentencesPerRequest: number
  maxCharsPerSentence: number
  cosyvoice2Configured?: boolean
  cosyvoice2SynthesisConfigured?: boolean
  cosyvoice2ReferenceAudioId?: string
  qwenTtsConfigured?: boolean
  qwenTtsVoice?: string
  qwenTtsModel?: string
  qwenTtsRealtimeConfigured?: boolean
  qwenTtsRealtimeModel?: string
  qwenTtsRealtimeVoice?: string
  xfyunConfigured?: boolean
  xfyunVoice?: string
  xfyunSuperConfigured?: boolean
  xfyunSuperVoice?: string
  reachabilityChecked: boolean
  reachable: boolean | null
}

export interface CosyVoice2ReferenceAudioItem {
  id: string
  text: string
  audioName: string
  createdAt: string
}

export interface VoiceStreamHandlers {
  onStart?: (meta: { sample_rate?: number; format?: string; device?: string }) => void
  onChunk: (index: number, blob: Blob, format: string) => void | Promise<void>
  onEnd?: (meta: { chunks?: number }) => void
  onError?: (message: string) => void
}

export interface VoiceSynthesizeResult {
  segments: string[]
}

function lastUserText(messages: ChatPayloadMessage[]): string {
  for (let i = messages.length - 1; i >= 0; i--) {
    if (messages[i].role === 'user') return messages[i].content
  }
  return ''
}

function parseErrorDetail(raw: string, status: number): string {
  try {
    const j = JSON.parse(raw) as { detail?: unknown }
    if (typeof j.detail === 'string') return j.detail
    if (Array.isArray(j.detail)) {
      const parts = j.detail.map((item) => {
        const e = item as { loc?: unknown[]; msg?: string }
        const loc = Array.isArray(e.loc) ? e.loc.join('.') : ''
        return loc ? `${loc}: ${e.msg ?? ''}` : (e.msg ?? '')
      })
      const text = parts.filter(Boolean).join('; ')
      if (status === 422 && text.includes('message')) {
        return (
          `${text}\n\n` +
          '多为旧版 API 仍在运行。请关闭所有贾维斯黑窗口，再重新双击「启动贾维斯.bat」。'
        )
      }
      return text || raw
    }
  } catch {
    /* keep raw */
  }
  return raw || `HTTP ${status}`
}

export async function fetchChatHistory(): Promise<ChatHistoryResult> {
  const res = await fetch(`${apiBaseUrl}/api/chat/history`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as ChatHistoryResult
}

/** 中断对话：保留 user，服务端写入「已停止生成」 */
export async function abortChatTurn(): Promise<ChatHistoryResult> {
  const res = await fetch(`${apiBaseUrl}/api/chat/abort`, { method: 'POST' })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as ChatHistoryResult
}

const CHAT_IMAGE_TYPES = new Set([
  'image/png',
  'image/jpeg',
  'image/jpg',
  'image/pjpeg',
  'image/webp',
  'image/gif',
  'image/x-png',
])

const EXT_TO_MIME: Record<string, string> = {
  png: 'image/png',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  webp: 'image/webp',
  gif: 'image/gif',
}

const MAX_CHAT_IMAGE_BYTES = 10 * 1024 * 1024
const MAX_CHAT_IMAGES = 4

function resolveUploadMime(file: File): string {
  const t = (file.type || '').split(';')[0].trim().toLowerCase()
  if (t === 'image/jpg' || t === 'image/pjpeg' || t === 'image/x-png') {
    return t === 'image/x-png' ? 'image/png' : 'image/jpeg'
  }
  if (CHAT_IMAGE_TYPES.has(t)) {
    return t === 'image/jpg' ? 'image/jpeg' : t
  }
  const ext = file.name.split('.').pop()?.toLowerCase() ?? ''
  const fromExt = EXT_TO_MIME[ext]
  if (fromExt) return fromExt
  throw new Error(
    `不支持的图片格式（${file.name || '未命名'}）。请使用 PNG、JPEG、WebP 或 GIF。`,
  )
}

export async function uploadChatImage(file: File): Promise<string> {
  resolveUploadMime(file)
  if (file.size > MAX_CHAT_IMAGE_BYTES) {
    throw new Error('单张图片不能超过 10MB')
  }
  const form = new FormData()
  form.append('file', file, file.name || 'image.png')
  const res = await fetch(`${apiBaseUrl}/api/media/upload`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  const data = (await res.json()) as { url: string }
  return data.url
}

export { MAX_CHAT_IMAGES }

export async function postChatMessage(
  message: string,
  options?: {
    thinkingEnabled?: boolean
    images?: string[]
    signal?: AbortSignal
  },
): Promise<ChatResult> {
  const body: Record<string, unknown> = { message }
  if (options?.images?.length) {
    body.images = options.images
  }
  if (options?.thinkingEnabled !== undefined) {
    body.thinkingEnabled = options.thinkingEnabled
  }
  const res = await fetch(`${apiBaseUrl}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: options?.signal,
  })

  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }

  return (await res.json()) as ChatResult
}

export async function createTask(
  prompt: string,
  options?: { thinkingEnabled?: boolean },
): Promise<CreateTaskResult> {
  const body: Record<string, unknown> = { prompt }
  if (options?.thinkingEnabled !== undefined) {
    body.thinkingEnabled = options.thinkingEnabled
  }
  const res = await fetch(`${apiBaseUrl}/api/tasks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as CreateTaskResult
}

export async function fetchTask(taskId: string) {
  const res = await fetch(`${apiBaseUrl}/api/tasks/${taskId}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as import('@/types/task').TaskRecord
}

export async function cancelTask(taskId: string) {
  const res = await fetch(`${apiBaseUrl}/api/tasks/${taskId}/cancel`, {
    method: 'POST',
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as { taskId: string; status: string; cancelled: boolean }
}

/** @deprecated 旧客户端整段 history；新代码请用 postChatMessage */
export async function postChat(
  messages: ChatPayloadMessage[],
): Promise<ChatResult> {
  const lastUser = lastUserText(messages)
  const res = await fetch(`${apiBaseUrl}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages,
      message: lastUser,
    }),
  })

  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }

  return (await res.json()) as ChatResult
}

export async function fetchMcpStatus(): Promise<McpStatus> {
  const res = await fetch(`${apiBaseUrl}/api/mcp`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as McpStatus
}

export async function fetchLlmConfig(): Promise<LlmPublicConfig> {
  const res = await fetch(`${apiBaseUrl}/api/llm`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as LlmPublicConfig
}

export async function fetchVisionConfig(): Promise<VisionPublicConfig> {
  const res = await fetch(`${apiBaseUrl}/api/vision`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as VisionPublicConfig
}

export async function fetchVoiceConfig(options?: { checkReachable?: boolean }): Promise<VoicePublicConfig> {
  const query = options?.checkReachable ? '?checkReachable=true' : ''
  const res = await fetch(`${apiBaseUrl}/api/voice${query}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as VoicePublicConfig
}

export async function fetchCosyVoice2ReferenceAudios(): Promise<CosyVoice2ReferenceAudioItem[]> {
  const res = await fetch(`${apiBaseUrl}/api/voice/cosyvoice2/reference-audios`)
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  const data = (await res.json()) as { items: CosyVoice2ReferenceAudioItem[] }
  return data.items
}

export async function uploadCosyVoice2ReferenceAudio(payload: {
  file: File
  text: string
  setDefault?: boolean
  setAsCurrentProvider?: boolean
}): Promise<{ item: CosyVoice2ReferenceAudioItem; configUpdated: boolean }> {
  const body = new FormData()
  body.append('file', payload.file)
  body.append('text', payload.text)
  body.append('set_default', payload.setDefault ? 'true' : 'false')
  body.append('set_as_current_provider', payload.setAsCurrentProvider ? 'true' : 'false')
  const res = await fetch(`${apiBaseUrl}/api/voice/cosyvoice2/reference-audios`, {
    method: 'POST',
    body,
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as { item: CosyVoice2ReferenceAudioItem; configUpdated: boolean }
}

export async function updateCosyVoice2Config(payload: {
  referenceAudioId?: string | null
  setAsCurrentProvider?: boolean
}): Promise<{ ok: boolean; voice: VoicePublicConfig }> {
  const res = await fetch(`${apiBaseUrl}/api/voice/cosyvoice2/config`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as { ok: boolean; voice: VoicePublicConfig }
}

export async function deleteCosyVoice2ReferenceAudio(id: string): Promise<void> {
  const res = await fetch(`${apiBaseUrl}/api/voice/cosyvoice2/reference-audios/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
}

export async function synthesizeVoice(text: string): Promise<VoiceSynthesizeResult> {
  const res = await fetch(`${apiBaseUrl}/api/voice/synthesize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as VoiceSynthesizeResult
}

function mimeForVoiceFormat(format: string): string {
  const f = format.toLowerCase()
  if (f === 'wav') return 'audio/wav'
  if (f === 'mp3') return 'audio/mpeg'
  if (f === 'pcm') return 'audio/pcm'
  return 'audio/wav'
}

function parseSseBlock(block: string): { event: string; data: string } | null {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }
  if (!dataLines.length) return null
  return { event, data: dataLines.join('\n') }
}

/** 流式朗读：SSE 推送 wav chunk，首块到达即回调 onChunk。 */
export async function synthesizeVoiceStream(
  text: string,
  handlers: VoiceStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${apiBaseUrl}/api/voice/synthesize/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
    signal,
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  if (!res.body) throw new Error('流式响应无 body')

  const reader = res.body.getReader()
  const dec = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += dec.decode(value, { stream: true })

    let sep = buffer.indexOf('\n\n')
    while (sep >= 0) {
      const block = buffer.slice(0, sep)
      buffer = buffer.slice(sep + 2)
      const parsed = parseSseBlock(block)
      if (parsed) {
        await dispatchVoiceSseEvent(parsed.event, parsed.data, handlers)
      }
      sep = buffer.indexOf('\n\n')
    }
  }
}

async function dispatchVoiceSseEvent(
  event: string,
  data: string,
  handlers: VoiceStreamHandlers,
): Promise<void> {
  let payload: Record<string, unknown> = {}
  try {
    payload = JSON.parse(data) as Record<string, unknown>
  } catch {
    handlers.onError?.(data)
    return
  }

  if (event === 'start') {
    handlers.onStart?.({
      sample_rate: payload.sample_rate as number | undefined,
      format: payload.format as string | undefined,
      device: payload.device as string | undefined,
    })
    return
  }
  if (event === 'chunk') {
    const b64 = payload.b64 as string
    const format = (payload.format as string) || 'wav'
    const index = (payload.index as number) ?? 0
    const bin = atob(b64)
    const bytes = new Uint8Array(bin.length)
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
    const blob = new Blob([bytes], { type: mimeForVoiceFormat(format) })
    await handlers.onChunk(index, blob, format)
    return
  }
  if (event === 'end') {
    handlers.onEnd?.({ chunks: payload.chunks as number | undefined })
    return
  }
  if (event === 'error') {
    handlers.onError?.((payload.message as string) || '语音流式失败')
  }
}

export async function fetchEpisodes(includeArchived = false) {
  const q = includeArchived ? '?includeArchived=true' : ''
  const res = await fetch(`${apiBaseUrl}/api/episodes${q}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as import('@/types/episode').EpisodeListResult
}

export async function fetchPerceptionStatus() {
  const res = await fetch(`${apiBaseUrl}/api/perception`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as import('@/types/perception').PerceptionStatus
}

export async function fetchPerceptionRuntime() {
  const res = await fetch(`${apiBaseUrl}/api/perception/runtime`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as import('@/types/perception').PerceptionRuntimeState
}

export async function fetchPerceptionEvents(limit = 24) {
  const res = await fetch(`${apiBaseUrl}/api/perception/events?limit=${limit}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as { events: import('@/types/perception').PerceptionEvent[] }
}

export async function createPerceptionEvent(
  payload: {
    source: import('@/types/perception').PerceptionSource
    kind: import('@/types/perception').PerceptionKind
    summary: string
    text?: string
    rawRef?: string
    metadata?: Record<string, unknown>
  },
) {
  const res = await fetch(`${apiBaseUrl}/api/perception/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  const data = (await res.json()) as { event: import('@/types/perception').PerceptionEvent }
  return data.event
}

export async function createPerceptionVisualEvent(
  payload: {
    source: 'camera' | 'screen' | 'upload'
    rawRef: string
    focus?: string
  },
) {
  const res = await fetch(`${apiBaseUrl}/api/perception/visual-events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  const data = (await res.json()) as { event: import('@/types/perception').PerceptionEvent }
  return data.event
}

export async function updatePerceptionRuntime(
  payload: Partial<import('@/types/perception').PerceptionRuntimeState> & {
    channels?: Partial<import('@/types/perception').PerceptionRuntimeChannels>
  },
) {
  const res = await fetch(`${apiBaseUrl}/api/perception/runtime`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as import('@/types/perception').PerceptionRuntimeState
}

export async function fetchNextDesktopPerceptionRequest() {
  const res = await fetch(`${apiBaseUrl}/api/perception/desktop-bridge/next`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as {
    request: import('@/types/perception').DesktopPerceptionRequest | null
  }
}

export async function completeDesktopPerceptionRequest(
  requestId: string,
  payload: { rawRef?: string; error?: string },
) {
  const res = await fetch(`${apiBaseUrl}/api/perception/desktop-bridge/${requestId}/complete`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as Record<string, unknown>
}

export async function createEpisode(payload: import('@/types/episode').UpsertEpisodePayload) {
  const res = await fetch(`${apiBaseUrl}/api/episodes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as import('@/types/episode').EpisodicEpisode
}

export async function updateEpisode(
  id: string,
  payload: import('@/types/episode').UpsertEpisodePayload,
) {
  const res = await fetch(`${apiBaseUrl}/api/episodes/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const raw = await res.text()
    throw new Error(parseErrorDetail(raw, res.status))
  }
  return (await res.json()) as import('@/types/episode').EpisodicEpisode
}

export async function deleteEpisode(id: string) {
  const res = await fetch(`${apiBaseUrl}/api/episodes/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
}

export async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${apiBaseUrl}/health`)
    if (!res.ok) return false
    const data = (await res.json()) as { status?: string }
    return data.status === 'ok'
  } catch {
    return false
  }
}

export interface TraceSpan {
  id: string
  parentId: string | null
  name: string
  label: string
  startMs: number
  durationMs: number
  status: string
  attrs: Record<string, unknown>
}

export interface RequestTrace {
  traceId: string
  kind: string
  summary: string
  totalMs: number
  startedAt: number
  status: string
  spans: TraceSpan[]
}

export interface LatestTraceResponse {
  traceEnabled: boolean
  trace: RequestTrace | null
}

export async function fetchLatestTrace(): Promise<LatestTraceResponse> {
  const res = await fetch(`${apiBaseUrl}/api/debug/trace/latest`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as LatestTraceResponse
}
