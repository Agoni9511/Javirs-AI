import { defineStore } from 'pinia'
import { ref } from 'vue'
import { createTask, fetchTask } from '@/api/client'
import { useChatStore } from '@/stores/chat'
import type { TaskRecord } from '@/types/task'

export const useTaskStore = defineStore('task', () => {
  const current = ref<TaskRecord | null>(null)
  const polling = ref(false)
  let pollTimer: ReturnType<typeof setInterval> | null = null

  function stopPolling() {
    polling.value = false
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  function syncToChat(task: TaskRecord) {
    useChatStore().syncTaskProgress(task)
  }

  async function refresh(taskId: string) {
    current.value = await fetchTask(taskId)
    syncToChat(current.value)
    if (
      current.value.status === 'completed' ||
      current.value.status === 'failed'
    ) {
      stopPolling()
    }
  }

  function startPolling(taskId: string) {
    stopPolling()
    polling.value = true
    void refresh(taskId)
    pollTimer = setInterval(() => {
      void refresh(taskId)
    }, 1200)
  }

  async function submitTask(prompt: string, thinkingEnabled: boolean) {
    const { taskId } = await createTask(prompt, { thinkingEnabled })
    useChatStore().appendTaskTurn(prompt, taskId)
    startPolling(taskId)
    return taskId
  }

  function clear() {
    stopPolling()
    current.value = null
  }

  return { current, polling, submitTask, refresh, clear, stopPolling }
})
