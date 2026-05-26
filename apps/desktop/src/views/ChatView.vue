<script setup lang="ts">
import { ref } from 'vue'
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
const submittingTask = ref(false)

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
</script>

<template>
  <div class="chat-view">
    <div class="chat-view__glow" aria-hidden="true" />
    <MessageList :messages="messages" :sending="sending" />
    <Composer :disabled="sending || submittingTask" @send="onSend" />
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
