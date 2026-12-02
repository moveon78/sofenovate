<template>
  <div class="page-stack tools-page">
    <!-- A. Hero -->
    <section class="section-card tools-hero">
      <div class="hero-main">
        <div class="hero-copy">
          <div class="hero-title-row">
            <h2>上传</h2>
            <span class="status-pill" :class="providerReady ? 'success' : 'warning'">
              {{ providerReady ? '知识库服务就绪' : '知识库服务未就绪' }}
            </span>
            <span class="status-pill info">{{ providerLabel }}</span>
          </div>
          <p class="hero-summary">
            上传课程资料，AI 整理成可检索知识、学习资源、练习与图谱。
          </p>
        </div>
        <div class="hero-actions">
          <label class="model-picker">
            <span>处理模型</span>
            <el-select
              v-model="selectedSparkModel"
              size="small"
              placeholder="选择模型"
              :disabled="!modelOptions.length"
              @change="saveModelPreference"
            >
              <el-option
                v-for="model in modelOptions"
                :key="model.id"
                :value="model.id"
                :label="`${model.label}${model.recommended ? ' · 推荐' : ''}${model.configured ? '' : ' · 未配置'}`"
                :disabled="!model.configured"
              />
            </el-select>
          </label>
          <button
            v-if="hasDocuments"
            type="button"
            class="btn-primary"
            @click="openUpload"
          >
            导入资料
          </button>
          <button
            type="button"
            class="btn-secondary"
            :class="{ active: workspaceMode === 'search' }"
            :disabled="!hasDocuments"
            @click="toggleSearchMode"
          >
            跨资料检索
          </button>
        </div>
      </div>
      <MetricStrip :items="summaryMetrics" />
    </section>

    <!-- B. Initial load -->
    <section v-if="loadingDocuments && !hasDocuments" class="section-card loading-panel">
      <p class="empty-note">正在加载资料库…</p>
    </section>

    <!-- C. Empty library: hero upload -->
    <section v-else-if="!hasDocuments" class="section-card empty-upload">
      <DocumentUploader variant="hero" :loading="uploading" @submit="uploadBatch" />
    </section>

    <!-- D. Search mode -->
    <section v-else-if="workspaceMode === 'search'" class="section-card search-panel">
      <header class="block-head">
        <div>
          <h3>跨资料检索</h3>
          <p class="sub">混合向量、关键词与重排结果，并保留原文分段引用。</p>
        </div>
        <button type="button" class="btn-text" @click="workspaceMode = 'workspace'">返回资料</button>
      </header>

      <div class="search-bar">
        <el-input
          v-model="query"
          clearable
          placeholder="搜索概念、方法或问题"
          @keyup.enter="search"
        />
        <label class="search-scope">
          <input v-model="searchCurrentOnly" type="checkbox" :disabled="!selectedId" />
          仅当前资料
        </label>
        <button
          type="button"
          class="btn-primary"
          :disabled="!query.trim() || searching"
          @click="search"
        >
          {{ searching ? '检索中…' : '检索' }}
        </button>
      </div>

      <div v-if="searchResults.length" class="search-results">
        <article
          v-for="(item, index) in searchResults"
          :key="`${item.citation?.document_id}-${item.citation?.chunk_index}-${index}`"
          class="search-card"
        >
          <header>
            <strong>{{ item.citation?.file_name || '未知资料' }}</strong>
            <span>相关度 {{ Number(item.score || 0).toFixed(1) }}</span>
          </header>
          <p>{{ item.content }}</p>
          <footer>
            分段 {{ item.citation?.chunk_index ?? '—' }}
            <template v-if="item.citation?.subject"> · {{ item.citation.subject }}</template>
          </footer>
        </article>
      </div>
      <p v-else-if="searched && !searching" class="empty-note">
        没有找到匹配内容，尝试换一种说法。
      </p>
    </section>

    <!-- E. Workbench: library | detail + chat (2-col, less cramped) -->
    <section v-else class="section-card workbench">
      <DocumentLibrary
        :documents="documents"
        :selected-id="selectedId"
        :loading="loadingDocuments"
        @select="selectDocument"
        @refresh="loadDocuments"
        @delete="deleteDocument"
        @import="openUpload"
      />
      <div class="workbench-main">
        <DocumentDetail
          :document="detail"
          :loading="loadingDetail"
          :subject-loading="subjectLoading"
          :retry-loading="retrying"
          @retry="retrySelected"
          @open="openPlatformFeature"
          @confirm-subject="confirmSubject"
          @update-subject="updateSubject"
        />
        <div class="workbench-chat">
          <DocumentChat :document="readyDetail" :user-id="user.id" />
        </div>
      </div>
    </section>

    <!-- F. Upload drawer (has documents) -->
    <el-drawer
      v-model="uploadOpen"
      title="导入资料"
      direction="rtl"
      size="min(420px, 92vw)"
      destroy-on-close
    >
      <DocumentUploader variant="compact" :loading="uploading" @submit="uploadBatch" />
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import MetricStrip from '../components/ui/MetricStrip.vue'
import DocumentUploader from '../components/knowledge/DocumentUploader.vue'
import DocumentLibrary from '../components/knowledge/DocumentLibrary.vue'
import DocumentDetail from '../components/knowledge/DocumentDetail.vue'
import DocumentChat from '../components/knowledge/DocumentChat.vue'
import { isKnowledgeJobActive } from '../utils/knowledgeJobs.mjs'
import {
  knowledgeModelLabel,
  knowledgeModelPreferenceKey,
  resolveKnowledgeModel
} from '../utils/knowledgeModels.mjs'

