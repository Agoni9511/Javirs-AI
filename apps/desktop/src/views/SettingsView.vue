<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { apiBaseUrl } from '@/config'
import {
  checkHealth,
  fetchLlmConfig,
  fetchMcpStatus,
  fetchVisionConfig,
  fetchVoiceConfig,
  type LlmPublicConfig,
  type McpStatus,
  type VisionPublicConfig,
  type VoicePublicConfig,
} from '@/api/client'
import CosyVoice2Panel from '@/components/settings/CosyVoice2Panel.vue'
import EpisodePanel from '@/components/settings/EpisodePanel.vue'
import McpToolsPanel from '@/components/settings/McpToolsPanel.vue'
import PerceptionPanel from '@/components/settings/PerceptionPanel.vue'
import TraceWaterfallPanel from '@/components/settings/TraceWaterfallPanel.vue'
import { getSettingsSections } from '@/features/settings/catalog.js'
import { useAppStore } from '@/stores/app'
import { usePreferencesStore } from '@/stores/preferences'

const app = useAppStore()
const prefs = usePreferencesStore()

const loading = ref(true)
const apiOnline = ref(false)
const llm = ref<LlmPublicConfig | null>(null)
const vision = ref<VisionPublicConfig | null>(null)
const voice = ref<VoicePublicConfig | null>(null)
const mcp = ref<McpStatus | null>(null)
const error = ref('')
const activeSection = ref('overview')

const sections = computed(() =>
  getSettingsSections({
    hasLlm: Boolean(llm.value),
    hasVoice: Boolean(voice.value),
    hasVision: Boolean(vision.value),
    hasMcp: Boolean(mcp.value),
  }),
)

const activeSectionMeta = computed(
  () => sections.value.find((section) => section.id === activeSection.value) ?? sections.value[0],
)

const overviewCards = computed(() => [
  {
    label: 'API',
    value: apiOnline.value ? '在线' : '离线',
    tone: apiOnline.value ? 'ok' : 'bad',
  },
  {
    label: '模型',
    value: llm.value?.model || '未读取',
    tone: llm.value?.configured ? 'ok' : 'warn',
  },
  {
    label: '语音',
    value: voice.value?.enabled ? '已启用' : '已关闭',
    tone: voice.value?.enabled ? 'ok' : 'warn',
  },
  {
    label: '视觉',
    value: vision.value?.enabled ? '已启用' : '已关闭',
    tone: vision.value?.enabled ? 'ok' : 'warn',
  },
])

watch(
  sections,
  (value) => {
    if (!value.some((section) => section.id === activeSection.value)) {
      activeSection.value = value[0]?.id ?? 'overview'
    }
  },
  { immediate: true },
)

