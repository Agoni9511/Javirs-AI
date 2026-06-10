import { defineStore } from 'pinia'
import { ref } from 'vue'

const STORAGE_KEY = 'jarvis-thinking-mode'

function readStored(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

export type SendMode = 'chat' | 'task'

const MODE_KEY = 'jarvis-send-mode'
const AUTO_SPEAK_KEY = 'jarvis-auto-speak'

function readMode(): SendMode {
  try {
    return localStorage.getItem(MODE_KEY) === 'task' ? 'task' : 'chat'
  } catch {
    return 'chat'
  }
}

function readAutoSpeak(): boolean {
  try {
    return localStorage.getItem(AUTO_SPEAK_KEY) === '1'
  } catch {
    return false
  }
}

export const usePreferencesStore = defineStore('preferences', () => {
  const thinkingEnabled = ref(readStored())
  const sendMode = ref<SendMode>(readMode())
  const autoSpeakAssistant = ref(readAutoSpeak())

  function setThinkingEnabled(value: boolean) {
    thinkingEnabled.value = value
    try {
      localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
    } catch {
      /* ignore */
    }
  }

  function toggleThinkingEnabled() {
    setThinkingEnabled(!thinkingEnabled.value)
  }

  function setSendMode(mode: SendMode) {
    sendMode.value = mode
    try {
      localStorage.setItem(MODE_KEY, mode)
    } catch {
      /* ignore */
    }
  }

  function setAutoSpeakAssistant(value: boolean) {
    autoSpeakAssistant.value = value
    try {
      localStorage.setItem(AUTO_SPEAK_KEY, value ? '1' : '0')
    } catch {
      /* ignore */
    }
  }

  return {
    thinkingEnabled,
    sendMode,
    autoSpeakAssistant,
    setThinkingEnabled,
    toggleThinkingEnabled,
    setSendMode,
    setAutoSpeakAssistant,
  }
})
