<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  deleteCosyVoice2ReferenceAudio,
  fetchCosyVoice2ReferenceAudios,
  updateCosyVoice2Config,
  uploadCosyVoice2ReferenceAudio,
  type CosyVoice2ReferenceAudioItem,
  type VoicePublicConfig,
} from '@/api/client'

const props = defineProps<{
  voice: VoicePublicConfig
}>()

const emit = defineEmits<{
  refresh: []
}>()

const items = ref<CosyVoice2ReferenceAudioItem[]>([])
const loading = ref(false)
const uploading = ref(false)
const saving = ref(false)
const deletingId = ref('')
const error = ref('')
const sampleText = ref('')
const selectedFile = ref<File | null>(null)
const activateOnSetDefault = ref(false)

const configured = computed(() => Boolean(props.voice.cosyvoice2Configured))
const synthesisReady = computed(() => Boolean(props.voice.cosyvoice2SynthesisConfigured))
const activeReferenceId = computed(() => props.voice.cosyvoice2ReferenceAudioId || '')
const isCurrentProvider = computed(() => props.voice.provider === 'cosyvoice2')

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  selectedFile.value = input.files?.[0] ?? null
}

async function loadItems() {
  if (!configured.value) {
    items.value = []
    return
  }
  loading.value = true
  error.value = ''
  try {
    items.value = await fetchCosyVoice2ReferenceAudios()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载参考音频失败'
  } finally {
    loading.value = false
  }
}

async function onUpload() {
  if (!selectedFile.value) {
    error.value = '请先选择参考音频文件'
    return
  }
  if (!sampleText.value.trim()) {
    error.value = '请填写参考音频对应文本'
    return
  }
  uploading.value = true
  error.value = ''
  try {
    await uploadCosyVoice2ReferenceAudio({
      file: selectedFile.value,
      text: sampleText.value.trim(),
      setDefault: true,
      setAsCurrentProvider: activateOnSetDefault.value,
    })
    selectedFile.value = null
    sampleText.value = ''
    await Promise.all([loadItems(), emitRefresh()])
  } catch (e) {
    error.value = e instanceof Error ? e.message : '上传参考音频失败'
  } finally {
    uploading.value = false
  }
}

async function emitRefresh() {
  emit('refresh')
}

async function setDefault(item: CosyVoice2ReferenceAudioItem, activateProvider = false) {
  saving.value = true
  error.value = ''
  try {
    await updateCosyVoice2Config({
      referenceAudioId: item.id,
      setAsCurrentProvider: activateProvider,
    })
    await emitRefresh()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '更新默认参考音频失败'
  } finally {
    saving.value = false
  }
}

async function removeItem(item: CosyVoice2ReferenceAudioItem) {
  if (!confirm(`确定删除参考音频「${item.audioName || item.id}」？`)) return
  deletingId.value = item.id
  error.value = ''
  try {
    await deleteCosyVoice2ReferenceAudio(item.id)
    if (activeReferenceId.value === item.id) {
      await updateCosyVoice2Config({ referenceAudioId: '' })
      await emitRefresh()
    }
    await loadItems()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '删除参考音频失败'
  } finally {
    deletingId.value = ''
  }
}

watch(
  () => [props.voice.cosyvoice2Configured, props.voice.cosyvoice2ReferenceAudioId].join(':'),
  () => {
    void loadItems()
  },
)

onMounted(() => {
  void loadItems()
})
</script>

<template>
  <section class="cosy-panel">
    <div class="cosy-panel__head">
      <div>
        <p class="cosy-panel__eyebrow">CosyVoice2</p>
        <h4 class="cosy-panel__title">参考音频与默认复刻源</h4>
      </div>
      <span class="cosy-panel__badge" :class="configured ? 'cosy-panel__badge--ok' : 'cosy-panel__badge--warn'">
        {{ configured ? '已接入' : '待配置' }}
      </span>
    </div>

    <p class="cosy-panel__hint">
      当前模型 {{ voice.cosyvoice2.model || 'CosyVoice2-0.5B' }}，
      默认模式 {{ voice.cosyvoice2.mode || 'natural_language_replication' }}，
      输出 {{ voice.cosyvoice2.outputFormat || 'mp3' }}。
    </p>

    <dl class="cosy-panel__meta">
      <div>
        <dt>默认参考音频</dt>
        <dd>{{ activeReferenceId || '未设置' }}</dd>
      </div>
      <div>
        <dt>当前语音 provider</dt>
        <dd>{{ isCurrentProvider ? 'cosyvoice2' : voice.provider }}</dd>
      </div>
      <div>
        <dt>可直接合成</dt>
        <dd>{{ synthesisReady ? '是' : '否' }}</dd>
      </div>
    </dl>

    <p v-if="!configured" class="cosy-panel__empty">
      先在 <code>resources/config.local.json</code> 填写 <code>voice.cosyvoice2.baseUrl</code> 和
      <code>voice.cosyvoice2.token</code>，然后这里就能直接上传与管理参考音频。
    </p>

    <template v-else>
      <div class="cosy-upload">
        <label class="cosy-upload__field">
          <span>参考音频文件</span>
          <input type="file" accept="audio/*,.wav,.mp3,.m4a" @change="onFileChange" />
        </label>
        <label class="cosy-upload__field">
          <span>对应文本</span>
          <textarea
            v-model="sampleText"
            rows="3"
            maxlength="400"
            placeholder="填写参考音频中的朗读文本，上传后可直接设为默认复刻源。"
          />
        </label>
        <label class="cosy-upload__toggle">
          <input v-model="activateOnSetDefault" type="checkbox" />
          <span>上传后同时切为当前语音 provider</span>
        </label>
        <button
          type="button"
          class="cosy-upload__submit"
          :disabled="uploading"
          @click="onUpload"
        >
          {{ uploading ? '上传中…' : '上传并设为默认' }}
        </button>
      </div>

      <p v-if="loading" class="cosy-panel__status">正在读取参考音频列表…</p>
      <p v-else-if="error" class="cosy-panel__error">{{ error }}</p>
      <p v-else-if="!items.length" class="cosy-panel__empty">还没有参考音频，先上传一条即可开始复刻。</p>

      <ul v-else class="cosy-list">
        <li
          v-for="item in items"
          :key="item.id"
          class="cosy-item"
          :class="{ 'cosy-item--active': item.id === activeReferenceId }"
        >
          <div class="cosy-item__main">
            <div class="cosy-item__top">
              <strong>{{ item.audioName || item.id }}</strong>
              <span v-if="item.id === activeReferenceId" class="cosy-item__tag">当前默认</span>
            </div>
            <p class="cosy-item__text">{{ item.text || '无文本说明' }}</p>
            <p class="cosy-item__meta">{{ item.id }}<span v-if="item.createdAt"> · {{ item.createdAt }}</span></p>
          </div>
          <div class="cosy-item__actions">
            <button
              type="button"
              class="cosy-item__btn"
              :disabled="saving"
              @click="setDefault(item, false)"
            >
              设为默认
            </button>
            <button
              type="button"
              class="cosy-item__btn cosy-item__btn--secondary"
              :disabled="saving"
              @click="setDefault(item, true)"
            >
              默认并启用
            </button>
            <button
              type="button"
              class="cosy-item__btn cosy-item__btn--danger"
              :disabled="deletingId === item.id"
              @click="removeItem(item)"
            >
              {{ deletingId === item.id ? '删除中…' : '删除' }}
            </button>
          </div>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.cosy-panel {
  margin-top: 18px;
  padding: 18px;
  border-radius: 18px;
  border: 1px solid rgba(18, 28, 45, 0.08);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(243, 247, 255, 0.92));
}

