<script setup lang="ts">
import { computed } from 'vue'
import type { Message } from '@/types/chat'
import { apiBaseUrl } from '@/config'
import { renderMarkdown } from '@/utils/markdown'

const props = defineProps<{
  message: Message
}>()

const isUser = computed(() => props.message.role === 'user')

const imageSrcs = computed(() =>
  (props.message.images ?? []).map((path) =>
    path.startsWith('http') ? path : `${apiBaseUrl}${path}`,
  ),
)

const thinkingSteps = computed(() => props.message.thinking ?? [])

const thinkingLabel = computed(() => {
  const n = thinkingSteps.value.length
  if (n <= 1) return '思考过程'
  return `思考过程（${n} 轮）`
})

const taskSteps = computed(() => props.message.taskSteps ?? [])

const hasTaskProgress = computed(
  () => !isUser.value && Boolean(props.message.taskId),
)

const taskRunning = computed(
  () =>
    props.message.taskStatus === 'pending' || props.message.taskStatus === 'running',
)

const taskProgressLabel = computed(() => {
  const n = taskSteps.value.length
  if (props.message.taskStatus === 'completed') {
    return n > 1 ? `任务过程（${n} 步）` : '任务过程'
  }
  if (props.message.taskStatus === 'failed') return '任务过程（失败）'
  if (props.message.taskStatus === 'cancelled') return '任务过程（已中断）'
  return n > 0 ? `任务执行中（${n} 步）` : '任务执行中'
})

const lines = computed(() => props.message.content.split('\n'))

const hasText = computed(() => props.message.content.trim().length > 0)

const assistantHtml = computed(() =>
  !isUser.value && hasText.value ? renderMarkdown(props.message.content) : '',
)
</script>

<template>
  <article
    class="bubble"
    :class="isUser ? 'bubble--user' : 'bubble--assistant'"
  >
    <details
      v-if="hasTaskProgress"
      class="bubble__task"
      :open="taskRunning"
    >
      <summary class="bubble__task-summary">
        <span class="bubble__task-summary-text">{{ taskProgressLabel }}</span>
        <span v-if="taskRunning" class="bubble__task-pulse" aria-hidden="true" />
      </summary>
      <ol v-if="taskSteps.length" class="bubble__task-body">
        <li
          v-for="step in taskSteps"
          :key="step.id"
          class="bubble__task-step"
          :data-status="step.status"
        >
          <span class="bubble__task-dot" aria-hidden="true" />
          <div class="bubble__task-content">
            <p class="bubble__task-label">{{ step.label }}</p>
            <p v-if="step.detail" class="bubble__task-detail">{{ step.detail }}</p>
          </div>
        </li>
      </ol>
      <p v-else class="bubble__task-wait">等待任务开始…</p>
    </details>

    <details v-if="!isUser && thinkingSteps.length" class="bubble__thinking">
      <summary class="bubble__thinking-summary">{{ thinkingLabel }}</summary>
      <div class="bubble__thinking-body">
        <section
          v-for="(step, i) in thinkingSteps"
          :key="i"
          class="bubble__thinking-step"
        >
          <header v-if="thinkingSteps.length > 1" class="bubble__thinking-round">
            第 {{ i + 1 }} 轮
          </header>
          <p class="bubble__thinking-text">{{ step }}</p>
        </section>
      </div>
    </details>

    <div v-if="imageSrcs.length" class="bubble__images">
      <a
        v-for="(src, i) in imageSrcs"
        :key="i"
        class="bubble__img-wrap"
        :href="src"
        target="_blank"
        rel="noopener noreferrer"
      >
        <img
          class="bubble__img"
          :src="src"
          alt="图片"
          loading="eager"
          decoding="async"
        />
      </a>
    </div>
    <div
      v-if="hasText && !isUser"
      class="bubble__text bubble__markdown"
      v-html="assistantHtml"
    />
    <div v-else-if="hasText" class="bubble__text">
      <p v-for="(line, i) in lines" :key="i" class="bubble__line">
        <template v-if="line">{{ line }}</template>
        <br v-else />
      </p>
    </div>
  </article>
</template>

<style scoped>
.bubble {
  flex: 1;
  min-width: 0;
  max-width: calc(100% - 42px);
  padding: 12px 16px;
  border-radius: var(--radius);
  word-break: break-word;
  box-shadow: var(--shadow-sm);
  animation: bubble-in 0.28s ease-out;
}

