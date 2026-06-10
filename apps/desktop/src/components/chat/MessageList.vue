<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import MessageBubble from './MessageBubble.vue'
import type { Message } from '@/types/chat'
import { displayName } from '@/config'

const props = defineProps<{
  messages: Message[]
  sending: boolean
}>()

const listRef = ref<HTMLElement | null>(null)

const assistantLabel = computed(() => {
  const name = displayName.trim()
  return name ? name.charAt(0).toUpperCase() : 'J'
})

type RenderItem =
  | { kind: 'separator'; id: string; label: string }
  | { kind: 'message'; id: string; message: Message }

function formatSeparator(ts: number) {
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(ts)
}

const renderItems = computed<RenderItem[]>(() => {
  const items: RenderItem[] = []
  let previousTime = 0
  for (const message of props.messages) {
    const shouldInsert =
      !previousTime || message.createdAt - previousTime > 30 * 60 * 1000
    if (shouldInsert) {
      items.push({
        kind: 'separator',
        id: `sep-${message.id}`,
        label: formatSeparator(message.createdAt),
      })
    }
    items.push({ kind: 'message', id: message.id, message })
    previousTime = message.createdAt
  }
  return items
})

async function scrollToBottom() {
  await nextTick()
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

watch(
  () => props.messages,
  () => scrollToBottom(),
  { deep: true, immediate: true },
)

watch(
  () => props.sending,
  () => scrollToBottom(),
)
</script>

<template>
  <div ref="listRef" class="message-list" role="log" aria-live="polite">
    <div class="message-list__inner">
      <div
        v-for="item in renderItems"
        :key="item.id"
      >
        <div v-if="item.kind === 'separator'" class="message-list__separator">
          <span class="message-list__separator-line" />
          <span class="message-list__separator-label">{{ item.label }}</span>
          <span class="message-list__separator-line" />
        </div>

        <div
          v-else
        class="message-row"
          :class="`message-row--${item.message.role}`"
        >
        <div
            v-if="item.message.role === 'assistant'"
          class="message-row__avatar message-row__avatar--assistant"
          :title="displayName"
        >
          {{ assistantLabel }}
        </div>

          <MessageBubble :message="item.message" />

        <div
            v-if="item.message.role === 'user'"
          class="message-row__avatar message-row__avatar--user"
          title="你"
        >
          我
        </div>
        </div>
      </div>

      <div v-if="sending" class="message-row message-row--assistant">
        <div class="message-row__avatar message-row__avatar--assistant">
          {{ assistantLabel }}
        </div>
        <div class="typing" aria-live="polite">
          <span class="typing__dots" aria-hidden="true">
            <span /><span /><span />
          </span>
          <span class="typing__text">正在思考</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.message-list {
  position: relative;
  z-index: 1;
  flex: 1;
  overflow-y: auto;
  padding: 20px 16px 24px;
}

.message-list__inner {
  display: flex;
  flex-direction: column;
  gap: 18px;
  max-width: var(--message-max);
  margin: 0 auto;
  width: 100%;
  min-height: min(100%, 200px);
}

.message-list__separator {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 4px 0 -2px;
}

.message-list__separator-line {
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.08), transparent);
}

.message-list__separator-label {
  flex-shrink: 0;
  font-size: 11px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-faint);
}

.message-row {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  width: 100%;
}

.message-row--user {
  justify-content: flex-end;
}

.message-row--user :deep(.bubble) {
  flex: 0 1 auto;
  margin-left: 0;
}

.message-row__avatar {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.message-row__avatar--assistant {
  color: var(--accent);
  background: rgba(212, 150, 58, 0.1);
  border: 1px solid rgba(212, 150, 58, 0.16);
}

.message-row__avatar--user {
  color: #e8d8c8;
  background: rgba(240, 232, 224, 0.06);
  border: 1px solid var(--border-strong);
}

.typing {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 18px;
  border-bottom-left-radius: 8px;
  background: rgba(30, 24, 21, 0.65);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 200, 150, 0.08);
  box-shadow: var(--shadow-sm);
}

.typing__text {
  font-size: 13px;
  color: var(--text-muted);
}

.typing__dots {
  display: flex;
  gap: 4px;
  align-items: center;
}

.typing__dots span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  animation: typing-bounce 1.2s ease-in-out infinite;
}

.typing__dots span:nth-child(2) {
  animation-delay: 0.15s;
}

.typing__dots span:nth-child(3) {
  animation-delay: 0.3s;
}

@keyframes typing-bounce {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.45;
  }
  30% {
    transform: translateY(-4px);
    opacity: 1;
  }
}
</style>
