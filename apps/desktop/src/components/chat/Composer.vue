<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { apiBaseUrl } from '@/config'
import { MAX_CHAT_IMAGES, uploadChatImage } from '@/api/client'
import { usePreferencesStore, type SendMode } from '@/stores/preferences'

const props = defineProps<{
  /** 完全禁用输入区（如正在提交任务） */
  disabled?: boolean
  /** 仅锁定输入，发送位可显示为中断 */
  inputLocked?: boolean
  interruptible?: boolean
  interrupting?: boolean
}>()

const emit = defineEmits<{
  send: [payload: { text: string; images?: string[] }]
  abort: []
}>()

type PendingImage = {
  id: string
  localPreview: string
  url?: string
  uploading: boolean
  error?: string
}

/** 后续扩展新模式：在此追加即可 */
const SEND_MODES: { value: SendMode; label: string }[] = [
  { value: 'chat', label: '对话' },
  { value: 'task', label: '任务' },
]

const prefs = usePreferencesStore()
const { sendMode } = storeToRefs(prefs)

const draft = ref('')
const modeOpen = ref(false)
const modeRoot = ref<HTMLElement | null>(null)
const pendingImages = ref<PendingImage[]>([])
const imageUploading = ref(false)
const attachError = ref('')
let handlingFiles = false

function newId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

const currentLabel = computed(
  () => SEND_MODES.find((m) => m.value === sendMode.value)?.label ?? '对话',
)
const modeHint = computed(() =>
  sendMode.value === 'task'
    ? '把复杂目标交给任务模式分步执行'
    : '适合即时提问、追问和附图讨论',
)
const attachmentHint = computed(() => `${pendingImages.value.length}/${MAX_CHAT_IMAGES} 张图片`)

const inputDisabled = computed(() => props.disabled || props.inputLocked)

const canSend = computed(
  () =>
    !inputDisabled.value &&
    !imageUploading.value &&
    (draft.value.trim().length > 0 ||
      pendingImages.value.some((p) => p.url && !p.error)),
)

function onPrimaryAction() {
  if (props.interruptible) {
    emit('abort')
    return
  }
  submit()
}

function previewSrc(item: PendingImage) {
  if (item.url) {
    return item.url.startsWith('http') ? item.url : `${apiBaseUrl}${item.url}`
  }
  return item.localPreview
}

async function onFilesSelected(e: Event) {
  if (handlingFiles) return
  attachError.value = ''
  const input = e.target as HTMLInputElement
  const fileList = input.files
  if (!fileList?.length) {
    return
  }
  if (inputDisabled.value) {
    input.value = ''
    return
  }

  const slots = MAX_CHAT_IMAGES - pendingImages.value.length
  const picked = Array.from(fileList).slice(0, slots)
  input.value = ''

  if (!picked.length) {
    attachError.value = `最多附带 ${MAX_CHAT_IMAGES} 张图片`
    return
  }

  handlingFiles = true
  imageUploading.value = true
  try {
    for (const file of picked) {
      const id = newId()
      let localPreview = ''
      try {
        localPreview = URL.createObjectURL(file)
      } catch {
        attachError.value = '无法预览该图片'
        continue
      }

      pendingImages.value.push({
        id,
        localPreview,
        uploading: true,
      })
      const idx = pendingImages.value.length - 1
      try {
        const url = await uploadChatImage(file)
        pendingImages.value[idx] = {
          ...pendingImages.value[idx],
          url,
          uploading: false,
          error: undefined,
        }
      } catch (err) {
        pendingImages.value[idx] = {
          ...pendingImages.value[idx],
          uploading: false,
          error: err instanceof Error ? err.message : '上传失败',
        }
      }
    }
  } catch (err) {
    attachError.value = err instanceof Error ? err.message : '处理图片失败'
    console.error('[Composer] onFilesSelected', err)
  } finally {
    imageUploading.value = false
    handlingFiles = false
  }
}

function removePending(id: string) {
  const item = pendingImages.value.find((p) => p.id === id)
  if (item?.localPreview) URL.revokeObjectURL(item.localPreview)
  pendingImages.value = pendingImages.value.filter((p) => p.id !== id)
}

function clearPending() {
  for (const p of pendingImages.value) {
    URL.revokeObjectURL(p.localPreview)
  }
  pendingImages.value = []
}

