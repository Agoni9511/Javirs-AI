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
        v-for="msg in messages"
        :key="msg.id"
        class="message-row"
        :class="`message-row--${msg.role}`"
      >
        <div
          v-if="msg.role === 'assistant'"
          class="message-row__avatar message-row__avatar--assistant"
          :title="displayName"
        >
          {{ assistantLabel }}
        </div>

        <MessageBubble :message="msg" />

        <div
          v-if="msg.role === 'user'"
          class="message-row__avatar message-row__avatar--user"
          title="你"
        >
          我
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
  gap: 16px;
  max-width: var(--message-max);
  margin: 0 auto;
  width: 100%;
  min-height: min(100%, 200px);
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
  background: var(--accent-soft);
  border: 1px solid rgba(77, 141, 255, 0.2);
}

.message-row__avatar--user {
  color: #c8d4f0;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid var(--border-strong);
}

.typing {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-radius: var(--radius);
  border-bottom-left-radius: 4px;
  background: var(--assistant-bubble);
  border: 1px solid var(--border);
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
