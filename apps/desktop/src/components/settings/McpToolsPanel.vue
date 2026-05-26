<script setup lang="ts">
import { computed, ref } from 'vue'
import type { McpStatus } from '@/api/client'

const props = defineProps<{
  mcp: McpStatus
}>()

const SERVER_LABELS: Record<string, string> = {
  builtin: '内置',
  filesystem: '文件系统',
  windows: 'Windows 桌面',
  wechat: '微信',
}

const expanded = ref<Record<string, boolean>>({})

const serverGroups = computed(() => {
  const ids = new Set<string>([
    ...props.mcp.configuredServers,
    ...props.mcp.connected,
    ...Object.keys(props.mcp.errors ?? {}),
  ])
  if (props.mcp.connected.includes('builtin')) {
    ids.add('builtin')
  }

  const byServer = new Map<string, McpStatus['tools']>()
  for (const tool of props.mcp.tools ?? []) {
    const list = byServer.get(tool.server) ?? []
    list.push(tool)
    byServer.set(tool.server, list)
  }

  return [...ids].sort((a, b) => {
    if (a === 'builtin') return -1
    if (b === 'builtin') return 1
    return a.localeCompare(b)
  }).map((id) => ({
    id,
    label: SERVER_LABELS[id] ?? id,
    connected: props.mcp.connected.includes(id),
    error: props.mcp.errors?.[id],
    tools: (byServer.get(id) ?? []).sort((a, b) => a.name.localeCompare(b.name)),
  }))
})

const anyExpanded = computed(() => Object.values(expanded.value).some(Boolean))

function serverLabel(id: string) {
  return SERVER_LABELS[id] ?? id
}

function isExpanded(id: string) {
  return Boolean(expanded.value[id])
}

function toggleServer(id: string) {
  expanded.value = { ...expanded.value, [id]: !expanded.value[id] }
}

function toggleAll() {
  if (anyExpanded.value) {
    expanded.value = {}
    return
  }
  const next: Record<string, boolean> = {}
  for (const g of serverGroups.value) {
    if (g.tools.length) next[g.id] = true
  }
  expanded.value = next
}
</script>

<template>
  <section class="mcp-panel">
    <div class="mcp-panel__head">
      <h3 class="mcp-panel__title">MCP 工具</h3>
      <button
        v-if="mcp.toolCount > 0"
        type="button"
        class="mcp-panel__toggle-all"
        @click="toggleAll"
      >
        {{ anyExpanded ? '收起列表' : '展开列表' }}
      </button>
    </div>

    <dl class="mcp-panel__summary">
      <div class="mcp-summary__row">
        <dt>状态</dt>
        <dd>
          <span
            class="mcp-badge"
            :class="mcp.active ? 'mcp-badge--ok' : 'mcp-badge--warn'"
          >
            {{ mcp.active ? '已连接' : '未就绪' }}
          </span>
        </dd>
      </div>
      <div class="mcp-summary__row">
        <dt>工具总数</dt>
        <dd>{{ mcp.toolCount }}</dd>
      </div>
      <div v-if="mcp.configuredServers.length" class="mcp-summary__row">
        <dt>已配置</dt>
        <dd>{{ mcp.configuredServers.map(serverLabel).join('、') }}</dd>
      </div>
    </dl>

    <div v-if="serverGroups.length" class="mcp-servers">
      <div v-for="group in serverGroups" :key="group.id" class="mcp-server">
        <button
          type="button"
          class="mcp-server__head"
          :disabled="!group.tools.length"
          @click="toggleServer(group.id)"
        >
          <svg
            class="mcp-server__chevron"
            :class="{ 'mcp-server__chevron--open': isExpanded(group.id) }"
            width="10"
            height="10"
            viewBox="0 0 10 10"
            aria-hidden="true"
          >
            <path
              d="M3.5 2l3 3-3 3"
              stroke="currentColor"
              stroke-width="1.3"
              fill="none"
              stroke-linecap="round"
            />
          </svg>
          <span class="mcp-server__name">{{ group.label }}</span>
          <span class="mcp-server__id">{{ group.id }}</span>
          <span
            class="mcp-badge mcp-server__badge"
            :class="
              group.error
                ? 'mcp-badge--bad'
                : group.connected
                  ? 'mcp-badge--ok'
                  : 'mcp-badge--warn'
            "
          >
            {{ group.error ? '失败' : group.connected ? '已连接' : '未连接' }}
          </span>
          <span class="mcp-server__count">{{ group.tools.length }} 个工具</span>
        </button>

        <p v-if="group.error" class="mcp-server__error">{{ group.error }}</p>

        <ul v-show="isExpanded(group.id) && group.tools.length" class="mcp-tool-list">
          <li v-for="tool in group.tools" :key="tool.name" class="mcp-tool">
            <p class="mcp-tool__name">
              <code>{{ tool.name }}</code>
            </p>
            <p v-if="tool.mcpTool && tool.name !== `${group.id}__${tool.mcpTool}`" class="mcp-tool__alias">
              MCP：{{ tool.mcpTool }}
            </p>
            <p v-if="tool.description" class="mcp-tool__desc">{{ tool.description }}</p>
          </li>
        </ul>
      </div>
    </div>

    <p v-else class="mcp-panel__empty">暂无 MCP 服务配置</p>
  </section>
