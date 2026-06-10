<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  fetchLatestTrace,
  type LatestTraceResponse,
  type TraceSpan,
} from '@/api/client'

const loading = ref(false)
const error = ref('')
const data = ref<LatestTraceResponse | null>(null)
let pollTimer: ReturnType<typeof setInterval> | null = null

const trace = computed(() => data.value?.trace ?? null)

const kindLabel = computed(() => {
  const kind = trace.value?.kind
  if (kind === 'chat') return '对话'
  if (kind === 'task') return '任务'
  return kind ?? '—'
})

const statusTone = computed(() => {
  if (!trace.value) return 'warn'
  return trace.value.status === 'ok' ? 'ok' : 'bad'
})

function spanDepth(span: TraceSpan, byId: Map<string, TraceSpan>): number {
  let depth = 0
  let parentId = span.parentId
  const seen = new Set<string>()
  while (parentId) {
    if (seen.has(parentId)) break
    seen.add(parentId)
    depth += 1
    parentId = byId.get(parentId)?.parentId ?? null
  }
  return depth
}

const waterfallRows = computed(() => {
  const current = trace.value
  if (!current || current.spans.length === 0) return []

  const total = Math.max(current.totalMs, 1)
  const byId = new Map(current.spans.map((span) => [span.id, span]))

  return [...current.spans]
    .sort((a, b) => a.startMs - b.startMs || a.durationMs - b.durationMs)
    .map((span) => ({
      ...span,
      depth: spanDepth(span, byId),
      leftPct: (span.startMs / total) * 100,
      widthPct: Math.max((span.durationMs / total) * 100, 0.6),
      tone: spanTone(span.name),
    }))
})

function spanTone(name: string): string {
  if (name.startsWith('mcp.')) return 'tool'
  if (name.startsWith('llm.')) return 'llm'
  if (name.startsWith('context.')) return 'context'
  if (name.startsWith('agent.')) return 'agent'
  if (name.startsWith('task.')) return 'task'
  return 'default'
}

function formatMs(ms: number): string {
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)}s`
  return `${Math.round(ms)}ms`
}

function formatTime(ts: number): string {
  return new Intl.DateTimeFormat('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(ts)
}

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    data.value = await fetchLatestTrace()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void refresh()
  pollTimer = setInterval(() => {
    void refresh()
  }, 4000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<template>
  <div class="trace-panel">
    <div class="trace-panel__toolbar">
      <p class="trace-panel__hint">
        仅保留内存中<strong>最近一次</strong> chat 或 task 请求的步骤耗时，不写入磁盘。发一条对话或跑一个任务后点刷新即可查看。
      </p>
      <button type="button" class="trace-panel__refresh" :disabled="loading" @click="refresh">
        {{ loading ? '刷新中…' : '刷新' }}
      </button>
    </div>

    <p v-if="error" class="trace-panel__error">{{ error }}</p>

    <template v-else-if="data && !data.traceEnabled">
      <p class="trace-panel__empty">
        性能追踪已在配置中关闭（<code>debug.traceEnabled: false</code>）。修改
        <code>config.local.json</code> 后重启 API。
      </p>
    </template>

    <template v-else-if="!trace">
      <p class="trace-panel__empty">尚无追踪数据。请先完成一次对话或任务。</p>
    </template>

    <template v-else>
      <section class="trace-summary">
        <div class="trace-summary__row">
          <span class="trace-summary__label">类型</span>
          <span>{{ kindLabel }}</span>
        </div>
        <div class="trace-summary__row">
          <span class="trace-summary__label">摘要</span>
          <span class="trace-summary__summary">{{ trace.summary }}</span>
        </div>
        <div class="trace-summary__row">
          <span class="trace-summary__label">总耗时</span>
          <span>{{ formatMs(trace.totalMs) }}</span>
        </div>
        <div class="trace-summary__row">
          <span class="trace-summary__label">时间</span>
          <span>{{ formatTime(trace.startedAt) }}</span>
        </div>
        <div class="trace-summary__row">
          <span class="trace-summary__label">状态</span>
          <span class="settings-badge" :class="`settings-badge--${statusTone}`">
            {{ trace.status === 'ok' ? '成功' : '异常' }}
          </span>
        </div>
      </section>

      <section class="trace-waterfall">
        <h4 class="trace-waterfall__title">Waterfall</h4>
        <div class="trace-waterfall__axis">
          <span>0</span>
          <span>{{ formatMs(trace.totalMs / 2) }}</span>
          <span>{{ formatMs(trace.totalMs) }}</span>
        </div>
        <div
          v-for="row in waterfallRows"
          :key="row.id"
          class="trace-row"
          :style="{ paddingLeft: `${8 + row.depth * 14}px` }"
        >
          <div class="trace-row__meta">
            <span class="trace-row__label">{{ row.label }}</span>
            <span class="trace-row__duration">{{ formatMs(row.durationMs) }}</span>
          </div>
          <div class="trace-row__track">
            <div
              class="trace-row__bar"
              :class="`trace-row__bar--${row.tone}`"
              :style="{ left: `${row.leftPct}%`, width: `${row.widthPct}%` }"
              :title="`${row.name} · ${formatMs(row.durationMs)}`"
            />
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.trace-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.trace-panel__toolbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.trace-panel__hint {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-faint);
  flex: 1;
}

.trace-panel__hint strong {
  color: var(--text-muted);
  font-weight: 600;
}

.trace-panel__refresh {
  flex-shrink: 0;
  padding: 6px 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
  color: var(--text);
  font-size: 12px;
  cursor: pointer;
}

.trace-panel__refresh:disabled {
  opacity: 0.6;
  cursor: default;
}

.trace-panel__error {
  margin: 0;
  color: #f87171;
  font-size: 13px;
}

.trace-panel__empty {
  margin: 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-faint);
}

.trace-panel__empty code {
  font-size: 12px;
}

.trace-summary {
  display: grid;
  gap: 8px;
  padding: 12px 14px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
}

.trace-summary__row {
  display: grid;
  grid-template-columns: 72px 1fr;
  gap: 10px;
  font-size: 13px;
}

.trace-summary__label {
  color: var(--text-faint);
}

.trace-summary__summary {
  word-break: break-word;
}

.trace-waterfall__title {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-muted);
  letter-spacing: 0.04em;
}

.trace-waterfall__axis {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  padding-left: 120px;
  font-size: 11px;
  color: var(--text-faint);
}

.trace-row {
  display: grid;
  grid-template-columns: 120px 1fr;
  gap: 10px;
  align-items: center;
  margin-bottom: 6px;
}

.trace-row__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.trace-row__label {
  font-size: 12px;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.trace-row__duration {
  font-size: 11px;
  color: var(--text-faint);
}

.trace-row__track {
  position: relative;
  height: 18px;
  border-radius: var(--radius-sm);
  background: rgba(148, 163, 184, 0.08);
  overflow: hidden;
}

.trace-row__bar {
  position: absolute;
  top: 2px;
  bottom: 2px;
  min-width: 2px;
  border-radius: 3px;
}

.trace-row__bar--llm {
  background: rgba(96, 165, 250, 0.85);
}

.trace-row__bar--tool {
  background: rgba(251, 146, 60, 0.9);
}

.trace-row__bar--context {
  background: rgba(148, 163, 184, 0.75);
}

.trace-row__bar--agent {
  background: rgba(167, 139, 250, 0.85);
}

.trace-row__bar--task {
  background: rgba(52, 211, 153, 0.85);
}

.trace-row__bar--default {
  background: rgba(226, 232, 240, 0.7);
}
</style>
