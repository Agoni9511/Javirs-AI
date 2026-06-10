import { cancelTask, createTask, fetchTask } from '@/api/client'
import { speakAssistantText } from '@/composables/useVoicePlayer'
import { useChatStore } from '@/features/chat/store/useChatStore'
import { useTaskStore } from '@/features/tasks/store/useTaskStore'
import { usePreferencesStore } from '@/stores/preferences'

let pollTimer: ReturnType<typeof setInterval> | null = null

function isTerminalStatus(status: string | undefined) {
  return status === 'completed' || status === 'failed' || status === 'cancelled'
}

export function useTaskController() {
  const taskStore = useTaskStore()
  const chatStore = useChatStore()
  const prefs = usePreferencesStore()

  function stopPolling() {
    taskStore.setPolling(false)
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  async function refresh(taskId: string) {
    const task = await fetchTask(taskId)
    taskStore.setCurrent(task)
    const justCompleted = chatStore.syncTaskProgress(task)
    if (justCompleted) {
      const assistant = chatStore.messages.find((message) => message.taskId === task.id)
      if (
        prefs.autoSpeakAssistant &&
        assistant?.role === 'assistant' &&
        assistant.content.trim()
      ) {
        void speakAssistantText(assistant.content, assistant.id).catch(() => {})
      }
    }
    if (isTerminalStatus(task.status)) {
      stopPolling()
    }
  }

  async function interruptTask() {
    const task = taskStore.current
    if (!task || (task.status !== 'pending' && task.status !== 'running')) {
      return
    }
    if (taskStore.interrupting) return
    taskStore.setInterrupting(true)
    try {
      await cancelTask(task.id)
      await refresh(task.id)
      stopPolling()
    } finally {
      taskStore.setInterrupting(false)
    }
  }

  function startPolling(taskId: string) {
    stopPolling()
    taskStore.setPolling(true)
    void refresh(taskId)
    pollTimer = setInterval(() => {
      void refresh(taskId)
    }, 1200)
  }

  async function submitTask(prompt: string, thinkingEnabled: boolean) {
    const { taskId } = await createTask(prompt, { thinkingEnabled })
    chatStore.appendTaskTurn(prompt, taskId)
    startPolling(taskId)
    return taskId
  }

  function clear() {
    stopPolling()
    taskStore.clear()
  }

  return {
    submitTask,
    refresh,
    clear,
    stopPolling,
    interruptTask,
  }
}