const router = useRouter()
const route = useRoute()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const documents = ref([])
const selectedId = ref(Number(route.query.document_id) || null)
const detail = ref(null)
const status = ref(null)
const selectedSparkModel = ref('')
const uploadingCount = ref(0)
const uploading = computed(() => uploadingCount.value > 0)
const loadingDocuments = ref(false)
const loadingDetail = ref(false)
const subjectLoading = ref(false)
const retrying = ref(false)
const query = ref('')
const searching = ref(false)
const searched = ref(false)
const searchResults = ref([])
const workspaceMode = ref('workspace')
const uploadOpen = ref(false)
const searchCurrentOnly = ref(false)
let pollTimer = null

const hasDocuments = computed(() => documents.value.length > 0)

const providerReady = computed(() =>
  Boolean(status.value?.chatdoc_configured && (status.value?.deepseek_configured || status.value?.spark_configured))
)

const modelOptions = computed(() => status.value?.spark_models || [])

const providerLabel = computed(() => {
  if (!status.value) return '正在检查知识库与模型服务'
  if (providerReady.value) {
    return `ChatDoc · ${knowledgeModelLabel(selectedSparkModel.value || status.value.spark_model)}`
  }
  return '知识库服务或 AI 模型尚未完整配置'
})

const readyDetail = computed(() =>
  detail.value?.status === 'ready' ? detail.value : null
)

const summaryMetrics = computed(() => {
  const list = documents.value
  const ready = list.filter((d) => d.status === 'ready' || d.job?.stage === 'ready').length
  const failed = list.filter((d) => d.status === 'failed' || d.job?.stage === 'failed' || d.job?.status === 'failed').length
  const processing = list.filter((d) => isKnowledgeJobActive(d.job || {})).length
  const waiting = list.filter((d) => d.requires_subject_confirmation).length
  return [
    { label: '资料', value: list.length, unit: '份' },
    { label: '就绪', value: ready, unit: '份' },
    { label: '处理中', value: processing, unit: '份' },
    waiting
      ? { label: '待确认', value: waiting, unit: '份', tone: 'warning' }
      : { label: '失败', value: failed, unit: '份' }
  ]
})

function openUpload() {
  uploadOpen.value = true
}

function toggleSearchMode() {
  if (workspaceMode.value === 'search') {
    workspaceMode.value = 'workspace'
  } else {
    workspaceMode.value = 'search'
  }
}

async function loadStatus() {
  try {
    status.value = await api.getXfyunStatus()
    const preferenceKey = knowledgeModelPreferenceKey(user.value.id)
    selectedSparkModel.value = resolveKnowledgeModel(
      status.value,
      localStorage.getItem(preferenceKey) || ''
    )
    if (selectedSparkModel.value) {
      localStorage.setItem(preferenceKey, selectedSparkModel.value)
    }
  } catch {
    status.value = { chatdoc_configured: false, spark_configured: false }
    selectedSparkModel.value = ''
  }
}

function saveModelPreference(model) {
  if (!model) return
  localStorage.setItem(knowledgeModelPreferenceKey(user.value.id), model)
}

