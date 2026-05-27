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

export async function fetchEpisodes(includeArchived = false) {
  const q = includeArchived ? '?includeArchived=true' : ''
  const res = await fetch(`${apiBaseUrl}/api/episodes${q}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as import('@/types/episode').EpisodeListResult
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
