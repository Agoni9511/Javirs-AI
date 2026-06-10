<script setup lang="ts">
import { computed } from 'vue'
import type { Message } from '@/types/chat'
import { apiBaseUrl } from '@/config'
import { renderMarkdown } from '@/utils/markdown'
import { extractUserMessageParts } from '@/utils/userMessageContent.js'
import { useVoicePlayer } from '@/composables/useVoicePlayer'

const props = defineProps<{
  message: Message
}>()

const { speakingMessageId, synthesizing, speakError, failedSpeakMessageId, speakAssistantText, stopPlayback } =
  useVoicePlayer()

const isUser = computed(() => props.message.role === 'user')
const senderLabel = computed(() => '')
const timeLabel = computed(() =>
  new Intl.DateTimeFormat('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(props.message.createdAt),
)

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
    return n > 1 ? `任务完成（${n} 步）` : '任务完成'
  }
  if (props.message.taskStatus === 'failed') return '任务失败'
  if (props.message.taskStatus === 'cancelled') return '任务已中断'
  return n > 0 ? `任务执行中（${n} 步）` : '任务执行中'
})

const hasText = computed(() => props.message.content.trim().length > 0)

const assistantHtml = computed(() =>
  !isUser.value && hasText.value ? renderMarkdown(props.message.content) : '',
)

const userParts = computed(() =>
  isUser.value ? extractUserMessageParts(props.message.content) : [],
)

const canSpeak = computed(
  () => !isUser.value && hasText.value && !props.message.taskId,
)

const isThisSpeaking = computed(
  () => speakingMessageId.value === props.message.id,
)

const speakLabel = computed(() => {
  if (!isThisSpeaking.value) return '朗读'
  return synthesizing.value ? '合成中…' : '停止'
})

async function onSpeakClick() {
  if (!canSpeak.value) return
  if (isThisSpeaking.value) {
    stopPlayback()
    return
  }
  try {
    await speakAssistantText(props.message.content, props.message.id)
  } catch {
    /* speakError 在 composable 中 */
  }
}

async function onCopyClick() {
  try {
    await navigator.clipboard.writeText(props.message.content)
  } catch {
    /* 剪贴板写入失败 */
  }
}
</script>

<template>
  <article
    class="bubble"
    :class="isUser ? 'bubble--user' : 'bubble--assistant'"
  >
    <header class="bubble__meta">
      <span v-if="senderLabel" class="bubble__sender">{{ senderLabel }}</span>
      <span class="bubble__time">{{ timeLabel }}</span>
      <span v-if="canSpeak" class="bubble__toolbar">
        <button
          type="button"
          class="bubble__icon-btn"
          :disabled="Boolean(speakingMessageId) && !isThisSpeaking"
          :aria-label="speakLabel"
          :title="speakLabel"
          @click="onSpeakClick"
        >
          <span aria-hidden="true">{{ isThisSpeaking ? '⏹' : '▶' }}</span>
        </button>
        <button
          type="button"
          class="bubble__icon-btn"
          aria-label="复制"
          title="复制"
          @click="onCopyClick"
        >
          <span aria-hidden="true">⎘</span>
        </button>
      </span>
    </header>

    <p
      v-if="speakError && failedSpeakMessageId === message.id"
      class="bubble__speak-error"
    >
      {{ speakError }}
    </p>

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
    <div v-else-if="hasText" class="bubble__text bubble__user-content">
      <template v-for="(part, i) in userParts" :key="`${part.type}-${i}`">
        <p v-if="part.type === 'text'" class="bubble__line">{{ part.value }}</p>
        <a
          v-else
          class="bubble__img-wrap bubble__img-wrap--user-markdown"
          :href="part.src"
          target="_blank"
          rel="noopener noreferrer"
        >
          <img
            class="bubble__img"
            :src="part.src"
            :alt="part.alt"
            loading="eager"
            decoding="async"
          />
        </a>
      </template>
    </div>

    <details
      v-if="hasTaskProgress"
      class="bubble__section"
      :open="taskRunning"
    >
      <summary class="bubble__section-summary">
        <span class="bubble__section-summary-text">{{ taskProgressLabel }}</span>
        <span v-if="taskRunning" class="bubble__pulse" />
      </summary>
      <ol v-if="taskSteps.length" class="bubble__task-body">
        <li
          v-for="step in taskSteps"
          :key="step.id"
          class="bubble__task-step"
          :data-status="step.status"
        >
          <span class="bubble__task-dot" />
          <div>
            <p class="bubble__task-label">{{ step.label }}</p>
            <p v-if="step.detail" class="bubble__task-detail">{{ step.detail }}</p>
          </div>
        </li>
      </ol>
      <p v-else class="bubble__section-empty">等待任务开始…</p>
    </details>

    <details v-if="!isUser && thinkingSteps.length" class="bubble__section">
      <summary class="bubble__section-summary">
        <span class="bubble__section-summary-text">{{ thinkingLabel }}</span>
      </summary>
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
  </article>
