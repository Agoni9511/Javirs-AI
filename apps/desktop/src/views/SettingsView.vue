<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiBaseUrl } from '@/config'
import {
  checkHealth,
  fetchLlmConfig,
  fetchMcpStatus,
  fetchVisionConfig,
  type LlmPublicConfig,
  type McpStatus,
  type VisionPublicConfig,
} from '@/api/client'
import EpisodePanel from '@/components/settings/EpisodePanel.vue'
import McpToolsPanel from '@/components/settings/McpToolsPanel.vue'
import { useAppStore } from '@/stores/app'
import { usePreferencesStore } from '@/stores/preferences'

const app = useAppStore()
const prefs = usePreferencesStore()

const loading = ref(true)
const apiOnline = ref(false)
const llm = ref<LlmPublicConfig | null>(null)
const vision = ref<VisionPublicConfig | null>(null)
const mcp = ref<McpStatus | null>(null)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    apiOnline.value = await checkHealth()
    const [llmCfg, visionCfg, mcpStatus] = await Promise.all([
      fetchLlmConfig(),
      fetchVisionConfig(),
      fetchMcpStatus(),
    ])
    llm.value = llmCfg
    vision.value = visionCfg
    mcp.value = mcpStatus
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="settings-view">
    <div class="settings-view__scroll">
      <header class="settings-view__header">
        <h2 class="settings-view__title">设置</h2>
        <p class="settings-view__subtitle">查看连接状态与当前配置</p>
      </header>

      <p v-if="loading" class="settings-view__hint">正在加载…</p>
      <p v-else-if="error" class="settings-view__error">{{ error }}</p>

      <template v-else>
        <section class="settings-section">
          <h3 class="settings-section__title">服务连接</h3>
          <dl class="settings-kv">
            <div class="settings-kv__row">
              <dt>API 地址</dt>
              <dd>{{ apiBaseUrl }}</dd>
            </div>
            <div class="settings-kv__row">
              <dt>API 状态</dt>
              <dd>
                <span
                  class="settings-badge"
                  :class="apiOnline ? 'settings-badge--ok' : 'settings-badge--bad'"
                >
                  {{ apiOnline ? '在线' : '离线' }}
                </span>
              </dd>
            </div>
          </dl>
        </section>

        <section v-if="llm" class="settings-section">
          <h3 class="settings-section__title">大模型</h3>
          <dl class="settings-kv">
            <div class="settings-kv__row">
              <dt>模型</dt>
              <dd>{{ llm.model }}</dd>
            </div>
            <div class="settings-kv__row">
              <dt>厂商 API</dt>
              <dd>{{ llm.baseUrl }}</dd>
            </div>
            <div class="settings-kv__row">
              <dt>API Key</dt>
              <dd>
                <span
                  class="settings-badge"
                  :class="llm.configured ? 'settings-badge--ok' : 'settings-badge--warn'"
                >
                  {{ llm.configured ? '已配置' : '未配置' }}
                </span>
              </dd>
            </div>
            <div class="settings-kv__row">
              <dt>深度思考</dt>
              <dd>
                <label class="settings-toggle">
                  <input
                    type="checkbox"
                    :checked="prefs.thinkingEnabled"
                    @change="
                      prefs.setThinkingEnabled(
                        ($event.target as HTMLInputElement).checked,
                      )
                    "
                  />
                  <span>{{ prefs.thinkingEnabled ? '已开启' : '关闭' }}</span>
                </label>
                <p class="settings-toggle__hint">
                  开启后每条对话会请求模型输出思考过程（更慢、更耗 token）。默认关闭。
                </p>
              </dd>
            </div>
            <div class="settings-kv__row">
              <dt>配置文件默认</dt>
              <dd>{{ llm.thinkingEnabled ? '已开启' : '关闭' }}</dd>
            </div>
            <div v-if="llm.reasoningEffort" class="settings-kv__row">
              <dt>思考强度</dt>
              <dd>{{ llm.reasoningEffort }}</dd>
            </div>
            <div class="settings-kv__row">
              <dt>温度</dt>
              <dd>{{ llm.temperature }}</dd>
            </div>
          </dl>
        </section>

        <section v-if="vision" class="settings-section">
          <h3 class="settings-section__title">视觉服务</h3>
          <p class="settings-toggle__hint settings-section__lead">
            主对话仍用 DeepSeek；看图/生图由 DeepSeek 调用 builtin（Gemini 或百炼千问，见 vision.provider）。
          </p>
          <dl class="settings-kv">
            <div class="settings-kv__row">
              <dt>状态</dt>
              <dd>
                <span
                  class="settings-badge"
                  :class="
                    vision.enabled && vision.configured
                      ? 'settings-badge--ok'
                      : 'settings-badge--warn'
                  "
                >
                  {{
                    !vision.enabled
                      ? '已关闭'
                      : vision.configured
                        ? '已就绪'
                        : '未配置 Key'
                  }}
                </span>
              </dd>
            </div>
            <div class="settings-kv__row">
              <dt>理解模型</dt>
              <dd>{{ vision.understandModel }}</dd>
            </div>
            <div class="settings-kv__row">
              <dt>生图模型</dt>
              <dd>{{ vision.generateModel }}</dd>
            </div>
            <div class="settings-kv__row">
              <dt>Provider</dt>
              <dd>{{ vision.provider }}</dd>
            </div>
          </dl>
        </section>

        <section v-if="mcp" class="settings-section">
          <McpToolsPanel :mcp="mcp" />
        </section>

        <section class="settings-section">
          <EpisodePanel />
        </section>

        <section class="settings-section settings-section--note">
          <h3 class="settings-section__title">修改配置</h3>
          <p class="settings-note">
            编辑项目中的
            <code>resources/config.local.json</code>
            后，重启 Jarvis-API 窗口生效。详见
            <code>resources/配置说明.md</code>。
          </p>
        </section>
      </template>
    </div>

    <footer class="settings-view__footer">
      <button type="button" class="settings-back" @click="app.openChat()">
        返回对话
      </button>
    </footer>
  </div>
