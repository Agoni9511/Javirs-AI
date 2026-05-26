<script setup lang="ts">
import { computed } from 'vue'
import { storeToRefs } from 'pinia'
import { apiBaseUrl } from '@/config'
import { useAppStore } from '@/stores/app'
import { useTaskStore } from '@/stores/task'

const app = useAppStore()
const taskStore = useTaskStore()
const { current, polling } = storeToRefs(taskStore)

const statusLabel = computed(() => {
  const s = current.value?.status
  if (s === 'pending') return '等待开始'
  if (s === 'running') return '执行中'
  if (s === 'completed') return '已完成'
  if (s === 'failed') return '失败'
  return '—'
})

const imageSrcs = computed(() =>
  (current.value?.images ?? []).map((path) =>
    path.startsWith('http') ? path : `${apiBaseUrl}${path}`,
  ),
)

function goBack() {
  app.openChat()
}
</script>

<template>
  <div class="task-view">
    <div v-if="!current" class="task-view__empty">
      <p>暂无进行中的任务</p>
      <button type="button" class="task-view__back" @click="goBack">
        返回对话
      </button>
    </div>

    <template v-else>
      <header class="task-view__header">
        <p class="task-view__status" :data-status="current.status">
          {{ statusLabel }}
          <span v-if="polling" class="task-view__pulse" aria-hidden="true" />
        </p>
        <h2 class="task-view__prompt">{{ current.prompt }}</h2>
      </header>

      <ol class="task-timeline">
        <li
          v-for="step in current.steps"
          :key="step.id"
          class="task-step"
          :data-status="step.status"
        >
          <span class="task-step__dot" aria-hidden="true" />
          <div class="task-step__body">
            <p class="task-step__label">{{ step.label }}</p>
            <p v-if="step.detail" class="task-step__detail">{{ step.detail }}</p>
          </div>
        </li>
      </ol>

      <section v-if="current.error" class="task-view__error">
        {{ current.error }}
      </section>

      <section v-if="current.reply && current.status === 'completed'" class="task-view__result">
        <h3 class="task-view__result-title">结果</h3>
        <p class="task-view__result-text">{{ current.reply }}</p>
        <div v-if="imageSrcs.length" class="task-view__images">
          <a
            v-for="(src, i) in imageSrcs"
            :key="i"
            :href="src"
            target="_blank"
            rel="noopener noreferrer"
          >
            <img :src="src" alt="截图" loading="lazy" />
          </a>
        </div>
      </section>

      <footer class="task-view__footer">
        <button type="button" class="task-view__back" @click="goBack">
          返回对话
        </button>
      </footer>
    </template>
  </div>
</template>

<style scoped>
.task-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  background: var(--bg);
}

.task-view__empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  color: var(--text-muted);
}

.task-view__header {
  padding: 20px 16px 12px;
  border-bottom: 1px solid var(--border);
}

.task-view__status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.task-view__status[data-status='completed'] {
  color: #34d399;
}

.task-view__status[data-status='failed'] {
  color: #f87171;
}

.task-view__pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent);
  animation: pulse 1.2s ease-in-out infinite;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 0.4;
    transform: scale(0.9);
  }
  50% {
    opacity: 1;
    transform: scale(1.1);
  }
}

.task-view__prompt {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.5;
}

.task-timeline {
  flex: 1;
  overflow-y: auto;
  margin: 0;
  padding: 16px 16px 16px 24px;
  list-style: none;
}

.task-step {
  position: relative;
  padding: 0 0 20px 20px;
  border-left: 2px solid var(--border);
}

.task-step:last-child {
  padding-bottom: 0;
  border-left-color: transparent;
}

.task-step__dot {
  position: absolute;
  left: -6px;
  top: 4px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--border-strong);
  border: 2px solid var(--bg);
}

.task-step[data-status='running'] .task-step__dot {
  background: var(--accent);
  box-shadow: 0 0 8px var(--accent-soft);
}

.task-step[data-status='done'] .task-step__dot {
  background: #34d399;
}

.task-step[data-status='error'] .task-step__dot {
  background: #f87171;
}

.task-step__label {
  margin: 0 0 4px;
  font-size: 14px;
  font-weight: 600;
}

.task-step__detail {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-muted);
  white-space: pre-wrap;
  word-break: break-word;
}

.task-view__error {
  margin: 0 16px 12px;
  padding: 12px;
  border-radius: var(--radius-sm);
  background: rgba(248, 113, 113, 0.1);
  color: #f87171;
  font-size: 13px;
}

.task-view__result {
  margin: 0 16px 12px;
  padding: 14px 16px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--assistant-bubble);
}

.task-view__result-title {
  margin: 0 0 8px;
  font-size: 13px;
  color: var(--text-muted);
}

.task-view__result-text {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.6;
}

.task-view__images {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.task-view__images img {
  max-width: 100%;
  max-height: 200px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
}

.task-view__footer {
  padding: 12px 16px 16px;
  border-top: 1px solid var(--border);
}

.task-view__back {
  width: 100%;
  padding: 10px 16px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  color: var(--text);
  background: var(--surface-elevated);
}

.task-view__back:hover {
  background: var(--accent-soft);
}
</style>
