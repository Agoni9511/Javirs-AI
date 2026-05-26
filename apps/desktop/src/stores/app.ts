import { defineStore } from 'pinia'
import { ref } from 'vue'

export type AppView = 'chat' | 'settings' | 'task'

export const useAppStore = defineStore('app', () => {
  const view = ref<AppView>('chat')
  const activeTaskId = ref<string | null>(null)

  function openChat() {
    view.value = 'chat'
  }

  function openSettings() {
    view.value = 'settings'
  }

  function openTask(taskId?: string) {
    if (taskId) activeTaskId.value = taskId
    view.value = 'task'
  }

  function toggleSettings() {
    view.value = view.value === 'settings' ? 'chat' : 'settings'
  }

  return { view, activeTaskId, openChat, openSettings, openTask, toggleSettings }
})