</template>

<style scoped>
/* ===== 容器 ===== */
.bubble {
  flex: 1;
  min-width: 0;
  max-width: calc(100% - 42px);
  padding: 10px 16px 12px;
  border-radius: 16px;
  word-break: break-word;
  animation: bubble-in 0.3s ease-out;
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
  border-bottom-right-radius: 6px;
  box-shadow: 0 6px 18px rgba(142, 69, 173, 0.2);
}

.bubble--assistant {
  margin-right: auto;
  background: rgba(30, 24, 21, 0.65);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 200, 150, 0.08);
  border-bottom-left-radius: 6px;
  box-shadow:
    0 4px 16px rgba(0, 0, 0, 0.12),
    inset 0 1px 0 rgba(255, 200, 150, 0.05);
}

/* ===== Meta 头部 ===== */
.bubble__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  min-height: 20px;
}

.bubble__sender {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: rgba(240, 232, 224, 0.92);
}

.bubble__time {
  font-size: 11px;
  color: var(--text-faint);
  margin-right: auto;
}

.bubble--user .bubble__time {
  color: rgba(255, 255, 255, 0.55);
}

/* ===== 工具栏 ===== */
.bubble__toolbar {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.bubble__speak-error {
  margin: 0 0 6px;
  font-size: 12px;
  line-height: 1.4;
  color: #f07178;
}

.bubble__icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  color: var(--text-muted);
  transition: color 0.12s ease, background 0.12s ease;
}

.bubble__icon-btn:hover:not(:disabled) {
  color: var(--text);
  background: rgba(255, 255, 255, 0.07);
}

.bubble__icon-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* ===== 图片区域 ===== */
.bubble__images {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 8px;
}

.bubble__img-wrap {
  display: block;
  overflow: hidden;
  border-radius: 12px;
  border: 1px solid var(--border-strong);
  transition: transform 0.12s ease;
}

.bubble__img-wrap:hover {
  transform: scale(1.01);
}

.bubble__img-wrap--user-markdown {
  margin-top: 2px;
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

/* ===== 文字 ===== */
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

/* ===== 通用折叠区块（任务/思考） ===== */
.bubble__section {
  margin-top: 8px;
  border-radius: 10px;
  border: 1px solid rgba(255, 200, 150, 0.06);
  background: rgba(0, 0, 0, 0.12);
  overflow: hidden;
}

.bubble__section-summary {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  cursor: pointer;
  list-style: none;
  user-select: none;
}

.bubble__section-summary::-webkit-details-marker {
  display: none;
}

.bubble__section-summary-text::before {
  content: '▶';
  display: inline-block;
  margin-right: 4px;
  font-size: 10px;
  transition: transform 0.12s ease;
}

.bubble__section[open] .bubble__section-summary-text::before {
  transform: rotate(90deg);
}

.bubble__pulse {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #818cf8;
  animation: pulse 1.2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.3; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1.15); }
}

/* ===== 任务步骤 ===== */
.bubble__task-body {
  margin: 0;
  padding: 4px 10px 8px 28px;
  list-style: none;
  border-top: 1px solid rgba(255, 255, 255, 0.05);
}

.bubble__section-empty {
  margin: 0;
  padding: 4px 10px 8px;
  font-size: 12px;
  color: var(--text-muted);
  border-top: 1px solid rgba(255, 255, 255, 0.05);
}

.bubble__task-step {
  position: relative;
  padding: 6px 0 6px 14px;
}

.bubble__task-step + .bubble__task-step {
  border-top: 1px solid rgba(255, 255, 255, 0.04);
}

.bubble__task-dot {
  position: absolute;
  left: 0;
  top: 11px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--border-strong);
}

.bubble__task-step[data-status='running'] .bubble__task-dot {
  background: #818cf8;
  box-shadow: 0 0 5px rgba(129, 140, 248, 0.5);
}

.bubble__task-step[data-status='done'] .bubble__task-dot {
  background: #34d399;
}

.bubble__task-step[data-status='error'] .bubble__task-dot {
  background: #f87171;
}

.bubble__task-label {
  margin: 0 0 1px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
}

.bubble__task-detail {
  margin: 0;
  font-size: 11px;
  line-height: 1.5;
  white-space: pre-wrap;
  color: var(--text-faint);
}

/* ===== 思考过程 ===== */
.bubble__thinking-body {
  padding: 0 10px 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-top: 1px solid rgba(255, 255, 255, 0.05);
}

.bubble__thinking-step + .bubble__thinking-step {
  padding-top: 8px;
  border-top: 1px solid rgba(255, 255, 255, 0.04);
}

.bubble__thinking-round {
  margin: 0 0 2px;
  font-size: 11px;
  font-weight: 600;
  color: var(--text-faint);
}

.bubble__thinking-text {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
  color: var(--text-muted);
}
</style>
