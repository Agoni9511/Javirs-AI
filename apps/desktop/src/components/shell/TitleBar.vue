<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { getCurrentWindow } from '@tauri-apps/api/window'
import { displayName } from '@/config'
import { useTaskStore } from '@/features/tasks/store/useTaskStore'
import { useAppStore } from '@/stores/app'
import { usePreferencesStore } from '@/stores/preferences'

const PIN_STORAGE_KEY = 'jarvis-always-on-top'

const app = useAppStore()
const prefs = usePreferencesStore()
const taskStore = useTaskStore()
const { thinkingEnabled } = storeToRefs(prefs)
const { view } = storeToRefs(app)
const { current: currentTask, polling: taskPolling } = storeToRefs(taskStore)

const isTauri = computed(() => '__TAURI_INTERNALS__' in window)
const alwaysOnTop = ref(false)
const isSettings = computed(() => view.value === 'settings')
const isTask = computed(() => view.value === 'task')
const titleText = computed(() => {
  if (isSettings.value) return '设置'
  if (isTask.value) return '任务'
  return displayName
})

const statusText = computed(() => {
  if (isTask.value && currentTask.value) {
    const s = currentTask.value.status
    if (s === 'running' || s === 'pending') return taskPolling.value ? '执行中' : '任务'
    if (s === 'completed') return '已完成'
    if (s === 'failed') return '失败'
    if (s === 'cancelled') return '已中断'
  }
  return thinkingEnabled.value ? '思考' : '在线'
})

/** 完整说明放在 tooltip，栏内只显示短标签避免挤占标题 */
const statusTitle = computed(() => {
  if (isTask.value && currentTask.value) {
    const s = currentTask.value.status
    if (s === 'running' || s === 'pending') return '任务执行中'
    if (s === 'completed') return '任务已完成'
    if (s === 'failed') return '任务失败'
    if (s === 'cancelled') return '任务已中断'
    return '任务'
  }
  return thinkingEnabled.value ? '深度思考已开启' : '在线'
})

function onBrandClick() {
  if (isSettings.value || isTask.value) app.openChat()
}

async function applyAlwaysOnTop(value: boolean) {
  if (!isTauri.value) return
  await getCurrentWindow().setAlwaysOnTop(value)
  alwaysOnTop.value = value
  localStorage.setItem(PIN_STORAGE_KEY, value ? '1' : '0')
}

async function toggleAlwaysOnTop() {
  await applyAlwaysOnTop(!alwaysOnTop.value)
}

async function minimizeWindow() {
  if (!isTauri.value) return
  await getCurrentWindow().minimize()
}

async function toggleMaximizeWindow() {
  if (!isTauri.value) return
  await getCurrentWindow().toggleMaximize()
}

async function closeWindow() {
  if (!isTauri.value) return
  await getCurrentWindow().close()
}

onMounted(async () => {
  if (!isTauri.value) return
  const saved = localStorage.getItem(PIN_STORAGE_KEY) === '1'
  await applyAlwaysOnTop(saved)
})
</script>