async function loadDocuments({ silent = false } = {}) {
  if (!user.value.id) return
  if (!silent) loadingDocuments.value = true
  try {
    const response = await api.getKnowledgeDocuments(user.value.id)
    documents.value = response.documents || []
    if (!selectedId.value && documents.value.length) {
      selectedId.value = documents.value[0].id
    }
    if (selectedId.value && !documents.value.some((item) => item.id === selectedId.value)) {
      selectedId.value = documents.value[0]?.id || null
    }
    if (selectedId.value) await loadDetail(selectedId.value, { silent })
    schedulePolling()
  } finally {
    loadingDocuments.value = false
  }
}

async function loadDetail(id, { silent = false } = {}) {
  if (!id || !user.value.id) return
  if (!silent) loadingDetail.value = true
  try {
    detail.value = await api.getKnowledgeDocument(id, user.value.id)
  } catch {
    detail.value = null
  } finally {
    loadingDetail.value = false
  }
}

function schedulePolling() {
  clearTimeout(pollTimer)
  if (documents.value.some((item) => isKnowledgeJobActive(item.job || {}))) {
    pollTimer = setTimeout(() => loadDocuments({ silent: true }), 2500)
  }
}

async function selectDocument(id) {
  selectedId.value = id
  router.replace({ query: { ...route.query, document_id: id } })
  if (workspaceMode.value === 'search') {
    // stay in search; selection still updates for "仅当前资料"
  }
  await loadDetail(id)
}

async function uploadBatch({ files }) {
  if (!user.value.id) return
  if (!selectedSparkModel.value) {
    ElMessage.warning('请先配置知识库服务并选择可用的 AI 模型')
    return
  }
  uploadOpen.value = false
  workspaceMode.value = 'workspace'
  const results = await Promise.allSettled(files.map(async (file) => {
    uploadingCount.value += 1
    try {
      return await api.uploadKnowledgeDocument(
        file,
        user.value.id,
        selectedSparkModel.value
      )
    } finally {
      uploadingCount.value -= 1
    }
  }))
  const succeeded = results.filter((item) => item.status === 'fulfilled')
  const failed = results.length - succeeded.length
  const last = succeeded.at(-1)?.value
  if (last?.document_id) {
    selectedId.value = last.document_id
    router.replace({ query: { ...route.query, document_id: last.document_id } })
  }
  await loadDocuments()
  if (succeeded.length) {
    ElMessage.success(
      `已提交 ${succeeded.length} 份资料，使用 ${knowledgeModelLabel(selectedSparkModel.value)} 处理`
    )
  }
  if (failed) ElMessage.warning(`${failed} 份资料提交失败，可重新导入`)
}

async function retrySelected() {
  const jobId = detail.value?.job?.id
  if (!jobId || retrying.value) return
  retrying.value = true
  try {
    await loadStatus()
    await api.retryKnowledgeJob(jobId, user.value.id, selectedSparkModel.value)
    ElMessage.success(
      `已切换到 ${knowledgeModelLabel(selectedSparkModel.value)} 并从上次成功阶段继续处理`
    )
    await loadDocuments({ silent: true })
    schedulePolling()
  } finally {
    retrying.value = false
  }
}

async function confirmSubject(subject) {
  if (!selectedId.value) return
  subjectLoading.value = true
  try {
    await api.confirmKnowledgeSubject(selectedId.value, user.value.id, subject)
    ElMessage.success('科目已确认，AI 将从断点继续处理')
    await loadDocuments({ silent: true })
    schedulePolling()
  } finally {
    subjectLoading.value = false
  }
}

async function updateSubject(subject) {
  if (!selectedId.value) return
  subjectLoading.value = true
  try {
    await api.updateKnowledgeSubject(selectedId.value, user.value.id, subject)
    ElMessage.success('科目与知识库已同步更新')
    await loadDocuments({ silent: true })
  } finally {
    subjectLoading.value = false
  }
}

async function deleteDocument(item) {
  try {
    await ElMessageBox.confirm(
      `删除「${item.file_name}」及远端知识库索引？`,
      '删除资料',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    await api.deleteKnowledgeDocument(item.id, user.value.id)
    if (selectedId.value === item.id) {
      selectedId.value = null
      detail.value = null
    }
    await loadDocuments()
    ElMessage.success('资料已删除')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close' && error?.message) {
      ElMessage.error(error.message)
    }
  }
}

async function search() {
  if (!query.value.trim()) return
  searching.value = true
  searched.value = true
  try {
    const documentIds =
      searchCurrentOnly.value && selectedId.value ? [selectedId.value] : []
    const response = await api.searchKnowledge({
      user_id: user.value.id,
      query: query.value.trim(),
      document_ids: documentIds,
      top_n: 8
    })
    searchResults.value = response.results || []
  } finally {
    searching.value = false
  }
}

