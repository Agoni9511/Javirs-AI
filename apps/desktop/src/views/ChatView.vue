<script setup lang="ts">
import { computed, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useAppStore } from '@/stores/app'
import { useChatStore } from '@/stores/chat'
import { usePreferencesStore } from '@/stores/preferences'
import { useTaskStore } from '@/stores/task'
import MessageList from '@/components/chat/MessageList.vue'
import Composer from '@/components/chat/Composer.vue'

const chat = useChatStore()
const task = useTaskStore()
const app = useAppStore()
const prefs = usePreferencesStore()
const { messages, sending } = storeToRefs(chat)
const { current: currentTask, interrupting: taskInterrupting } = storeToRefs(task)
const submittingTask = ref(false)

const taskRunning = computed(() => {
  const s = currentTask.value?.status
  return s === 'pending' || s === 'running'
})

const interruptible = computed(() => sending.value || taskRunning.value)

async function onSend(payload: { text: string; images?: string[] }) {
  const { text, images } = payload
  if (prefs.sendMode === 'task') {
    submittingTask.value = true
    try {
      let prompt = text
      if (images?.length) {
        prompt += `\n\n【附图】\n${images.map((u) => `- ${u}`).join('\n')}`
      }
      const taskId = await task.submitTask(prompt, prefs.thinkingEnabled)
      app.openTask(taskId)
    } catch (err) {
      messages.value.push({
        id: crypto.randomUUID(),
        role: 'assistant',
        content:
          err instanceof Error ? `任务提交失败：${err.message}` : '任务提交失败',
        createdAt: Date.now(),
      })
    } finally {
      submittingTask.value = false
    }
    return
  }
  await chat.sendMessage(text, images)
}

async function onAbort() {
  if (sending.value) {
    chat.abortSending()
    return
  }
  if (taskRunning.value) {
    try {
      await task.interruptTask()
    } catch {
      /* 忽略 */
    }
  }
}
</script>

<template>
  <div class="chat-view">
    <div class="chat-view__glow" aria-hidden="true" />
    <MessageList :messages="messages" :sending="sending" />
    <Composer
      :disabled="submittingTask"
      :input-locked="sending || submittingTask"
      :interruptible="interruptible"
      :interrupting="taskInterrupting"
      @send="onSend"
      @abort="onAbort"
    />
  </div>
</template>

<style scoped>
.chat-view {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg);
  overflow: hidden;
}

.chat-view__glow {
  pointer-events: none;
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 80% 50% at 50% -20%, rgba(77, 141, 255, 0.12), transparent),
    radial-gradient(ellipse 60% 40% at 100% 100%, rgba(99, 102, 241, 0.06), transparent);
}
</style>