async function load() {
  loading.value = true
  error.value = ''
  try {
    apiOnline.value = await checkHealth()
    const [llmCfg, visionCfg, voiceCfg, mcpStatus] = await Promise.all([
      fetchLlmConfig(),
      fetchVisionConfig(),
      fetchVoiceConfig({ checkReachable: true }),
      fetchMcpStatus(),
    ])
    llm.value = llmCfg
    vision.value = visionCfg
    voice.value = voiceCfg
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
    <div class="settings-view__body">
      <aside class="settings-nav">
        <nav class="settings-nav__list" aria-label="设置分类">
          <button
            v-for="section in sections"
            :key="section.id"
            type="button"
            class="settings-nav__item"
            :class="{ 'settings-nav__item--active': activeSection === section.id }"
            @click="activeSection = section.id"
          >
            <span class="settings-nav__title">{{ section.title }}</span>
            <span class="settings-nav__desc">{{ section.description }}</span>
          </button>
        </nav>
      </aside>

      <div class="settings-detail">
        <div class="settings-detail__scroll">
          <header class="settings-detail__header">
            <h3 class="settings-detail__title">{{ activeSectionMeta?.title }}</h3>
          </header>

          <p v-if="loading" class="settings-view__hint">正在加载…</p>
          <p v-else-if="error" class="settings-view__error">{{ error }}</p>

          <template v-else>
            <template v-if="activeSection === 'overview'">
              <section class="settings-summary-grid">
                <article
                  v-for="card in overviewCards"
                  :key="card.label"
                  class="settings-summary-card"
                >
                  <p class="settings-summary-card__label">{{ card.label }}</p>
                  <p class="settings-summary-card__value">{{ card.value }}</p>
                  <span
                    class="settings-badge"
                    :class="`settings-badge--${card.tone}`"
                  >
                    {{ card.tone === 'ok' ? '正常' : card.tone === 'bad' ? '异常' : '关注' }}
                  </span>
                </article>
              </section>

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
            </template>

            <section v-if="activeSection === 'llm' && llm" class="settings-section">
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
                  <dt>自动朗读回复</dt>
                  <dd>
                    <label class="settings-toggle">
                      <input
                        type="checkbox"
                        :checked="prefs.autoSpeakAssistant"
                        @change="
                          prefs.setAutoSpeakAssistant(
                            ($event.target as HTMLInputElement).checked,
                          )
                        "
                      />
                      <span>{{ prefs.autoSpeakAssistant ? '已开启' : '关闭（默认）' }}</span>
                    </label>
                    <p class="settings-toggle__hint">
                      开启后，对话与任务完成时会自动朗读助手正文（不含思考过程）。默认需手动点气泡「朗读」。
                    </p>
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

            <section v-if="activeSection === 'voice' && voice" class="settings-section">
              <h3 class="settings-section__title">语音输出</h3>
              <p class="settings-toggle__hint settings-section__lead">
                贾维斯 API 负责接入语音服务，并按句返回音频片段；当前可切换 OpenAI 兼容 TTS、
                阿里云 CosyVoice2、Qwen-TTS、讯飞在线语音合成，或讯飞超拟人语音合成。
              </p>
              <dl class="settings-kv">
                <div class="settings-kv__row">
                  <dt>模式</dt>
                  <dd>
                    {{ voice.mode === 'batch' ? '批量 zip' : 'WebSocket 流式' }}
                    <span v-if="voice.streamEnabled">（{{ voice.streamUrl }}）</span>
                  </dd>
                </div>
                <div class="settings-kv__row">
                  <dt>接口</dt>
                  <dd>
                    {{
                      voice.provider === 'openai'
                        ? 'openai (/v1/audio/speech)'
                        : voice.provider === 'qwen-tts'
                          ? `qwen-tts (${voice.qwenTts.model || 'qwen3-tts-flash'})`
                        : voice.provider === 'cosyvoice2'
                          ? 'cosyvoice2 (/api/v1/audio/speech)'
                        : voice.provider === 'xfyun-super'
                          ? 'xfyun-super (Super Smart TTS)'
                        : voice.provider === 'xfyun'
                          ? 'xfyun (wss://tts-api.xfyun.cn/v2/tts)'
                          : voice.provider
                    }}
                  </dd>
                </div>
                <div class="settings-kv__row">
                  <dt>功能</dt>
                  <dd>
                    <span
                      class="settings-badge"
                      :class="voice.enabled ? 'settings-badge--ok' : 'settings-badge--warn'"
                    >
                      {{ voice.enabled ? '已启用' : '已关闭' }}
                    </span>
                  </dd>
                </div>
                <div class="settings-kv__row">
                  <dt>语音服务</dt>
                  <dd>{{ voice.common.baseUrl }}</dd>
                </div>
                <div class="settings-kv__row">
                  <dt>连通性</dt>
                  <dd>
                    <span
                      class="settings-badge"
                      :class="
                        !voice.reachabilityChecked
                          ? 'settings-badge--warn'
                          : voice.reachable
                            ? 'settings-badge--ok'
                            : 'settings-badge--bad'
                      "
                    >
                      {{
                        !voice.reachabilityChecked
                          ? '未检查'
                          : voice.reachable
                            ? '可达'
                            : '不可达'
                      }}
                    </span>
                  </dd>
                </div>
                <div class="settings-kv__row">
                  <dt>音色</dt>
                  <dd>
                    {{
                      voice.provider === 'qwen-tts'
                        ? voice.qwenTts.voice || 'Cherry'
                        : voice.provider === 'cosyvoice2'
                        ? voice.cosyvoice2.referenceAudioId || '未设置默认参考音频'
                        : voice.provider === 'xfyun-super'
                        ? voice.xfyunSuper.vcn || '未设置'
                        : voice.provider === 'xfyun'
                        ? voice.xfyun.vcn || '未设置'
                        : '—'
                    }}
                  </dd>
                </div>
                <div v-if="voice.provider === 'qwen-tts'" class="settings-kv__row">
                  <dt>凭据</dt>
                  <dd>
                    <span
                      class="settings-badge"
                      :class="voice.qwenTtsConfigured ? 'settings-badge--ok' : 'settings-badge--warn'"
                    >
                      {{ voice.qwenTtsConfigured ? '已配置' : '未配置' }}
                    </span>
                  </dd>
                </div>
                <div v-if="voice.provider === 'cosyvoice2'" class="settings-kv__row">
                  <dt>凭据</dt>
                  <dd>
                    <span
                      class="settings-badge"
                      :class="voice.cosyvoice2Configured ? 'settings-badge--ok' : 'settings-badge--warn'"
                    >
                      {{ voice.cosyvoice2Configured ? '已配置' : '未配置' }}
                    </span>
                  </dd>
                </div>
                <div v-if="voice.provider === 'xfyun-super'" class="settings-kv__row">
                  <dt>凭据</dt>
                  <dd>
                    <span
                      class="settings-badge"
                      :class="voice.xfyunSuperConfigured ? 'settings-badge--ok' : 'settings-badge--warn'"
                    >
                      {{ voice.xfyunSuperConfigured ? '已配置' : '未配置' }}
                    </span>
                  </dd>
                </div>
                <div v-if="voice.provider === 'xfyun'" class="settings-kv__row">
                  <dt>凭据</dt>
                  <dd>
                    <span
                      class="settings-badge"
                      :class="voice.xfyunConfigured ? 'settings-badge--ok' : 'settings-badge--warn'"
                    >
                      {{ voice.xfyunConfigured ? '已配置' : '未配置' }}
                    </span>
                  </dd>
                </div>
                <div class="settings-kv__row">
                  <dt>语速提示</dt>
                  <dd>{{
                    voice.provider === 'qwen-tts'
                      ? `输出 ${voice.qwenTts.format || 'wav'}，速度 ${voice.qwenTts.speed || 1}`
                      : voice.provider === 'cosyvoice2'
                      ? `输出 ${voice.cosyvoice2.outputFormat || 'mp3'}，速度 ${voice.cosyvoice2.speed || 1}`
                      : voice.provider === 'xfyun-super'
                      ? '由 xfyunSuper.speed / pitch / volume 与 oralLevel 控制'
                      : voice.provider === 'xfyun'
                        ? '由 xfyunSpeed / xfyunPitch / xfyunVolume 控制'
                        : '—'
                  }}</dd>
                </div>
              </dl>
              <p class="settings-note settings-note--tight">
                {{
                  voice.provider === 'qwen-tts'
                    ? 'Qwen-TTS 模式需配置 qwenTts.baseUrl / qwenTts.apiKey，默认模型可用 qwen3-tts-flash，音色由 qwenTts.voice 控制。'
                    : voice.provider === 'cosyvoice2'
                    ? 'CosyVoice2 模式需配置 baseUrl / token，并选择一个默认 referenceAudioId；下方可以直接管理参考音频。'
                    : voice.provider === 'xfyun-super'
                    ? '超拟人模式需在 config.local.json 配置 xfyunSuperAppId / xfyunSuperApiKey / xfyunSuperApiSecret，并将 common.baseUrl 指向讯飞超拟人 WebSocket 地址。'
                    : voice.provider === 'xfyun'
                    ? '讯飞模式需在 config.local.json 配置 xfyunAppId / xfyunApiKey / xfyunApiSecret，可选设置 xfyunVcn。'
                    : '请在 config.local.json 配置当前 provider 所需的鉴权与模型参数。'
                }}
              </p>
              <CosyVoice2Panel :voice="voice" @refresh="load" />
            </section>

            <section v-if="activeSection === 'vision' && vision" class="settings-section">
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

            <section v-if="activeSection === 'tools' && mcp" class="settings-section">
              <McpToolsPanel :mcp="mcp" />
            </section>

            <section v-if="activeSection === 'perception'" class="settings-section settings-section--flush">
              <PerceptionPanel />
            </section>

            <section v-if="activeSection === 'trace'" class="settings-section settings-section--flush">
              <TraceWaterfallPanel />
            </section>

            <section v-if="activeSection === 'memory'" class="settings-section">
              <EpisodePanel />
            </section>

            <section
              v-if="activeSection === 'config'"
              class="settings-section settings-section--note"
            >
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
      </div>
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
  background:
    radial-gradient(circle at top left, rgba(77, 141, 255, 0.08), transparent 28%),
    var(--bg);
  overflow: hidden;
}

.settings-view__body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 14px;
  padding: 16px;
}