</template>

<style scoped>
.settings-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg);
  overflow: hidden;
}

.settings-view__scroll {
  flex: 1;
  overflow-y: auto;
  padding: 20px 16px 12px;
}

.settings-view__header {
  margin-bottom: 20px;
}

.settings-view__title {
  margin: 0 0 6px;
  font-size: 20px;
  font-weight: 600;
}

.settings-view__subtitle {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.settings-view__hint,
.settings-view__error {
  margin: 0;
  font-size: 14px;
  color: var(--text-muted);
}

.settings-view__error {
  color: #f87171;
}

.settings-section {
  margin-bottom: 20px;
  padding: 14px 16px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--assistant-bubble);
}

.settings-section--note {
  background: rgba(77, 141, 255, 0.06);
  border-color: rgba(77, 141, 255, 0.15);
}

.settings-section__title {
  margin: 0 0 12px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  letter-spacing: 0.04em;
}

.settings-kv {
  margin: 0;
}

.settings-kv__row {
  display: grid;
  grid-template-columns: 88px 1fr;
  gap: 12px;
  padding: 8px 0;
  font-size: 13px;
  border-top: 1px solid var(--border);
}

.settings-kv__row:first-of-type {
  border-top: none;
  padding-top: 0;
}

.settings-kv__row dt {
  margin: 0;
  color: var(--text-faint);
}

.settings-kv__row dd {
  margin: 0;
  color: var(--text);
  word-break: break-all;
}

.settings-kv__row--error dd {
  color: #f87171;
}

.settings-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 500;
}

.settings-badge--ok {
  color: #34d399;
  background: rgba(52, 211, 153, 0.12);
}

.settings-badge--warn {
  color: #fbbf24;
  background: rgba(251, 191, 36, 0.12);
}

.settings-badge--bad {
  color: #f87171;
  background: rgba(248, 113, 113, 0.12);
}

.settings-toggle {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  user-select: none;
}

.settings-toggle input {
  width: 16px;
  height: 16px;
  accent-color: var(--accent);
}

.settings-toggle__hint {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-faint);
}

.settings-section__lead {
  margin: 0 0 12px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-faint);
}

.settings-note {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-muted);
}

.settings-note code {
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 12px;
  background: rgba(0, 0, 0, 0.25);
  color: var(--accent);
}

.settings-view__footer {
  flex-shrink: 0;
  padding: 12px 16px 16px;
  border-top: 1px solid var(--border);
  background: rgba(16, 20, 28, 0.85);
}

.settings-back {
  width: 100%;
  padding: 10px 16px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  color: var(--text);
  background: var(--surface-elevated);
  transition: background 0.15s ease, border-color 0.15s ease;
}

.settings-back:hover {
  background: var(--accent-soft);
  border-color: rgba(77, 141, 255, 0.35);
}
</style>