<template>
  <header class="title-bar" data-tauri-drag-region>
    <div
      class="title-bar__brand"
      :class="{ 'title-bar__brand--clickable': isSettings || isTask }"
      @click="onBrandClick"
    >
      <span class="title-bar__logo" aria-hidden="true">
        <svg v-if="isSettings || isTask" width="18" height="18" viewBox="0 0 24 24" fill="none">
          <path
            d="M15 6l-6 6 6 6"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
        <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none">
          <path
            d="M12 2L4 7v10l8 5 8-5V7l-8-5z"
            stroke="currentColor"
            stroke-width="1.5"
            stroke-linejoin="round"
          />
          <circle cx="12" cy="12" r="2.5" fill="currentColor" />
        </svg>
      </span>
      <h1 class="title-bar__name">{{ titleText }}</h1>
    </div>

    <div class="title-bar__right">
      <span
        v-if="!isSettings"
        class="title-bar__status"
        :title="statusTitle"
      >
        <span
          class="title-bar__status-dot"
          :class="{
            'title-bar__status-dot--task': isTask,
            'title-bar__status-dot--thinking': thinkingEnabled && !isTask,
          }"
        />
        <span class="title-bar__status-label">{{ statusText }}</span>
      </span>

      <div class="title-bar__controls">
        <button
          v-if="!isSettings && !isTask"
          type="button"
          class="title-bar__control title-bar__control--thinking"
          :class="{ 'title-bar__control--active': thinkingEnabled }"
          :title="thinkingEnabled ? '关闭深度思考' : '开启深度思考'"
          :aria-label="thinkingEnabled ? '关闭深度思考' : '开启深度思考'"
          :aria-pressed="thinkingEnabled"
          @click="prefs.toggleThinkingEnabled()"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true">
            <path
              d="M12 2a7 7 0 0 1 7 7c0 1.74-.64 3.33-1.69 4.55L15 10.24A4 4 0 1 0 8.76 9l-2.26 2.26A7 7 0 0 1 12 2z"
              fill="currentColor"
            />
            <path
              d="M5.64 5.64 4.22 4.22M19.78 4.22l-1.42 1.42M2 12h2M20 12h2M5.64 18.36l-1.42 1.42M19.78 18.36l-1.42-1.42"
              stroke="currentColor"
              stroke-width="1.5"
              stroke-linecap="round"
            />
          </svg>
        </button>
        <button
          type="button"
          class="title-bar__control title-bar__control--settings"
          :class="{ 'title-bar__control--active': isSettings }"
          :title="isSettings ? '返回对话' : '设置'"
          :aria-label="isSettings ? '返回对话' : '设置'"
          :aria-pressed="isSettings"
          @click="app.toggleSettings()"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true">
            <path
              d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z"
              stroke="currentColor"
              stroke-width="1.6"
              fill="none"
            />
            <path
              d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.604.852.997 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"
              stroke="currentColor"
              stroke-width="1.4"
              stroke-linecap="round"
              stroke-linejoin="round"
              fill="none"
            />
          </svg>
        </button>
        <template v-if="isTauri">
          <button
            type="button"
            class="title-bar__control title-bar__control--pin"
            :class="{ 'title-bar__control--pin-active': alwaysOnTop }"
            :title="alwaysOnTop ? '取消置顶' : '窗口置顶'"
            :aria-label="alwaysOnTop ? '取消置顶' : '窗口置顶'"
            :aria-pressed="alwaysOnTop"
            @click="toggleAlwaysOnTop"
          >
            <svg width="12" height="12" viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M12 2v6M9 5l3-3 3 3M5 9h14l-1.5 11h-11L5 9z"
                stroke="currentColor"
                stroke-width="1.6"
                stroke-linecap="round"
                stroke-linejoin="round"
                fill="none"
              />
            </svg>
          </button>
          <button
            type="button"
            class="title-bar__control"
            title="最小化"
            aria-label="最小化"
            @click="minimizeWindow"
          >
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <path d="M1 5h8" stroke="currentColor" stroke-width="1.2" />
            </svg>
          </button>
          <button
            type="button"
            class="title-bar__control"
            title="最大化"
            aria-label="最大化"
            @click="toggleMaximizeWindow"
          >
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <rect
                x="1.5"
                y="1.5"
                width="7"
                height="7"
                rx="0.5"
                stroke="currentColor"
                stroke-width="1.2"
                fill="none"
              />
            </svg>
          </button>
          <button
            type="button"
            class="title-bar__control title-bar__control--close"
            title="关闭"
            aria-label="关闭"
            @click="closeWindow"
          >
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <path
                d="M2 2l6 6M8 2L2 8"
                stroke="currentColor"
                stroke-width="1.2"
                stroke-linecap="round"
              />
            </svg>
          </button>
        </template>
      </div>
    </div>
  </header>
</template>

<style scoped>
.title-bar {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px 10px 20px;
  border-bottom: 1px solid var(--border);
  background: rgba(16, 20, 28, 0.85);
  backdrop-filter: blur(12px);
  user-select: none;
}

.title-bar__brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1;
  min-width: 0;
}

.title-bar__brand--clickable {
  cursor: pointer;
}

.title-bar__logo {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: var(--radius-sm);
  color: var(--accent);
  background: var(--accent-soft);
  box-shadow: 0 0 20px var(--accent-soft);
}

.title-bar__name {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1.2;
}

.title-bar__right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  -webkit-app-region: no-drag;
}

.title-bar__status {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  min-width: 3.25rem;
  justify-content: flex-end;
}

.title-bar__status-label {
  font-size: 12px;
  color: var(--text-muted);
  white-space: nowrap;
  line-height: 1;
}

.title-bar__status-dot {
  flex-shrink: 0;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 8px rgba(52, 211, 153, 0.5);
}

.title-bar__status-dot--thinking {
  background: var(--accent);
  box-shadow: 0 0 8px var(--accent-soft);
}

.title-bar__status-dot--task {
  background: var(--accent);
  box-shadow: 0 0 8px var(--accent-soft);
  animation: title-bar-pulse 1.2s ease-in-out infinite;
}

@keyframes title-bar-pulse {
  0%,
  100% {
    opacity: 0.5;
    transform: scale(0.9);
  }
  50% {
    opacity: 1;
    transform: scale(1.15);
  }
}

.title-bar__controls {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.title-bar__control {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 28px;
  border: none;
  border-radius: 6px;
  color: var(--text-muted);
  background: transparent;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.title-bar__control:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.08);
}

.title-bar__control--active,
.title-bar__control--pin-active {
  color: var(--accent);
  background: var(--accent-soft);
}

.title-bar__control--active:hover,
.title-bar__control--pin-active:hover {
  color: var(--accent-hover);
  background: rgba(77, 141, 255, 0.2);
}

.title-bar__control--close:hover {
  color: #fff;
  background: #e81123;
}
</style>
