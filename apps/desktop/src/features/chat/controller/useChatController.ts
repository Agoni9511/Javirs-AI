import { onMounted } from 'vue'
import { abortChatTurn, fetchChatHistory, postChatMessage } from '@/api/client'
import { apiBaseUrl } from '@/config'
import { speakAssistantText } from '@/composables/useVoicePlayer'
import { useChatStore } from '@/features/chat/store/useChatStore'
import { usePerceptionController } from '@/features/perception/controller/usePerceptionController'
import { usePreferencesStore } from '@/stores/preferences'
import type { Message } from '@/types/chat'

let activeAbort: AbortController | null = null

function maybeAutoSpeak(content: string, messageId: string) {
  const text = content.trim()
  if (!text) return
  const prefs = usePreferencesStore()
  if (!prefs.autoSpeakAssistant) return
  void speakAssistantText(text, messageId).catch(() => {})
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

export function useChatController() {
  const chatStore = useChatStore()
  const perceptionController = usePerceptionController()

  async function loadHistory() {
    try {
      const data = await fetchChatHistory()
      chatStore.setMessages(data.messages.map(mapApiMessage))
    } catch {
      chatStore.resetMessages()
    } finally {
      chatStore.setHistoryLoaded(true)
    }
  }

  async function sendMessage(text: string, imageUrls?: string[]) {
    const content = text.trim()
    const images = imageUrls?.filter(Boolean) ?? []
    if ((!content && !images.length) || chatStore.sending) return

    chatStore.pushMessage({
      id: crypto.randomUUID(),
      role: 'user',
      content: content || '（图片）',
      images: images.length ? images : undefined,
      createdAt: Date.now(),
    })

    chatStore.setSending(true)
    activeAbort = new AbortController()
    const prefs = usePreferencesStore()
    try {
      await perceptionController.prepareContextForChat()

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
        chatStore.setMessages(mapped)
        if (last?.role === 'assistant') maybeAutoSpeak(last.content, last.id)
      } else {
        chatStore.pushMessage({
          id: crypto.randomUUID(),
          role: 'assistant',
          content: reply,
          images: replyImages?.length ? replyImages : undefined,
          thinking: thinking?.length ? thinking : undefined,
          createdAt: Date.now(),
        })
        const assistant = chatStore.messages[chatStore.messages.length - 1]
        if (assistant?.role === 'assistant') maybeAutoSpeak(reply, assistant.id)
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        try {
          const data = await abortChatTurn()
          chatStore.setMessages(data.messages.map(mapApiMessage))
        } catch {
          chatStore.pushMessage({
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
      chatStore.pushMessage({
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
      chatStore.setSending(false)
      activeAbort = null
    }
  }

  function abortSending() {
    activeAbort?.abort()
  }

  onMounted(() => {
    if (!chatStore.historyLoaded) {
      void loadHistory()
    }
  })

  return {
    loadHistory,
    sendMessage,
    abortSending,
  }
}
