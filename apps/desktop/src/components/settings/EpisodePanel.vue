<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  createEpisode,
  deleteEpisode,
  fetchEpisodes,
  updateEpisode,
} from '@/api/client'
import {
  EPISODIC_CATEGORY_LABELS,
  type EpisodicCategory,
  type EpisodicEpisode,
  type UpsertEpisodePayload,
} from '@/types/episode'

const episodes = ref<EpisodicEpisode[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const editingId = ref<string | null>(null)
const creating = ref(false)

const emptyForm = (): UpsertEpisodePayload => ({
  category: 'daily_ops',
  title: '',
  summary: '',
  reuseHint: '',
  recommended: [],
  antiPatterns: [],
  tags: [],
})

const form = ref<UpsertEpisodePayload>(emptyForm())
const recommendedText = ref('')
const antiPatternsText = ref('')
const tagsText = ref('')

const categories = computed(() =>
  Object.entries(EPISODIC_CATEGORY_LABELS).map(([value, label]) => ({
    value: value as EpisodicCategory,
    label,
  })),
)

function linesToList(text: string) {
  return text
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean)
}

function listToLines(items: string[]) {
  return items.join('\n')
}

function tagsToText(items: string[]) {
  return items.join('，')
}

function textToTags(text: string) {
  return text
    .split(/[,，\s]+/)
    .map((s) => s.trim())
    .filter(Boolean)
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchEpisodes()
    episodes.value = data.entries
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载经验失败'
  } finally {
    loading.value = false
  }
}

function startCreate() {
  creating.value = true
  editingId.value = '__new__'
  form.value = emptyForm()
  recommendedText.value = ''
  antiPatternsText.value = ''
  tagsText.value = ''
}

function startEdit(ep: EpisodicEpisode) {
  creating.value = false
  editingId.value = ep.id
  form.value = {
    category: ep.category,
    title: ep.title,
    summary: ep.summary,
    reuseHint: ep.reuseHint,
    recommended: [...ep.recommended],
    antiPatterns: [...ep.antiPatterns],
    tags: [...ep.tags],
  }
  recommendedText.value = listToLines(ep.recommended)
  antiPatternsText.value = listToLines(ep.antiPatterns)
  tagsText.value = tagsToText(ep.tags)
}

function cancelEdit() {
  editingId.value = null
  creating.value = false
}

function buildPayload(): UpsertEpisodePayload {
  return {
    ...form.value,
    title: form.value.title.trim(),
    summary: form.value.summary.trim(),
    reuseHint: form.value.reuseHint?.trim() ?? '',
    recommended: linesToList(recommendedText.value),
    antiPatterns: linesToList(antiPatternsText.value),
    tags: textToTags(tagsText.value),
  }
}

async function save() {
  const payload = buildPayload()
  if (!payload.title || !payload.summary) {
    error.value = '标题和摘要不能为空'
    return
  }
  saving.value = true
  error.value = ''
  try {
    if (creating.value) {
      await createEpisode(payload)
    } else if (editingId.value) {
      await updateEpisode(editingId.value, payload)
    }
    cancelEdit()
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败'
  } finally {
    saving.value = false
  }
}

async function remove(ep: EpisodicEpisode) {
  if (!confirm(`确定删除经验「${ep.title}」？`)) return
  error.value = ''
  try {
    await deleteEpisode(ep.id)
    if (editingId.value === ep.id) cancelEdit()
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '删除失败'
  }
}

onMounted(load)
</script>