@keyframes bubble-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.bubble--user {
  background: var(--user-bubble);
  color: #fff;
  border-bottom-right-radius: 4px;
  box-shadow: 0 4px 16px rgba(59, 111, 217, 0.25);
}

.bubble--assistant {
  margin-right: auto;
  background: var(--assistant-bubble);
  border: 1px solid var(--border);
  border-bottom-left-radius: 4px;
}

.bubble__task {
  margin-bottom: 10px;
  border-radius: var(--radius-sm);
  border: 1px solid rgba(129, 140, 248, 0.22);
  background: rgba(99, 102, 241, 0.08);
  overflow: hidden;
}

.bubble__task-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: #a5b4fc;
  cursor: pointer;
  list-style: none;
  user-select: none;
}

.bubble__task-summary::-webkit-details-marker {
  display: none;
}

.bubble__task-summary-text::before {
  content: '▸ ';
  display: inline-block;
  transition: transform 0.15s ease;
}

.bubble__task[open] .bubble__task-summary-text::before {
  transform: rotate(90deg);
}

.bubble__task-pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #818cf8;
  animation: task-pulse 1.2s ease-in-out infinite;
}

@keyframes task-pulse {
  0%,
  100% {
    opacity: 0.4;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1.1);
  }
}

.bubble__task-body {
  margin: 0;
  padding: 4px 12px 10px 28px;
  list-style: none;
  border-top: 1px solid rgba(129, 140, 248, 0.14);
}

.bubble__task-wait {
  margin: 0;
  padding: 4px 12px 10px;
  font-size: 12px;
  color: var(--text-muted);
  border-top: 1px solid rgba(129, 140, 248, 0.14);
}

.bubble__task-step {
  position: relative;
  padding: 8px 0 8px 14px;
}

.bubble__task-step + .bubble__task-step {
  border-top: 1px dashed rgba(255, 255, 255, 0.06);
}

.bubble__task-dot {
  position: absolute;
  left: 0;
  top: 13px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--border-strong);
}

.bubble__task-step[data-status='running'] .bubble__task-dot {
  background: #818cf8;
  box-shadow: 0 0 6px rgba(129, 140, 248, 0.6);
}

.bubble__task-step[data-status='done'] .bubble__task-dot {
  background: #34d399;
}

.bubble__task-step[data-status='error'] .bubble__task-dot {
  background: #f87171;
}

.bubble__task-label {
  margin: 0 0 2px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
}

.bubble__task-detail {
  margin: 0;
  font-size: 11px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--text-muted);
}

.bubble__thinking {
  margin-bottom: 10px;
  border-radius: var(--radius-sm);
  border: 1px solid rgba(77, 141, 255, 0.18);
  background: rgba(77, 141, 255, 0.06);
  overflow: hidden;
}

.bubble__thinking-summary {
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  cursor: pointer;
  list-style: none;
  user-select: none;
}

.bubble__thinking-summary::-webkit-details-marker {
  display: none;
}

.bubble__thinking-summary::before {
  content: '▸ ';
  display: inline-block;
  transition: transform 0.15s ease;
}

.bubble__thinking[open] .bubble__thinking-summary::before {
  transform: rotate(90deg);
}

.bubble__thinking-body {
  padding: 0 12px 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-top: 1px solid rgba(77, 141, 255, 0.12);
}

.bubble__thinking-step + .bubble__thinking-step {
  padding-top: 10px;
  border-top: 1px dashed rgba(255, 255, 255, 0.08);
}

.bubble__thinking-round {
  margin: 0 0 4px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--text-faint);
}

.bubble__thinking-text {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
  color: var(--text-muted);
}

.bubble__text {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bubble__line {
  margin: 0;
  white-space: pre-wrap;
}

.bubble--user .bubble__line {
  color: rgba(255, 255, 255, 0.96);
}

.bubble--assistant .bubble__line {
  color: var(--text);
}

.bubble__images {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
}

.bubble__img-wrap {
  display: block;
  overflow: hidden;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.bubble__img-wrap:hover {
  transform: scale(1.01);
  box-shadow: var(--shadow-md);
}

.bubble__img {
  display: block;
  max-width: 100%;
  max-height: 320px;
  object-fit: contain;
  background: rgba(0, 0, 0, 0.2);
}

.bubble--user .bubble__img-wrap {
  border-color: rgba(255, 255, 255, 0.2);
}
</style>