function submit() {
  const text = draft.value.trim()
  const urls = pendingImages.value
    .filter((p) => p.url && !p.error)
    .map((p) => p.url as string)
  if ((!text && !urls.length) || inputDisabled.value || imageUploading.value) return
  emit('send', { text, images: urls.length ? urls : undefined })
  draft.value = ''
  clearPending()
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    submit()
  }
}

function toggleModeMenu() {
  if (inputDisabled.value) return
  modeOpen.value = !modeOpen.value
}

function pickMode(mode: SendMode) {
  prefs.setSendMode(mode)
  modeOpen.value = false
}

function onDocumentPointerDown(e: PointerEvent) {
  if (!modeOpen.value) return
  const root = modeRoot.value
  if (root && !root.contains(e.target as Node)) {
    modeOpen.value = false
  }
}

function onDocumentKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') modeOpen.value = false
}

onMounted(() => {
  document.addEventListener('pointerdown', onDocumentPointerDown)
  document.addEventListener('keydown', onDocumentKeydown)
})

onUnmounted(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown)
  document.removeEventListener('keydown', onDocumentKeydown)
  clearPending()
})
</script>

<template>
  <footer class="composer">
    <div
      v-if="pendingImages.length"
      class="composer__attachments"
    >
      <div class="composer__attachments-label">
        <span>附件</span>
        <span>{{ attachmentHint }}</span>
      </div>
      <figure
        v-for="item in pendingImages"
        :key="item.id"
        class="composer__thumb"
      >
        <img :src="previewSrc(item)" alt="" />
        <button
          type="button"
          class="composer__thumb-remove"
          aria-label="移除图片"
          @click="removePending(item.id)"
        >
          ×
        </button>
        <span v-if="item.uploading" class="composer__thumb-status">上传中</span>
        <span
          v-else-if="item.error"
          class="composer__thumb-status composer__thumb-status--err"
          :title="item.error"
        >
          上传失败
        </span>
      </figure>
    </div>

    <div class="composer__panel-wrap">
  <div class="composer__panel">
      <div
        ref="modeRoot"
        class="composer__mode"
      >
        <button
          type="button"
          class="composer__mode-trigger"
          :class="{ 'composer__mode-trigger--open': modeOpen }"
          :disabled="inputDisabled"
          aria-haspopup="listbox"
          :aria-expanded="modeOpen"
          aria-label="发送模式"
          @click="toggleModeMenu"
        >
          <span class="composer__mode-label">{{ currentLabel }}</span>
          <svg
            class="composer__mode-chevron"
            width="10"
            height="10"
            viewBox="0 0 10 10"
            aria-hidden="true"
          >
            <path
              d="M2 3.5l3 3 3-3"
              stroke="currentColor"
              stroke-width="1.3"
              fill="none"
              stroke-linecap="round"
            />
          </svg>
        </button>

        <Transition name="mode-menu">
          <ul
            v-if="modeOpen"
            class="composer__mode-menu"
            role="listbox"
            aria-label="发送模式"
          >
            <li v-for="m in SEND_MODES" :key="m.value" role="presentation">
              <button
                type="button"
                class="composer__mode-option"
                :class="{ 'composer__mode-option--active': sendMode === m.value }"
                role="option"
                :aria-selected="sendMode === m.value"
                @click="pickMode(m.value)"
              >
                <span>{{ m.label }}</span>
                <svg
                  v-if="sendMode === m.value"
                  class="composer__mode-check"
                  width="12"
                  height="12"
                  viewBox="0 0 12 12"
                  aria-hidden="true"
                >
                  <path
                    d="M2.5 6l2.5 2.5 4.5-5"
                    stroke="currentColor"
                    stroke-width="1.5"
                    fill="none"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                </svg>
              </button>
            </li>
          </ul>
        </Transition>
      </div>

      <label
        class="composer__attach"
        :class="{
          'composer__attach--disabled':
            inputDisabled || imageUploading || pendingImages.length >= MAX_CHAT_IMAGES,
        }"
        aria-label="添加图片"
        title="添加图片"
      >
        <input
          id="jarvis-chat-file-input"
          type="file"
          class="composer__file-input"
          accept="image/*,.png,.jpg,.jpeg,.webp,.gif"
          multiple
          :disabled="inputDisabled || imageUploading || pendingImages.length >= MAX_CHAT_IMAGES"
          @change="onFilesSelected"
        />
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect
            x="3"
            y="5"
            width="18"
            height="14"
            rx="2"
            stroke="currentColor"
            stroke-width="1.8"
          />
          <circle cx="9" cy="10" r="1.6" fill="currentColor" />
          <path
            d="M3 16l5-5 4 4 3-3 6 6"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </label>

      <textarea
        v-model="draft"
        class="composer__input"
        rows="1"
        :placeholder="sendMode === 'task' ? '描述要完成的目标…' : '输入消息，可附图…'"
        :disabled="inputDisabled"
        @keydown="onKeydown"
      />
      <button
        type="button"
        class="composer__send"
        :class="{ 'composer__send--stop': interruptible }"
        :disabled="interruptible ? interrupting : !canSend"
        :aria-label="
          interruptible
            ? interrupting
              ? '正在停止'
              : '停止'
            : sendMode === 'task'
              ? '提交任务'
              : '发送'
        "
        @click="onPrimaryAction"
      >
        <span v-if="!interruptible && sendMode === 'task'" class="composer__send-text">
          任务
        </span>
        <svg
          v-if="interruptible"
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
        >
          <rect
            x="7"
            y="7"
            width="10"
            height="10"
            rx="1.5"
            fill="currentColor"
          />
        </svg>
        <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M5 12h12M13 6l6 6-6 6"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </button>
      </div>
    </div>
    <p v-if="attachError" class="composer__attach-error">{{ attachError }}</p>
  </footer>