.settings-nav,
.settings-detail {
  min-height: 0;
  border-radius: 20px;
  border: 1px solid var(--border);
  background: rgba(19, 24, 34, 0.9);
  box-shadow: var(--shadow-sm);
}

.settings-nav {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.settings-nav__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  overflow-y: auto;
}

.settings-nav__item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border-radius: 14px;
  border: 1px solid transparent;
  color: var(--text);
  background: transparent;
  text-align: left;
  transition: background 0.16s ease, border-color 0.16s ease, transform 0.16s ease;
}

.settings-nav__item:hover {
  background: rgba(255, 255, 255, 0.03);
  border-color: var(--border);
  transform: translateY(-1px);
}

.settings-nav__item--active {
  background: linear-gradient(180deg, rgba(77, 141, 255, 0.12), rgba(77, 141, 255, 0.05));
  border-color: rgba(77, 141, 255, 0.22);
}

.settings-nav__title {
  font-size: 13px;
  font-weight: 700;
}

.settings-nav__desc {
  font-size: 12px;
  line-height: 1.45;
  color: var(--text-faint);
}

.settings-detail {
  overflow: hidden;
}

.settings-detail__scroll {
  height: 100%;
  overflow-y: auto;
  padding: 20px 18px 18px;
  scrollbar-width: thin;
  scrollbar-color: rgba(117, 130, 155, 0.52) transparent;
}