function openPlatformFeature(target) {
  const queryParams = {
    document_id: selectedId.value || undefined,
    subject: detail.value?.subject || undefined,
    source: 'knowledge-document'
  }
  const paths = {
    resources: '/resources',
    graph: '/knowledge-graph',
    practice: '/practice-center',
    tutor: '/tutor'
  }
  router.push({ path: paths[target] || '/resources', query: queryParams })
}

onMounted(async () => {
  await Promise.all([loadStatus(), loadDocuments()])
})

onBeforeUnmount(() => clearTimeout(pollTimer))
</script>

<style scoped>
.tools-page {
  width: min(1200px, 100%);
  margin: 0 auto;
}

.tools-hero .hero-main {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  margin-bottom: 14px;
}

.hero-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.hero-title-row h2 {
  margin: 0;
  font-size: var(--text-title);
  letter-spacing: -0.025em;
}

.hero-summary {
  margin: 8px 0 0;
  color: var(--ink-soft);
  font-size: 0.875rem;
  line-height: 1.55;
  max-width: 42rem;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-shrink: 0;
}

.model-picker {
  display: grid;
  grid-template-columns: auto 150px;
  align-items: center;
  gap: 8px;
  margin-right: 4px;
  color: var(--ink-soft);
  font-size: 0.75rem;
}

.hero-actions .btn-secondary.active {
  border-color: var(--brand-600);
  background: var(--brand-soft);
  color: var(--brand-700);
}

.empty-upload {
  padding: 8px;
}

.loading-panel {
  min-height: 180px;
  display: grid;
  place-items: center;
}

.block-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 16px;
}

.block-head h3 {
  margin: 0;
  font-size: 1rem;
}

.block-head .sub {
  margin: 4px 0 0;
  color: var(--ink-soft);
  font-size: 0.8rem;
}

/* Workbench: library | main (detail + chat) */
.workbench {
  display: grid;
  grid-template-columns: minmax(220px, 260px) minmax(0, 1fr);
  gap: 0;
  min-height: min(72vh, 720px);
  max-height: min(82vh, 900px);
  padding: 0;
  overflow: hidden;
}

.workbench > :deep(.library) {
  padding: 16px 12px 16px 16px;
  border-right: 1px solid var(--line-default);
  min-height: 0;
  overflow: hidden;
}

.workbench-main {
  display: grid;
  grid-template-rows: minmax(0, 1fr) minmax(200px, 280px);
  min-width: 0;
  min-height: 0;
}

.workbench-main > :deep(.detail) {
  padding: 18px 22px 12px;
  min-width: 0;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

.workbench-chat {
  min-height: 0;
  border-top: 1px solid var(--line-default);
  background: var(--surface-muted, rgba(28, 27, 25, 0.02));
}

.workbench-chat :deep(.chat-panel) {
  height: 100%;
  padding: 12px 16px 14px;
}

/* Search */
.search-bar {
  display: grid;
  grid-template-columns: 1fr auto auto;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
}

.search-scope {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink-soft);
  font-size: 0.78rem;
  white-space: nowrap;
  cursor: pointer;
  user-select: none;
}

.search-results {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 10px;
}

.search-card {
  padding: 14px 16px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
  background: var(--surface-muted);
}

.search-card header {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.search-card header strong {
  font-size: 0.8rem;
  color: var(--ink-strong);
}

.search-card header span,
.search-card footer {
  color: var(--ink-faint);
  font-size: 0.68rem;
}

.search-card p {
  margin: 10px 0;
  color: var(--ink-default);
  font-size: 0.78rem;
  line-height: 1.7;
  white-space: pre-wrap;
}

.empty-note {
  margin: 8px 0 0;
  color: var(--ink-faint);
  font-size: 0.8rem;
}

@media (max-width: 900px) {
  .workbench {
    grid-template-columns: 1fr;
    max-height: none;
    min-height: 0;
  }

  .workbench > :deep(.library) {
    border-right: 0;
    border-bottom: 1px solid var(--line-default);
    max-height: 240px;
    overflow: auto;
  }

  .workbench-main {
    grid-template-rows: auto minmax(220px, 300px);
  }

  .workbench-main > :deep(.detail) {
    max-height: none;
    overflow: visible;
  }
}

@media (max-width: 760px) {
  .tools-hero .hero-main {
    flex-direction: column;
  }

  .hero-actions {
    justify-content: flex-start;
  }

  .search-bar {
    grid-template-columns: 1fr;
  }
}
</style>