</template>

<style scoped>
.composer {
  position: relative;
  z-index: 1;
  padding: 12px 16px 16px;
  border-top: 1px solid var(--border);
  background: rgba(16, 20, 28, 0.9);
  backdrop-filter: blur(12px);
}

.composer__file-input {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
  opacity: 0;
}

.composer__attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  max-width: var(--message-max);
  margin: 0 auto 10px;
  padding: 10px 12px;
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  background: rgba(255, 255, 255, 0.03);
}

.composer__attachments-label {
  flex-basis: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-faint);
}

.composer__thumb {
  position: relative;
  width: 64px;
  height: 64px;
  margin: 0;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--border-strong);
  background: var(--surface);
}

.composer__thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.composer__thumb-remove {
  position: absolute;
  top: 2px;
  right: 2px;
  width: 20px;
  height: 20px;
  padding: 0;
  border: none;
  border-radius: 4px;
  color: #fff;
  font-size: 14px;
  line-height: 1;
  background: rgba(0, 0, 0, 0.55);
  cursor: pointer;
}

.composer__thumb-status {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: #fff;
  background: rgba(0, 0, 0, 0.45);
}

.composer__thumb-status--err {
  background: rgba(180, 40, 40, 0.65);
}

.composer__panel-wrap {
  max-width: var(--message-max);
  margin: 0 auto;
}

.composer__status-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.composer__mode-chip {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.composer__mode-chip-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: rgba(238, 241, 246, 0.92);
}

.composer__mode-chip-hint {
  font-size: 12px;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  opacity: 0;
  transition: opacity 0.15s ease;
}

.composer__mode-chip:hover .composer__mode-chip-hint {
  opacity: 1;
}

.composer__status-pill {
  flex-shrink: 0;
  padding: 4px 8px;
  border-radius: 999px;
  font-size: 11px;
  color: var(--accent-hover);
  background: rgba(77, 141, 255, 0.1);
  border: 1px solid rgba(77, 141, 255, 0.14);
}

.composer__attach {
  position: relative;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 40px;
  margin-left: 2px;
  border-radius: var(--radius-sm);
  color: var(--text-muted);
  background: transparent;
  cursor: pointer;
  transition: color 0.15s ease, background 0.15s ease;
}

.composer__attach:hover:not(.composer__attach--disabled) {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
}

.composer__attach--disabled {
  opacity: 0.35;
  cursor: not-allowed;
  pointer-events: none;
}

.composer__attach-error {
  max-width: var(--message-max);
  margin: 6px auto 0;
  font-size: 12px;
  color: #f87171;
  text-align: center;
}