<template>
  <section class="episode-panel">
    <div class="episode-panel__head">
      <h3 class="episode-panel__title">操作经验</h3>
      <button type="button" class="episode-panel__add" @click="startCreate">
        新增
      </button>
    </div>

    <p class="episode-panel__hint">
      来自任务/对话的工具试错沉淀，按类型匹配后注入 prompt。数据文件：
      <code>services/api/data/episodic-memory.json</code>
    </p>

    <p v-if="loading" class="episode-panel__status">正在加载经验…</p>
    <p v-else-if="error" class="episode-panel__error">{{ error }}</p>

    <div v-if="editingId" class="episode-form">
      <h4 class="episode-form__title">{{ creating ? '新增经验' : '编辑经验' }}</h4>

      <label class="episode-field">
        <span>分类</span>
        <select v-model="form.category">
          <option v-for="c in categories" :key="c.value" :value="c.value">
            {{ c.label }}
          </option>
        </select>
      </label>

      <label class="episode-field">
        <span>标题</span>
        <input v-model="form.title" type="text" maxlength="120" />
      </label>

      <label class="episode-field">
        <span>摘要</span>
        <textarea v-model="form.summary" rows="3" maxlength="600" />
      </label>

      <label class="episode-field">
        <span>何时复用</span>
        <input v-model="form.reuseHint" type="text" maxlength="200" />
      </label>

      <label class="episode-field">
        <span>推荐做法（每行一条）</span>
        <textarea v-model="recommendedText" rows="3" />
      </label>

      <label class="episode-field">
        <span>应避免（每行一条）</span>
        <textarea v-model="antiPatternsText" rows="3" />
      </label>

      <label class="episode-field">
        <span>标签（逗号分隔）</span>
        <input v-model="tagsText" type="text" />
      </label>

      <div class="episode-form__actions">
        <button type="button" class="episode-btn episode-btn--primary" :disabled="saving" @click="save">
          {{ saving ? '保存中…' : '保存' }}
        </button>
        <button type="button" class="episode-btn" @click="cancelEdit">取消</button>
      </div>
    </div>

    <ul v-if="!loading && episodes.length" class="episode-list">
      <li v-for="ep in episodes" :key="ep.id" class="episode-item">
        <div class="episode-item__main">
          <p class="episode-item__title">{{ ep.title }}</p>
          <p class="episode-item__meta">
            <span class="episode-item__cat">{{ EPISODIC_CATEGORY_LABELS[ep.category] }}</span>
            <span>使用 {{ ep.useCount }} · 成功 {{ ep.successCount }}</span>
            <span v-if="ep.sourceChatRounds.length">
              对话轮次 {{ ep.sourceChatRounds.join(', ') }}
            </span>
          </p>
          <p class="episode-item__summary">{{ ep.summary }}</p>
        </div>
        <div class="episode-item__actions">
          <button type="button" class="episode-btn episode-btn--small" @click="startEdit(ep)">
            编辑
          </button>
          <button type="button" class="episode-btn episode-btn--small episode-btn--danger" @click="remove(ep)">
            删除
          </button>
        </div>
      </li>
    </ul>

    <p v-else-if="!loading && !editingId" class="episode-panel__status">
      暂无经验。完成多步工具任务后会自动沉淀，也可手动新增。
    </p>
  </section>
</template>

<style scoped>
.episode-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.episode-panel__title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  letter-spacing: 0.04em;
}

.episode-panel__add {
  padding: 4px 10px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font-size: 12px;
  color: var(--accent);
  background: var(--accent-soft);
}

.episode-panel__hint {
  margin: 0 0 12px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-faint);
}

.episode-panel__hint code {
  padding: 1px 4px;
  border-radius: 4px;
  font-size: 11px;
  background: rgba(0, 0, 0, 0.25);
  color: var(--accent);
}

.episode-panel__status {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.episode-panel__error {
  margin: 0 0 10px;
  font-size: 13px;
  color: #f87171;
}

.episode-form {
  margin-bottom: 16px;
  padding: 12px;
  border-radius: var(--radius-sm);
  border: 1px solid rgba(129, 140, 248, 0.25);
  background: rgba(99, 102, 241, 0.06);
}

.episode-form__title {
  margin: 0 0 12px;
  font-size: 14px;
  font-weight: 600;
}

.episode-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--text-muted);
}

.episode-field input,
.episode-field select,
.episode-field textarea {
  padding: 8px 10px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  color: var(--text);
  background: var(--surface);
  font-size: 13px;
  font-family: inherit;
}

.episode-field textarea {
  resize: vertical;
  min-height: 56px;
}

.episode-form__actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.episode-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.episode-item {
  display: flex;
  gap: 12px;
  justify-content: space-between;
  padding: 12px 0;
  border-top: 1px solid var(--border);
}

.episode-item:first-child {
  border-top: none;
  padding-top: 0;
}

.episode-item__main {
  min-width: 0;
  flex: 1;
}

.episode-item__title {
  margin: 0 0 4px;
  font-size: 14px;
  font-weight: 600;
}

.episode-item__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0 0 6px;
  font-size: 11px;
  color: var(--text-faint);
}

.episode-item__cat {
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  color: #a5b4fc;
  background: rgba(99, 102, 241, 0.15);
}

.episode-item__summary {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-muted);
}

.episode-item__actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex-shrink: 0;
}

.episode-btn {
  padding: 6px 12px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font-size: 12px;
  color: var(--text);
  background: var(--surface-elevated);
}

.episode-btn--small {
  padding: 4px 10px;
}

.episode-btn--primary {
  color: #fff;
  background: var(--accent);
  border-color: transparent;
}

.episode-btn--danger {
  color: #f87171;
  border-color: rgba(248, 113, 113, 0.35);
}

.episode-btn:disabled {
  opacity: 0.55;
}
</style>
