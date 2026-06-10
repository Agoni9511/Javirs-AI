<script setup lang="ts">
import { computed } from 'vue'
import { storeToRefs } from 'pinia'
import { apiBaseUrl } from '@/config'
import { useTaskController } from '@/features/tasks/controller/useTaskController'
import { useTaskStore } from '@/features/tasks/store/useTaskStore'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
const taskStore = useTaskStore()
const taskController = useTaskController()
const { current, polling, interrupting } = storeToRefs(taskStore)

const canInterrupt = computed(() => {
  const s = current.value?.status
  return s === 'pending' || s === 'running'
})

const statusLabel = computed(() => {
  const s = current.value?.status
  if (s === 'pending') return '等待开始'
  if (s === 'running') return '执行中'
  if (s === 'completed') return '已完成'
  if (s === 'failed') return '失败'
  if (s === 'cancelled') return '已中断'
  return '—'
})

async function onInterrupt() {
  if (!canInterrupt.value || interrupting.value) return
  try {
    await taskController.interruptTask()
  } catch {
    /* 可在此加 toast */
  }
}

const imageSrcs = computed(() =>
  (current.value?.images ?? []).map((path) =>
    path.startsWith('http') ? path : `${apiBaseUrl}${path}`,
  ),
)

function goBack() {
  app.openChat()
}

const statusMetaLabel = computed(() => {
  const s = current.value?.status
  if (s === 'completed') return '任务结果'
  if (s === 'failed') return '执行异常'
  if (s === 'cancelled') return '任务已中断'
  return '任务进度'
})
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
        <div class="task-view__status-row">
          <p class="task-view__eyebrow">任务面板</p>
          <p class="task-view__status" :data-status="current.status">
            <span class="task-view__status-dot" aria-hidden="true" />
            {{ statusLabel }}
            <span v-if="polling" class="task-view__pulse" aria-hidden="true" />
          </p>
        </div>
        <h2 class="task-view__prompt">{{ current.prompt }}</h2>
        <p class="task-view__summary">{{ statusMetaLabel }}</p>
      </header>

      <div class="task-view__scroll">
        <section class="task-view__panel">
          <div class="task-view__panel-head">
            <h3 class="task-view__panel-title">任务过程</h3>
            <span class="task-view__panel-count">{{ current.steps.length }} 步</span>
          </div>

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
        </section>

        <section v-if="current.error" class="task-view__error">
          <h3 class="task-view__error-title">执行异常</h3>
          <p class="task-view__error-text">{{ current.error }}</p>
        </section>

        <section
          v-if="current.reply && (current.status === 'completed' || current.status === 'cancelled')"
          class="task-view__result"
        >
          <h3 class="task-view__result-title">
            {{ current.status === 'cancelled' ? '中断说明' : '结果' }}
          </h3>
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
      </div>

      <footer class="task-view__footer">
        <button
          v-if="canInterrupt"
          type="button"
          class="task-view__interrupt"
          :disabled="interrupting"
          @click="onInterrupt"
        >
          {{ interrupting ? '正在中断…' : '中断任务' }}
        </button>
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
  background:
    radial-gradient(circle at top right, rgba(99, 102, 241, 0.08), transparent 30%),
    var(--bg);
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
  padding: 22px 18px 14px;
  border-bottom: 1px solid var(--border);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.02), transparent);
}

.task-view__status-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.task-view__eyebrow {
  margin: 0;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text-faint);
}

.task-view__status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  padding: 7px 12px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--task-border);
  background: var(--task-surface);
  font-size: 12px;
  font-weight: 600;
  color: var(--task-label);
}

.task-view__status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--task-running);
}

.task-view__status[data-status='completed'] {
  color: var(--task-success);
}

.task-view__status[data-status='completed'] .task-view__status-dot {
  background: var(--task-success);
}

.task-view__status[data-status='failed'] {
  color: var(--task-error);
}

.task-view__status[data-status='failed'] .task-view__status-dot {
  background: var(--task-error);
}

.task-view__status[data-status='cancelled'] {
  color: var(--task-cancelled);
}

.task-view__status[data-status='cancelled'] .task-view__status-dot {
  background: var(--task-cancelled);
}

.task-view__pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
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
  font-size: 18px;
  font-weight: 600;
  line-height: 1.5;
}

.task-view__summary {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--text-muted);
}

/* 时间线 + 结果区统一滚动 */
.task-view__scroll {
  flex: 1;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  padding: 16px 8px 8px 0;
  scrollbar-width: thin;
  scrollbar-color: rgba(139, 147, 167, 0.38) transparent;
}

