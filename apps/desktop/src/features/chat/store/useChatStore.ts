import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { Message } from '@/types/chat'
import type { TaskRecord } from '@/types/task'

function buildWelcomeMessage(): Message {
  return {
    id: 'welcome',
    role: 'assistant',
    content: '你好，我是贾维斯。需要帮忙直接说。',
    createdAt: Date.now(),
  }
}

export const useChatStore = defineStore('chat', () => {
  const messages = ref<Message[]>([buildWelcomeMessage()])
  const sending = ref(false)
  const historyLoaded = ref(false)

  function setMessages(nextMessages: Message[]) {
    messages.value = nextMessages.length ? nextMessages : [buildWelcomeMessage()]
  }

  function resetMessages() {
    messages.value = [buildWelcomeMessage()]
  }

  function pushMessage(message: Message) {
    messages.value.push(message)
  }

  function setSending(value: boolean) {
    sending.value = value
  }

  function setHistoryLoaded(value: boolean) {
    historyLoaded.value = value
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
    const msg = messages.value.find((message) => message.taskId === task.id)
    if (!msg) return

    const previousStatus = msg.taskStatus
    msg.taskStatus = task.status
    msg.taskSteps = [...task.steps]

    const justCompleted = task.status === 'completed' && previousStatus !== 'completed'
    if (task.status === 'completed') {
      msg.content = task.reply || '任务已完成。'
      msg.images = task.images?.length ? task.images : undefined
      return justCompleted
    }
    if (task.status === 'failed') {
      msg.content = task.error || '任务失败'
    } else if (task.status === 'cancelled') {
      msg.content = task.reply || '任务已中断。'
    }
    return false
  }

  return {
    messages,
    sending,
    historyLoaded,
    setMessages,
    resetMessages,
    pushMessage,
    setSending,
    setHistoryLoaded,
    appendTaskTurn,
    syncTaskProgress,
  }
})
