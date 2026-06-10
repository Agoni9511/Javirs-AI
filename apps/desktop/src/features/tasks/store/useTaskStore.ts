import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { TaskRecord } from '@/types/task'

export const useTaskStore = defineStore('task', () => {
  const current = ref<TaskRecord | null>(null)
  const polling = ref(false)
  const interrupting = ref(false)

  function setCurrent(task: TaskRecord | null) {
    current.value = task
  }

  function setPolling(value: boolean) {
    polling.value = value
  }

  function setInterrupting(value: boolean) {
    interrupting.value = value
  }

  function clear() {
    current.value = null
    polling.value = false
  }

  return {
    current,
    polling,
    interrupting,
    setCurrent,
    setPolling,
    setInterrupting,
    clear,
  }
})
