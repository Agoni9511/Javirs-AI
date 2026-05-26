import { defineStore } from 'pinia'
import { ref } from 'vue'
import { cancelTask, createTask, fetchTask } from '@/api/client'
import { useChatStore } from '@/stores/chat'
import type { TaskRecord } from '@/types/task'

export const useTaskStore = defineStore('task', () => {
  const current = ref<TaskRecord | null>(null)
  const polling = ref(false)
  const interrupting = ref(false)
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
      current.value.status === 'failed' ||
      current.value.status === 'cancelled'
    ) {
      stopPolling()
    }
  }

  async function interruptTask() {
    const task = current.value
    if (!task || (task.status !== 'pending' && task.status !== 'running')) {
      return
    }
    if (interrupting.value) return
    interrupting.value = true
    try {
      await cancelTask(task.id)
      await refresh(task.id)
      stopPolling()
    } catch (e) {
      console.error(e)
      throw e
    } finally {
      interrupting.value = false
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

  return {
    current,
    polling,
    interrupting,
    submitTask,
    refresh,
    clear,
    stopPolling,
    interruptTask,
  }
})