.composer__panel {
  display: flex;
  align-items: flex-end;
  gap: 0;
  padding: 4px 4px 4px 6px;
  border-radius: 18px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  background: linear-gradient(180deg, rgba(20, 25, 34, 0.96), rgba(17, 22, 31, 0.98));
  box-shadow: 0 16px 32px rgba(0, 0, 0, 0.28);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.composer__panel:focus-within {
  border-color: rgba(77, 141, 255, 0.45);
  box-shadow: var(--shadow-md), 0 0 0 3px var(--accent-soft);
}

.composer__mode {
  position: relative;
  flex-shrink: 0;
  align-self: center;
  padding-right: 8px;
  margin-right: 4px;
  border-right: 1px solid var(--border);
}

.composer__mode-trigger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 8px 6px 8px 4px;
  border: none;
  border-radius: var(--radius-sm);
  color: var(--text-muted);
  background: transparent;
  font-size: 12px;
  font-weight: 400;
  line-height: 1;
  cursor: pointer;
  transition: color 0.15s ease, background 0.15s ease;
}

.composer__mode-trigger:hover:not(:disabled) {
  color: var(--text);
  background: rgba(255, 255, 255, 0.05);
}

.composer__mode-trigger--open {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
}

.composer__mode-trigger:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.composer__mode-chevron {
  opacity: 0.65;
  transition: transform 0.18s ease, opacity 0.15s ease;
}

.composer__mode-trigger--open .composer__mode-chevron {
  transform: rotate(180deg);
  opacity: 1;
}

.composer__mode-menu {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 0;
  z-index: 20;
  min-width: 108px;
  margin: 0;
  padding: 4px;
  list-style: none;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--surface-elevated);
  box-shadow:
    0 12px 32px rgba(0, 0, 0, 0.45),
    0 0 0 1px rgba(255, 255, 255, 0.04);
  backdrop-filter: blur(16px);
}

.composer__mode-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 9px 10px;
  border: none;
  border-radius: 6px;
  color: var(--text-muted);
  background: transparent;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition:
    color 0.12s ease,
    background 0.12s ease;
}

.composer__mode-option:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.07);
}

.composer__mode-option--active {
  color: var(--text);
  background: rgba(77, 141, 255, 0.12);
}

.composer__mode-option--active:hover {
  background: rgba(77, 141, 255, 0.16);
}

.composer__mode-check {
  flex-shrink: 0;
  color: var(--accent);
}

.mode-menu-enter-active,
.mode-menu-leave-active {
  transition:
    opacity 0.15s ease,
    transform 0.15s ease;
}

.mode-menu-enter-from,
.mode-menu-leave-to {
  opacity: 0;
  transform: translateY(4px) scale(0.98);
}

.composer__input {
  flex: 1;
  min-width: 0;
  min-height: 24px;
  max-height: 160px;
  padding: 10px 8px 10px 6px;
  border: none;
  background: transparent;
  color: var(--text);
  outline: none;
  line-height: 1.5;
  resize: none;
  overflow-x: hidden;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(139, 147, 167, 0.35) transparent;
}

/* WebView2 / Chromium 滚动条 */
.composer__input::-webkit-scrollbar {
  width: 5px;
}

.composer__input::-webkit-scrollbar-track {
  margin: 6px 0;
  background: transparent;
}

.composer__input::-webkit-scrollbar-thumb {
  min-height: 28px;
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.1);
  transition: background 0.15s ease;
}

.composer__input::-webkit-scrollbar-thumb:hover {
  background: rgba(77, 141, 255, 0.42);
}

.composer__input::-webkit-scrollbar-thumb:active {
  background: rgba(77, 141, 255, 0.55);
}

.composer__input::-webkit-scrollbar-corner {
  background: transparent;
}

.composer__input::placeholder {
  color: var(--text-faint);
}

.composer__input:disabled {
  opacity: 0.55;
}

.composer__send {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-width: 46px;
  height: 40px;
  margin-left: 2px;
  padding: 0 12px;
  border-radius: 14px;
  color: #fff;
  background: var(--accent);
  transition: background 0.15s ease, transform 0.15s ease, opacity 0.15s ease;
}

.composer__send:hover:not(:disabled) {
  background: var(--accent-hover);
  transform: scale(1.04);
}

.composer__send:active:not(:disabled) {
  transform: scale(0.98);
}

.composer__send:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.composer__send-text {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.composer__send--stop {
  color: #fecaca;
  background: rgba(248, 113, 113, 0.85);
}

.composer__send--stop:hover:not(:disabled) {
  background: #f87171;
}

.composer__send--stop:disabled {
  opacity: 0.55;
}
</style>
