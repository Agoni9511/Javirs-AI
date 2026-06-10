<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import { usePerceptionController } from '@/features/perception/controller/usePerceptionController'
import { usePerceptionStore } from '@/features/perception/store/usePerceptionStore'
import type { PerceptionMode, PerceptionRuntimeChannels } from '@/types/perception'

const perceptionStore = usePerceptionStore()
const perceptionController = usePerceptionController()
const { status, runtime, events, loading, submitting, error } = storeToRefs(perceptionStore)

const groupedSources = computed(() => {
  const all = status.value?.sources ?? []
  return {
    vision: all.filter((source) => source.modality === 'vision'),
    audio: all.filter((source) => source.modality === 'audio'),
  }
})

const sourceToneLabel = (connected: boolean) => (connected ? '已接入' : '待接入')
const sourceToneClass = (connected: boolean) =>
  connected ? 'perception-badge--ok' : 'perception-badge--warn'

const formatTime = (value: number) =>
  new Intl.DateTimeFormat('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(value)

onMounted(() => {
  if (!status.value && !loading.value) {
    void perceptionController.refresh()
  }
})

const runtimeModeOptions: { value: PerceptionMode; label: string; hint: string }[] = [
  {
    value: 'manual',
    label: '手动',
    hint: '默认不持续采样，助手保留能力但只在你显式触发时使用。',
  },
  {
    value: 'assist',
    label: '辅助',
    hint: '保留最近环境缓冲，适合按任务选择性注入，不会每轮自动抓取。',
  },
  {
    value: 'realtime',
    label: '实时',
    hint: '在发送消息前自动基于当前已启用通道采样环境，再继续推理。',
  },
]

const channelOptions: { key: keyof PerceptionRuntimeChannels; label: string; hint: string }[] = [
  { key: 'screen', label: '屏幕/窗口', hint: '适合桌面代理场景，优先级最高。' },
  { key: 'camera', label: '摄像头', hint: '适合观察外设、实体物体或镜头场景。' },
  { key: 'microphone', label: '麦克风', hint: '先保留运行时开关，后续接真实转写。' },
  { key: 'system_audio', label: '系统音频', hint: '先保留运行时开关，后续接回采转写。' },
]

async function onModeChange(mode: PerceptionMode) {
  await perceptionController.setRuntime({ mode })
}

async function onAutoInjectChange(value: boolean) {
  await perceptionController.setRuntime({ autoInject: value })
}

async function onChannelChange(key: keyof PerceptionRuntimeChannels, value: boolean) {
  await perceptionController.setRuntime({
    channels: {
      [key]: value,
    },
  })
}
</script>

<template>
  <div class="perception-panel">
    <section class="perception-hero">
      <div class="perception-hero__top">
        <div>
          <p class="perception-hero__eyebrow">多模态输入层</p>
          <h3 class="perception-hero__title">
            {{ status?.summary || '准备把环境信息送进推理层。' }}
          </h3>
        </div>
        <div class="perception-panel__actions">
          <button
            type="button"
            class="perception-panel__action"
            :disabled="submitting"
            @click="perceptionController.captureScreen()"
          >
            抓取屏幕
          </button>
          <button
            type="button"
            class="perception-panel__action perception-panel__action--secondary"
            :disabled="submitting"
            @click="perceptionController.captureCamera()"
          >
            抓取摄像头
          </button>
          <button
            type="button"
            class="perception-panel__action perception-panel__action--ghost"
            :disabled="submitting"
            @click="perceptionController.addSampleEvent('audio')"
          >
            模拟听觉事件
          </button>
        </div>
      </div>
      <p class="perception-hero__meta">
        最近缓冲 {{ status?.totalRecentEvents ?? 0 }} 条感知事件，当前阶段先支持统一事件流与上下文注入。
      </p>
    </section>

    <p v-if="loading" class="perception-panel__hint">正在加载感知运行时…</p>
    <p v-else-if="error" class="perception-panel__error">{{ error }}</p>

    <template v-else>
      <section class="perception-section">
        <div class="perception-section__head">
          <h3 class="perception-section__title">运行策略</h3>
          <span class="perception-section__caption">决定助手何时自动带入环境</span>
        </div>
        <div class="perception-mode-grid">
          <button
            v-for="option in runtimeModeOptions"
            :key="option.value"
            type="button"
            class="perception-mode-card"
            :class="{ 'perception-mode-card--active': runtime?.mode === option.value }"
            :disabled="submitting"
            @click="onModeChange(option.value)"
          >
            <span class="perception-mode-card__label">{{ option.label }}</span>
            <span class="perception-mode-card__hint">{{ option.hint }}</span>
          </button>
        </div>

        <label class="perception-toggle">
          <input
            type="checkbox"
            :checked="runtime?.autoInject ?? false"
            :disabled="submitting"
            @change="onAutoInjectChange(($event.target as HTMLInputElement).checked)"
          />
          <span class="perception-toggle__text">
            自动把最近环境摘要注入当前轮推理
          </span>
        </label>
        <p class="perception-toggle__hint">
          关闭后，助手仍然保留这些感知能力，但默认不会把最近环境摘要自动带入回答。
        </p>
      </section>

      <section class="perception-section">
        <div class="perception-section__head">
          <h3 class="perception-section__title">实时通道开关</h3>
          <span class="perception-section__caption">为持续感知预留的运行状态</span>
        </div>
        <div class="perception-channel-list">
          <label
            v-for="channel in channelOptions"
            :key="channel.key"
            class="perception-channel"
          >
            <div>
              <p class="perception-channel__label">{{ channel.label }}</p>
              <p class="perception-channel__hint">{{ channel.hint }}</p>
            </div>
            <input
              type="checkbox"
              :checked="runtime?.channels[channel.key] ?? false"
              :disabled="submitting"
              @change="onChannelChange(channel.key, ($event.target as HTMLInputElement).checked)"
            />
          </label>
        </div>
      </section>

      <section class="perception-section">
        <div class="perception-section__head">
          <h3 class="perception-section__title">视觉通道</h3>
          <span class="perception-section__caption">camera / screen / upload</span>
        </div>
        <div class="perception-grid">
          <article
            v-for="source in groupedSources.vision"
            :key="source.id"
            class="perception-card"
          >
            <div class="perception-card__top">
              <div>
                <p class="perception-card__title">{{ source.title }}</p>
                <p class="perception-card__mode">{{ source.captureMode }}</p>
              </div>
              <span class="perception-badge" :class="sourceToneClass(source.connected)">
                {{ sourceToneLabel(source.connected) }}
              </span>
            </div>
            <p class="perception-card__desc">{{ source.description }}</p>
          </article>
        </div>
      </section>

      <section class="perception-section">
        <div class="perception-section__head">
          <h3 class="perception-section__title">听觉通道</h3>
          <span class="perception-section__caption">microphone / system audio</span>
        </div>
        <div class="perception-grid">
          <article
            v-for="source in groupedSources.audio"
            :key="source.id"
            class="perception-card"
          >
            <div class="perception-card__top">
              <div>
                <p class="perception-card__title">{{ source.title }}</p>
                <p class="perception-card__mode">{{ source.captureMode }}</p>
              </div>
              <span class="perception-badge" :class="sourceToneClass(source.connected)">
                {{ sourceToneLabel(source.connected) }}
              </span>
            </div>
            <p class="perception-card__desc">{{ source.description }}</p>
          </article>
        </div>
      </section>

      <section class="perception-section">
        <div class="perception-section__head">
          <h3 class="perception-section__title">最近感知事件</h3>
          <button
            type="button"
            class="perception-inline-btn"
            @click="perceptionController.refresh()"
          >
            刷新
          </button>
        </div>
        <ol v-if="events.length" class="perception-timeline">
          <li
            v-for="event in events"
            :key="event.id"
            class="perception-event"
          >
            <div class="perception-event__meta">
              <span class="perception-event__source">{{ event.source }}</span>
              <span class="perception-event__kind">{{ event.kind }}</span>
              <span class="perception-event__time">{{ formatTime(event.createdAt) }}</span>
            </div>
            <p class="perception-event__summary">{{ event.summary }}</p>
            <p v-if="event.text" class="perception-event__text">{{ event.text }}</p>
          </li>
        </ol>
        <p v-else class="perception-panel__hint">
          还没有进入缓冲区的感知事件，可以先抓一张屏幕/摄像头单帧，或点上方按钮模拟听觉输入。
        </p>
      </section>

      <section class="perception-section perception-section--note">
        <h3 class="perception-section__title">下一阶段</h3>
        <ul class="perception-roadmap">
          <li>把截图、上传图、摄像头抓帧统一接到同一个视觉解释管线。</li>
          <li>增加麦克风与系统音频转写，把语音和提示音都编译成事件。</li>
          <li>基于最近事件缓冲和当前窗口状态，按任务动态注入模型上下文。</li>
        </ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.perception-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.perception-hero,
.perception-section {
  padding: 16px 18px;
  border-radius: 18px;
  border: 1px solid var(--border);
  background: rgba(23, 29, 40, 0.94);
}

.perception-hero {
  background:
    linear-gradient(135deg, rgba(77, 141, 255, 0.14), rgba(52, 211, 153, 0.08)),
    rgba(23, 29, 40, 0.94);
}

.perception-hero__top,
.perception-section__head,
.perception-card__top,
.perception-event__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.perception-panel__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.perception-panel__action,
.perception-inline-btn {
  padding: 10px 14px;
  border-radius: 12px;
  border: 1px solid rgba(77, 141, 255, 0.2);
  color: var(--text);
  background: rgba(77, 141, 255, 0.12);
  transition: background 0.15s ease, border-color 0.15s ease;
}

.perception-panel__action:hover,
.perception-inline-btn:hover {
  background: rgba(77, 141, 255, 0.18);
  border-color: rgba(77, 141, 255, 0.35);
}

.perception-panel__action--secondary {
  background: rgba(52, 211, 153, 0.1);
  border-color: rgba(52, 211, 153, 0.18);
}

.perception-panel__action--secondary:hover {
  background: rgba(52, 211, 153, 0.16);
  border-color: rgba(52, 211, 153, 0.3);
}

.perception-panel__action--ghost {
  background: rgba(255, 255, 255, 0.04);
  border-color: var(--border);
}

.perception-panel__action--ghost:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: var(--border-strong);
}