.settings-detail__scroll::-webkit-scrollbar,
.settings-nav__list::-webkit-scrollbar {
  width: 8px;
}

.settings-detail__scroll::-webkit-scrollbar-track,
.settings-nav__list::-webkit-scrollbar-track {
  background: transparent;
}

.settings-detail__scroll::-webkit-scrollbar-thumb,
.settings-nav__list::-webkit-scrollbar-thumb {
  border-radius: var(--radius-pill);
  background: rgba(117, 130, 155, 0.32);
  border: 2px solid transparent;
  background-clip: padding-box;
}

.settings-detail__scroll::-webkit-scrollbar-thumb:hover,
.settings-nav__list::-webkit-scrollbar-thumb:hover {
  background: rgba(117, 130, 155, 0.5);
  background-clip: padding-box;
}

.settings-detail__header {
  margin-bottom: 18px;
}

.settings-detail__title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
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

.settings-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}

.settings-summary-card {
  padding: 14px 16px;
  border-radius: 16px;
  border: 1px solid var(--border);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.03), transparent),
    rgba(28, 35, 48, 0.92);
}

.settings-summary-card__label {
  margin: 0 0 8px;
  font-size: 12px;
  color: var(--text-faint);
}

.settings-summary-card__value {
  margin: 0 0 10px;
  font-size: 16px;
  font-weight: 700;
  line-height: 1.4;
}

.settings-section {
  margin-bottom: 18px;
  padding: 16px 18px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--assistant-bubble);
}

.settings-section--note {
  background: rgba(77, 141, 255, 0.06);
  border-color: rgba(77, 141, 255, 0.15);
}

.settings-section--flush {
  padding: 0;
  border: none;
  background: transparent;
}

.settings-section__title {
  margin: 0 0 12px;
  font-size: 13px;
  font-weight: 700;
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

@media (max-width: 720px) {
  .settings-view__body {
    grid-template-columns: 1fr;
  }

  .settings-nav__list {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .settings-summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
