<template>
  <aside class="library">
    <header class="library-head">
      <div>
        <h3>资料库</h3>
        <span>{{ documents.length }} 份</span>
      </div>
      <div class="head-actions">
        <button type="button" class="icon-btn" title="导入" @click="$emit('import')">
          <el-icon><UploadFilled /></el-icon>
        </button>
        <button type="button" class="icon-btn" title="刷新" @click="$emit('refresh')">
          <el-icon><Refresh /></el-icon>
        </button>
      </div>
    </header>

    <div v-if="documents.length" class="library-filters">
      <el-select
        v-model="filterSubject"
        clearable
        placeholder="科目"
        size="small"
        class="filter-field"
      >
        <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
      </el-select>
      <el-select
        v-model="filterStatus"
        clearable
        placeholder="状态"
        size="small"
        class="filter-field"
      >
        <el-option label="处理中" value="processing" />
        <el-option label="待确认" value="waiting" />
        <el-option label="就绪" value="ready" />
        <el-option label="失败" value="failed" />
      </el-select>
    </div>

    <div v-if="loading" class="library-state">正在加载…</div>
    <div v-else-if="!documents.length" class="library-state">
      还没有资料。点右上角「导入资料」上传第一份课程文件。
      <button type="button" class="btn-secondary import-cta" @click="$emit('import')">
        导入资料
      </button>
    </div>
    <div v-else-if="!filteredDocuments.length" class="library-state">
      没有符合筛选条件的资料。
    </div>
    <div v-else class="document-list">
      <article
        v-for="item in filteredDocuments"
        :key="item.id"
        class="document-row"
        :class="{ active: item.id === selectedId }"
      >
        <button type="button" class="document-select" @click="$emit('select', item.id)">
          <span class="file-mark">{{ extension(item.file_name) }}</span>
          <span class="document-copy">
            <strong>{{ item.file_name }}</strong>
            <span>
              {{ item.subject || 'AI 识别中' }} · {{ knowledgeModelLabel(item.processing_model) }} · {{ formatSize(item.file_size) }}
            </span>
            <small :class="jobPresentation(item.job || {}).tone">
              <i class="status-dot" :class="jobPresentation(item.job || {}).tone" aria-hidden="true" />
              {{ jobPresentation(item.job || {}).label }}
              <template v-if="isKnowledgeJobActive(item.job || {})">
                · {{ jobPresentation(item.job || {}).progress }}%
              </template>
            </small>
          </span>
        </button>
        <span class="row-actions">
          <button
            type="button"
            class="icon-btn danger"
            title="删除"
            @click="$emit('delete', item)"
          >
            <el-icon><Delete /></el-icon>
          </button>
        </span>
      </article>
    </div>
  </aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Delete, Refresh, UploadFilled } from '@element-plus/icons-vue'
import { isKnowledgeJobActive, jobPresentation } from '../../utils/knowledgeJobs.mjs'
import { knowledgeModelLabel } from '../../utils/knowledgeModels.mjs'

const props = defineProps({
  documents: { type: Array, default: () => [] },
  selectedId: Number,
  loading: Boolean
})

defineEmits(['select', 'refresh', 'delete', 'import'])

const filterSubject = ref('')
const filterStatus = ref('')

const subjects = computed(() => {
  const set = new Set(
    props.documents.map((d) => d.subject).filter(Boolean)
  )
  return [...set].sort((a, b) => String(a).localeCompare(String(b), 'zh'))
})