</template>

<style scoped>
.mcp-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.mcp-panel__title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  letter-spacing: 0.04em;
}

.mcp-panel__toggle-all {
  padding: 4px 10px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font-size: 11px;
  color: var(--text-muted);
  background: transparent;
  cursor: pointer;
  transition: color 0.15s ease, background 0.15s ease;
}

.mcp-panel__toggle-all:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
}

.mcp-panel__summary {
  margin: 0 0 12px;
}

.mcp-summary__row {
  display: grid;
  grid-template-columns: 88px 1fr;
  gap: 12px;
  padding: 8px 0;
  font-size: 13px;
  border-top: 1px solid var(--border);
}

.mcp-summary__row:first-of-type {
  border-top: none;
  padding-top: 0;
}

.mcp-summary__row dt {
  margin: 0;
  color: var(--text-faint);
}

.mcp-summary__row dd {
  margin: 0;
  color: var(--text);
  word-break: break-all;
}

.mcp-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 500;
}

.mcp-badge--ok {
  color: #34d399;
  background: rgba(52, 211, 153, 0.12);
}

.mcp-badge--warn {
  color: #fbbf24;
  background: rgba(251, 191, 36, 0.12);
}

.mcp-badge--bad {
  color: #f87171;
  background: rgba(248, 113, 113, 0.12);
}

.mcp-panel__empty {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.mcp-servers {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mcp-server {
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: rgba(0, 0, 0, 0.15);
  overflow: hidden;
}

.mcp-server__head {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 10px 12px;
  border: none;
  background: transparent;
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease;
}

.mcp-server__head:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.04);
}

.mcp-server__head:disabled {
  cursor: default;
  opacity: 0.85;
}

.mcp-server__chevron {
  flex-shrink: 0;
  color: var(--text-faint);
  transition: transform 0.15s ease;
}

.mcp-server__chevron--open {
  transform: rotate(90deg);
}

.mcp-server__name {
  font-size: 13px;
  font-weight: 600;
}

.mcp-server__id {
  font-size: 11px;
  color: var(--text-faint);
}

.mcp-server__badge {
  margin-left: auto;
  flex-shrink: 0;
}

.mcp-server__count {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--text-muted);
}

.mcp-server__error {
  margin: 0;
  padding: 0 12px 10px 30px;
  font-size: 12px;
  line-height: 1.5;
  color: #f87171;
}

.mcp-tool-list {
  margin: 0;
  padding: 0 12px 10px;
  list-style: none;
  border-top: 1px solid var(--border);
}

.mcp-tool {
  padding: 10px 0 10px 18px;
  border-top: 1px dashed rgba(255, 255, 255, 0.06);
}

.mcp-tool:first-child {
  border-top: none;
}

.mcp-tool__name {
  margin: 0 0 4px;
}

.mcp-tool__name code {
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
  color: var(--accent);
  background: rgba(77, 141, 255, 0.1);
  word-break: break-all;
}

.mcp-tool__alias {
  margin: 0 0 4px;
  font-size: 11px;
  color: var(--text-faint);
}

.mcp-tool__desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-muted);
}
</style>