.perception-hero__eyebrow,
.perception-card__mode,
.perception-section__caption,
.perception-event__meta {
  color: var(--text-faint);
}

.perception-hero__eyebrow {
  margin: 0 0 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.perception-hero__title {
  margin: 0 0 8px;
  font-size: 19px;
  line-height: 1.5;
}

.perception-hero__meta,
.perception-card__desc,
.perception-event__text,
.perception-panel__hint {
  color: var(--text-muted);
}

.perception-hero__meta,
.perception-card__desc,
.perception-event__text {
  margin: 0;
  line-height: 1.6;
}

.perception-panel__hint,
.perception-panel__error {
  margin: 0;
}

.perception-panel__error {
  color: #f87171;
}

.perception-section__title,
.perception-card__title {
  margin: 0;
  font-weight: 700;
}

.perception-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 12px;
}

.perception-mode-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 12px;
}

.perception-mode-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px;
  border-radius: 16px;
  border: 1px solid var(--border);
  color: var(--text);
  background: rgba(255, 255, 255, 0.02);
  text-align: left;
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}

.perception-mode-card:hover:not(:disabled) {
  transform: translateY(-1px);
  background: rgba(255, 255, 255, 0.04);
}

.perception-mode-card--active {
  border-color: rgba(77, 141, 255, 0.3);
  background: rgba(77, 141, 255, 0.1);
}

