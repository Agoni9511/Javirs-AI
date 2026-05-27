import { defineStore } from 'pinia'
import { onMounted, ref } from 'vue'
import { abortChatTurn, fetchChatHistory, postChatMessage } from '@/api/client'
import { apiBaseUrl } from '@/config'
import { usePreferencesStore } from '@/stores/preferences'
import type { Message } from '@/types/chat'
import type { TaskRecord } from '@/types/task'

const WELCOME: Message = {
  id: 'welcome',
  role: 'assistant',
  content: '你好，我是贾维斯。需要帮忙直接说。',
  createdAt: Date.now(),
}

function mapApiMessage(raw: {
  id: string
  role: 'user' | 'assistant'
  content: string
  createdAt: number
  images?: string[]
}): Message {
  return {
    id: raw.id,
    role: raw.role,
    content: raw.content,
    createdAt: raw.createdAt,
    images: raw.images?.length ? raw.images : undefined,
  }
}

export const useChatStore = defineStore('chat', () => {
  const messages = ref<Message[]>([WELCOME])
  const sending = ref(false)
  const historyLoaded = ref(false)
  let activeAbort: AbortController | null = null

  async function loadHistory() {
    try {
      const data = await fetchChatHistory()
      if (data.messages.length) {
        messages.value = data.messages.map(mapApiMessage)
      } else {
        messages.value = [WELCOME]
      }
    } catch {
      messages.value = [WELCOME]
    } finally {
      historyLoaded.value = true
    }
  }

  onMounted(() => {
    void loadHistory()
  })

  async function sendMessage(text: string, imageUrls?: string[]) {
    const content = text.trim()
    const images = imageUrls?.filter(Boolean) ?? []
    if ((!content && !images.length) || sending.value) return

    const pendingId = crypto.randomUUID()
    messages.value.push({
      id: pendingId,
      role: 'user',
      content: content || '（图片）',
      images: images.length ? images : undefined,
      createdAt: Date.now(),
    })

    sending.value = true
    activeAbort = new AbortController()
    const prefs = usePreferencesStore()
    try {
      const { reply, images: replyImages, thinking, messages: serverMessages } =
        await postChatMessage(content, {
          thinkingEnabled: prefs.thinkingEnabled,
          images: images.length ? images : undefined,
          signal: activeAbort.signal,
        })

      if (serverMessages?.length) {
        const mapped = serverMessages.map(mapApiMessage)
        const last = mapped[mapped.length - 1]
        if (last?.role === 'assistant') {
          last.thinking = thinking?.length ? thinking : undefined
          if (replyImages?.length && !last.images?.length) {
            last.images = replyImages
          }
        }
        messages.value = mapped
      } else {
        messages.value.push({
          id: crypto.randomUUID(),
          role: 'assistant',
          content: reply,
          images: replyImages?.length ? replyImages : undefined,
          thinking: thinking?.length ? thinking : undefined,
          createdAt: Date.now(),
        })
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        try {
          const data = await abortChatTurn()
          if (data.messages.length) {
            messages.value = data.messages.map(mapApiMessage)
          } else {
            messages.value = [WELCOME]
          }
        } catch {
          messages.value.push({
            id: crypto.randomUUID(),
            role: 'assistant',
            content: '（已停止生成）',
            createdAt: Date.now(),
          })
        }
        return
      }
      const hint = err instanceof Error ? err.message : '未知错误'
      const is422 =
        hint.includes('422') ||
        hint.includes('Field required') ||
        hint.includes('message')
      messages.value.push({
        id: crypto.randomUUID(),
        role: 'assistant',
        content: is422
          ? `与 Python 服务端通信异常（${apiBaseUrl}）。\n\n` +
            `请关闭所有贾维斯黑窗口后，重新双击「启动贾维斯.bat」。\n\n` +
            `详情：${hint}`
          : `无法连接 Python 服务端（${apiBaseUrl}）。\n\n` +
            `请先运行：.\\scripts\\dev-api.ps1 或 .\\scripts\\dev-all.ps1\n\n` +
            `详情：${hint}`,
        createdAt: Date.now(),
      })
    } finally {
      sending.value = false
      activeAbort = null
    }
  }

  function abortSending() {
    activeAbort?.abort()
  }

  function appendTaskTurn(prompt: string, taskId: string) {
    const now = Date.now()
    messages.value.push({
      id: crypto.randomUUID(),
      role: 'user',
      content: prompt,
      createdAt: now,
    })
    messages.value.push({
      id: crypto.randomUUID(),
      role: 'assistant',
      content: '',
      taskId,
      taskStatus: 'pending',
      taskSteps: [],
      createdAt: now + 1,
    })
  }

  function syncTaskProgress(task: TaskRecord) {
    const msg = messages.value.find((m) => m.taskId === task.id)
    if (!msg) return

    msg.taskStatus = task.status
    msg.taskSteps = [...task.steps]

    if (task.status === 'completed') {
      msg.content = task.reply || '任务已完成。'
      msg.images = task.images?.length ? task.images : undefined
    } else if (task.status === 'failed') {
      msg.content = task.error || '任务失败'
    } else if (task.status === 'cancelled') {
      msg.content = task.reply || '任务已中断。'
    }
  }

  return {
    messages,
    sending,
    historyLoaded,
    loadHistory,
    sendMessage,
    abortSending,
    appendTaskTurn,
    syncTaskProgress,
  }
})