.task-view__scroll::-webkit-scrollbar {
  width: 6px;
}

.task-view__scroll::-webkit-scrollbar-track {
  margin: 8px 0;
  background: transparent;
  border-radius: var(--radius-pill);
}

.task-view__scroll::-webkit-scrollbar-thumb {
  background: rgba(139, 147, 167, 0.28);
  border: 2px solid transparent;
  border-radius: var(--radius-pill);
  background-clip: padding-box;
  transition: background 0.15s ease;
}

.task-view__scroll::-webkit-scrollbar-thumb:hover {
  background: rgba(139, 147, 167, 0.48);
  background-clip: padding-box;
}

.task-view__scroll::-webkit-scrollbar-thumb:active {
  background: rgba(99, 179, 237, 0.55);
  background-clip: padding-box;
}

.task-view__panel {
  margin: 0 12px 14px 16px;
  border-radius: 16px;
  border: 1px solid var(--task-border);
  background:
    linear-gradient(180deg, var(--task-surface-strong), transparent 56%),
    var(--task-surface);
  overflow: hidden;
  box-shadow: var(--shadow-sm);
}

.task-view__panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px 10px;
  border-bottom: 1px solid var(--task-border);
}

.task-view__panel-title {
  margin: 0;
  font-size: 13px;
  font-weight: 700;
  color: var(--task-label);
}

.task-view__panel-count {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-faint);
}

.task-timeline {
  margin: 0;
  padding: 14px 14px 14px 28px;
  list-style: none;
}

.task-step {
  position: relative;
  padding: 0 0 20px 20px;
  border-left: 2px solid var(--task-border);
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
  background: color-mix(in srgb, var(--task-running) 35%, var(--border-strong));
  border: 2px solid #0e121a;
}

.task-step[data-status='running'] .task-step__dot {
  background: var(--task-running);
  box-shadow: 0 0 8px color-mix(in srgb, var(--task-running) 55%, transparent);
}

.task-step[data-status='done'] .task-step__dot {
  background: var(--task-success);
}

.task-step[data-status='error'] .task-step__dot {
  background: var(--task-error);
}

.task-step__label {
  margin: 0 0 4px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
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
  margin: 0 12px 14px 16px;
  padding: 14px 16px;
  border-radius: 16px;
  border: 1px solid color-mix(in srgb, var(--task-error) 35%, transparent);
  background: color-mix(in srgb, var(--task-error) 10%, transparent);
  box-shadow: var(--shadow-sm);
}

.task-view__error-title {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 700;
  color: var(--task-error);
}

.task-view__error-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: #ffd0d0;
  white-space: pre-wrap;
}

.task-view__result {
  margin: 0 12px 18px 16px;
  padding: 16px;
  border-radius: 16px;
  border: 1px solid var(--task-border);
  background:
    linear-gradient(180deg, rgba(28, 35, 48, 0.96), rgba(23, 29, 40, 0.98)),
    var(--assistant-bubble);
  box-shadow: var(--shadow-sm);
}

.task-view__result-title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 700;
  color: var(--task-label);
}

.task-view__result-text {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.7;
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
  border: 1px solid var(--task-border);
}

.task-view__footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 16px 18px;
  border-top: 1px solid var(--border);
  background: linear-gradient(180deg, transparent, rgba(255, 255, 255, 0.02));
}

.task-view__interrupt {
  width: 100%;
  padding: 11px 16px;
  border: 1px solid color-mix(in srgb, var(--task-error) 45%, transparent);
  border-radius: var(--radius-sm);
  color: #ffd6d6;
  background: color-mix(in srgb, var(--task-error) 14%, transparent);
  font-weight: 600;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.task-view__interrupt:hover:not(:disabled) {
  background: color-mix(in srgb, var(--task-error) 22%, transparent);
  border-color: color-mix(in srgb, var(--task-error) 65%, transparent);
}

.task-view__interrupt:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.task-view__back {
  width: 100%;
  padding: 11px 16px;
  border: 1px solid var(--task-border);
  border-radius: var(--radius-sm);
  color: var(--text);
  background: var(--task-surface);
  transition: background 0.15s ease, border-color 0.15s ease;
}

.task-view__back:hover {
  background: var(--task-surface-strong);
  border-color: color-mix(in srgb, var(--task-running) 40%, var(--task-border));
}
</style>
