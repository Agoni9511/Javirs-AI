<script setup lang="ts">
import { computed, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useAppStore } from '@/stores/app'
import { useChatController } from '@/features/chat/controller/useChatController'
import { useChatStore } from '@/features/chat/store/useChatStore'
import { useTaskController } from '@/features/tasks/controller/useTaskController'
import { useTaskStore } from '@/features/tasks/store/useTaskStore'
import { usePreferencesStore } from '@/stores/preferences'
import MessageList from '@/components/chat/MessageList.vue'
import Composer from '@/components/chat/Composer.vue'

const chat = useChatStore()
const task = useTaskStore()
const chatController = useChatController()
const taskController = useTaskController()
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
const taskBannerLabel = computed(() => {
  const status = currentTask.value?.status
  if (status === 'pending') return '任务已接收'
  if (status === 'running') return '任务执行中'
  if (status === 'completed') return '任务已完成'
  if (status === 'failed') return '任务失败'
  if (status === 'cancelled') return '任务已中断'
  return '任务'
})

async function onSend(payload: { text: string; images?: string[] }) {
  const { text, images } = payload
  if (prefs.sendMode === 'task') {
    submittingTask.value = true
    try {
      let prompt = text
      if (images?.length) {
        prompt += `\n\n【附图】\n${images.map((u) => `- ${u}`).join('\n')}`
      }
      const taskId = await taskController.submitTask(prompt, prefs.thinkingEnabled)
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
  await chatController.sendMessage(text, images)
}

async function onAbort() {
  if (sending.value) {
    chatController.abortSending()
    return
  }
  if (taskRunning.value) {
    try {
      await taskController.interruptTask()
    } catch {
      /* 忽略 */
    }
  }
}
</script>

<template>
  <div class="chat-view">
    <div class="chat-view__glow" aria-hidden="true" />
    <button
      v-if="currentTask"
      type="button"
      class="chat-view__task-banner"
      :data-status="currentTask.status"
      @click="app.openTask(currentTask.id)"
    >
      <span class="chat-view__task-banner-dot" aria-hidden="true" />
      <span class="chat-view__task-banner-text">
        <strong>{{ taskBannerLabel }}</strong>
        <span>{{ currentTask.prompt }}</span>
      </span>
      <span class="chat-view__task-banner-action">查看</span>
    </button>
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

.chat-view__task-banner {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 12px 16px 0;
  padding: 12px 14px;
  border-radius: 16px;
  color: var(--text);
  background: rgba(255, 200, 150, 0.04);
  border: 1px solid rgba(255, 200, 150, 0.06);
  backdrop-filter: blur(10px);
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}

.chat-view__task-banner:hover {
  background: rgba(255, 200, 150, 0.06);
  border-color: rgba(212, 150, 58, 0.2);
  transform: translateY(-1px);
}

.chat-view__task-banner-dot {
  flex-shrink: 0;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 10px var(--accent-glow);
}

.chat-view__task-banner[data-status='completed'] .chat-view__task-banner-dot {
  background: #34d399;
  box-shadow: 0 0 10px rgba(52, 211, 153, 0.35);
}

.chat-view__task-banner[data-status='failed'] .chat-view__task-banner-dot {
  background: #f87171;
  box-shadow: 0 0 10px rgba(248, 113, 113, 0.35);
}

.chat-view__task-banner[data-status='cancelled'] .chat-view__task-banner-dot {
  background: #fbbf24;
  box-shadow: 0 0 10px rgba(251, 191, 36, 0.35);
}

.chat-view__task-banner-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  text-align: left;
}

.chat-view__task-banner-text strong {
  font-size: 12px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-muted);
}

.chat-view__task-banner-text span:last-child {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.chat-view__task-banner-action {
  flex-shrink: 0;
  margin-left: auto;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent-hover);
}

.chat-view__glow {
  pointer-events: none;
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 70% 40% at 50% -20%, rgba(212, 150, 58, 0.08), transparent),
    radial-gradient(ellipse 50% 30% at 100% 100%, rgba(180, 80, 120, 0.05), transparent);
}
</style>