const filteredDocuments = computed(() => {
  const priority = (item) => item.requires_subject_confirmation ? 0 : isKnowledgeJobActive(item.job || {}) ? 1 : jobPresentation(item.job || {}).tone === 'error' ? 2 : 3
  return props.documents.filter((item) => {
    if (filterSubject.value && item.subject !== filterSubject.value) return false
    if (filterStatus.value) {
      const job = item.job || {}
      const tone = jobPresentation(job).tone
      if (filterStatus.value === 'waiting') {
        if (!item.requires_subject_confirmation) return false
      } else if (filterStatus.value === 'processing') {
        if (!isKnowledgeJobActive(job) && tone !== 'processing') return false
      } else if (filterStatus.value === 'ready') {
        if (item.status !== 'ready' && job.stage !== 'ready' && tone !== 'success') return false
      } else if (filterStatus.value === 'failed') {
        if (tone !== 'error' && item.status !== 'failed' && job.stage !== 'failed') return false
      }
    }
    return true
  }).sort((a, b) => priority(a) - priority(b))
})

function extension(name = '') {
  return (name.split('.').pop() || 'DOC').slice(0, 4).toUpperCase()
}

function formatSize(value = 0) {
  return value > 1024 * 1024
    ? `${(value / 1024 / 1024).toFixed(1)} MB`
    : `${Math.max(1, Math.round(value / 1024))} KB`
}
</script>

<style scoped>
.library {
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.library-head,
.library-head > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.library h3 {
  margin: 0;
  font-size: 0.95rem;
}

.library-head span {
  color: var(--ink-faint);
  font-size: 0.72rem;
}

.head-actions {
  display: flex;
  gap: 2px;
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--ink-soft);
  cursor: pointer;
  transition: background var(--motion-fast), color var(--motion-fast);
}

.icon-btn:hover {
  background: var(--brand-soft);
  color: var(--ink-strong);
}

.icon-btn.danger:hover {
  background: var(--danger-soft);
  color: var(--danger-500);
}

.library-filters {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}

.filter-field {
  width: 100%;
}

.document-list {
  display: grid;
  gap: 4px;
  margin-top: 2px;
  overflow: auto;
  flex: 1;
  min-height: 0;
  align-content: start;
}

.document-row {
  width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 28px;
  gap: 8px;
  align-items: center;
  padding: 10px 8px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  transition: background var(--motion-fast), border-color var(--motion-fast);
}

.document-select {
  min-width: 0;
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
  padding: 0;
  border: 0;
  background: transparent;
  text-align: left;
  color: inherit;
  cursor: pointer;
}

.document-row:hover {
  background: var(--surface-muted);
}

.document-row.active {
  border-color: var(--line-strong);
  background: var(--surface-strong);
  box-shadow: var(--shadow-xs);
}

.file-mark {
  display: grid;
  place-items: center;
  width: 36px;
  height: 40px;
  border-radius: 7px;
  background: var(--accent-soft);
  color: var(--accent-600);
  font: 700 0.6rem var(--font-mono);
}

.document-copy {
  min-width: 0;
  display: grid;
  gap: 3px;
}

.document-copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.78rem;
  color: var(--ink-strong);
}

.document-copy > span {
  font-size: 0.66rem;
  color: var(--ink-faint);
}

.document-copy small {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.66rem;
  color: var(--ink-faint);
}

.document-copy small.processing {
  color: var(--warning-500);
}

.document-copy small.success {
  color: var(--success-500);
}

.document-copy small.error {
  color: var(--danger-500);
}

.document-copy small.attention { color: var(--warning-500); }
.status-dot.attention { background: var(--warning-500); box-shadow: 0 0 0 3px var(--warning-soft); }

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--ink-faint);
  flex-shrink: 0;
}

.status-dot.processing {
  background: var(--warning-500);
  box-shadow: 0 0 0 3px var(--warning-soft);
}

.status-dot.success {
  background: var(--success-500);
}

.status-dot.error {
  background: var(--danger-500);
}

.status-dot.muted {
  background: var(--ink-faint);
}

.library-state {
  margin-top: 8px;
  padding: 16px 8px;
  color: var(--ink-faint);
  font-size: 0.78rem;
  line-height: 1.7;
  display: grid;
  gap: 12px;
  justify-items: start;
}

.import-cta {
  min-height: 34px;
  padding: 0 12px;
}
</style>