.perception-mode-card__label,
.perception-channel__label {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
}

.perception-mode-card__hint,
.perception-channel__hint,
.perception-toggle__hint {
  margin: 0;
  color: var(--text-muted);
  line-height: 1.55;
}

.perception-toggle {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  cursor: pointer;
}

.perception-toggle input,
.perception-channel input {
  width: 16px;
  height: 16px;
  accent-color: var(--accent);
}

.perception-toggle__text {
  font-weight: 600;
}

.perception-toggle__hint {
  margin-top: 8px;
}

.perception-channel-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.perception-channel {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 14px;
  border-radius: 16px;
  border: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.02);
}

.perception-card {
  padding: 14px;
  border-radius: 16px;
  border: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.02);
}

.perception-card__mode {
  margin: 6px 0 0;
  font-size: 12px;
}

.perception-card__desc {
  margin-top: 12px;
}

.perception-badge {
  display: inline-flex;
  padding: 4px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 600;
}

.perception-badge--ok {
  color: #34d399;
  background: rgba(52, 211, 153, 0.12);
}

.perception-badge--warn {
  color: #fbbf24;
  background: rgba(251, 191, 36, 0.12);
}

.perception-timeline {
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
}

.perception-event {
  padding: 12px 0;
  border-top: 1px solid var(--border);
}

.perception-event:first-child {
  border-top: none;
  padding-top: 0;
}

.perception-event__source,
.perception-event__kind {
  text-transform: lowercase;
}

.perception-event__summary {
  margin: 8px 0 0;
  font-size: 14px;
  font-weight: 600;
}

.perception-event__text {
  margin-top: 6px;
  white-space: pre-wrap;
}

.perception-section--note {
  background: rgba(52, 211, 153, 0.06);
  border-color: rgba(52, 211, 153, 0.14);
}

.perception-roadmap {
  margin: 10px 0 0;
  padding-left: 18px;
  line-height: 1.7;
  color: var(--text-muted);
}

@media (max-width: 820px) {
  .perception-hero__top,
  .perception-panel__actions {
    flex-direction: column;
    align-items: stretch;
  }

  .perception-grid {
    grid-template-columns: 1fr;
  }

  .perception-mode-grid {
    grid-template-columns: 1fr;
  }
}
</style>