.cosy-panel__head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: start;
}

.cosy-panel__eyebrow {
  margin: 0 0 4px;
  font-size: 12px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #66748c;
}

.cosy-panel__title {
  margin: 0;
  font-size: 18px;
  color: #132033;
}

.cosy-panel__badge {
  padding: 6px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.cosy-panel__badge--ok {
  background: rgba(31, 158, 95, 0.12);
  color: #157247;
}

.cosy-panel__badge--warn {
  background: rgba(201, 140, 28, 0.14);
  color: #99620f;
}

.cosy-panel__hint,
.cosy-panel__empty,
.cosy-panel__status,
.cosy-panel__error {
  margin: 12px 0 0;
  color: #5d6b80;
}

.cosy-panel__error {
  color: #aa3a3a;
}

.cosy-panel__meta {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin: 16px 0 0;
}

.cosy-panel__meta div {
  padding: 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(18, 28, 45, 0.08);
}

.cosy-panel__meta dt {
  font-size: 12px;
  color: #7a8699;
}

.cosy-panel__meta dd {
  margin: 6px 0 0;
  color: #162234;
  word-break: break-all;
}

.cosy-upload {
  display: grid;
  gap: 12px;
  margin-top: 16px;
  padding: 16px;
  border-radius: 16px;
  background: rgba(247, 249, 253, 0.92);
}

.cosy-upload__field {
  display: grid;
  gap: 8px;
  color: #26364a;
}

.cosy-upload__field input,
.cosy-upload__field textarea {
  width: 100%;
  border: 1px solid rgba(18, 28, 45, 0.12);
  border-radius: 12px;
  padding: 10px 12px;
  background: #fff;
  color: #162234;
}

.cosy-upload__toggle {
  display: flex;
  gap: 8px;
  align-items: center;
  color: #425167;
}

.cosy-upload__submit,
.cosy-item__btn {
  border: none;
  border-radius: 999px;
  padding: 10px 16px;
  background: #1d5cff;
  color: #fff;
  cursor: pointer;
}

.cosy-item__btn--secondary {
  background: #1d7f6e;
}

.cosy-item__btn--danger {
  background: #c34747;
}

.cosy-upload__submit:disabled,
.cosy-item__btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.cosy-list {
  list-style: none;
  padding: 0;
  margin: 16px 0 0;
  display: grid;
  gap: 12px;
}

.cosy-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: start;
  padding: 16px;
  border-radius: 16px;
  border: 1px solid rgba(18, 28, 45, 0.08);
  background: rgba(255, 255, 255, 0.94);
}

.cosy-item--active {
  border-color: rgba(29, 92, 255, 0.28);
  box-shadow: 0 10px 28px rgba(29, 92, 255, 0.08);
}

.cosy-item__top {
  display: flex;
  gap: 10px;
  align-items: center;
}

.cosy-item__tag {
  font-size: 12px;
  color: #1953df;
  background: rgba(29, 92, 255, 0.12);
  border-radius: 999px;
  padding: 4px 8px;
}

.cosy-item__text,
.cosy-item__meta {
  margin: 8px 0 0;
  color: #516075;
}

.cosy-item__meta {
  font-size: 12px;
}

.cosy-item__actions {
  display: grid;
  gap: 8px;
}

@media (max-width: 900px) {
  .cosy-panel__meta {
    grid-template-columns: 1fr;
  }

  .cosy-item {
    grid-template-columns: 1fr;
  }

  .cosy-item__actions {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
