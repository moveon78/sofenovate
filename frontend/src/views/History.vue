<template>
  <div class="page-stack history-page" :class="{ embedded }">
    <el-card>
      <div class="section-title">
        <div>
          <h2>复盘与答题记录</h2>
          <p v-if="!embedded">先完成待复盘任务，再按时间回看练习结果和 AI 分析。</p>
        </div>
        <el-button v-if="!embedded" type="primary" @click="$router.push('/practice-center')">
          <el-icon><Reading /></el-icon>
          继续练习
        </el-button>
      </div>

      <section class="review-dashboard" v-loading="reviewLoading">
        <div class="review-head">
          <div class="review-metrics">
            <div><span>今日待复盘</span><strong>{{ reviewSummary.due_today || 0 }}</strong></div>
            <div><span>已逾期</span><strong>{{ reviewSummary.overdue || 0 }}</strong></div>
            <div><span>预计用时</span><strong>{{ reviewSummary.estimated_minutes || 0 }} 分钟</strong></div>
          </div>
          <el-button type="primary" size="small" :disabled="!todayTasks.length" @click="startTodayReview">开始今日复盘</el-button>
        </div>
        <div class="review-filters" role="tablist" aria-label="复盘任务筛选">
          <button v-for="item in reviewScopes" :key="item.key" type="button" :class="{ active: scope === item.key }" @click="scope = item.key">{{ item.label }}</button>
        </div>
        <div class="task-list">
          <div v-for="task in reviewTasks" :key="task.id" class="task-row">
            <div class="task-copy"><strong>{{ task.title }}</strong><span>{{ task.subject || '通用' }} · {{ reviewTaskStatus(task) }}</span></div>
            <time>{{ task.status === 'completed' ? '已完成' : formatReviewTime(task.next_review_at) }}</time>
            <el-button size="small" :type="task.status === 'completed' ? 'default' : 'primary'" :disabled="task.status === 'completed'" @click="startReviewTask(task)">开始复盘</el-button>
          </div>
          <p v-if="!reviewTasks.length && !reviewLoading" class="review-empty">{{ reviewEmptyText }}</p>
        </div>
      </section>

      <el-table
        :data="records"
        v-loading="loading"
        style="width: 100%"
        :height="embedded ? 420 : undefined"
        row-key="id"
      >
        <el-table-column label="题目" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.question?.title || '题目已删除' }}
          </template>
        </el-table-column>
        <el-table-column label="科目" width="100" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.question?.subject || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="结果" width="88">
          <template #default="{ row }">
            <el-tag :type="row.is_correct ? 'success' : 'danger'" effect="plain" size="small">
              {{ row.is_correct ? '正确' : '错误' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="用时" width="88">
          <template #default="{ row }">
            {{ formatTime(row.time_spent) }}
          </template>
        </el-table-column>
        <el-table-column label="时间" width="150" show-overflow-tooltip>
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="188" fixed="right">
          <template #default="{ row }">
            <div class="history-actions">
              <el-button size="small" @click="viewAnalysis(row)">分析</el-button>
              <el-button size="small" class="history-followup-button" @click="openFollowup(row)">追问</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="analysisVisible" title="AI 答题分析" width="660px">
      <div v-if="currentRecord" class="analysis-dialog">
        <div class="record-summary">
          <h3>{{ currentRecord.question?.title || '题目已删除' }}</h3>
          <div class="record-meta">
            <span>我的答案：{{ currentRecord.user_answer }}</span>
            <el-tag :type="currentRecord.is_correct ? 'success' : 'danger'" effect="plain">
              {{ currentRecord.is_correct ? '正确' : '错误' }}
            </el-tag>
          </div>
        </div>

        <div class="analysis-box text-block">
          <div class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(currentRecord.ai_analysis || '暂无 AI 分析'))"></div>
        </div>
        <el-button type="primary" class="full-button" @click="openFollowup(currentRecord)">
          继续追问这道题
        </el-button>
      </div>
    </el-dialog>

    <QuestionFollowupDialog
      v-model="followupVisible"
      :user-id="user.id"
      scenario="practice_followup"
      :conversation-key="String(currentRecord?.id || selectedFollowupRecord?.id || '')"
      :title="`${selectedFollowupRecord?.question?.title || '题目'} · 练习历史追问`"
      :subject="selectedFollowupRecord?.question?.subject || ''"
      :context="followupContext"
      :intro-message="followupIntro"
      :segment-options="followupSegments"
      placeholder="例如：我为什么会在这一步想错？能不能再给我一个对比例子？"
    />
  </div>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { marked } from 'marked'
import api from '../api'
import QuestionFollowupDialog from '../components/QuestionFollowupDialog.vue'

defineProps({
  embedded: { type: Boolean, default: false }
})

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const loading = ref(false)
const reviewLoading = ref(false)
const records = ref([])
const scope = ref('today')
const reviewTasks = ref([])
const reviewSummary = ref({ due_today: 0, overdue: 0, estimated_minutes: 0 })
let reviewRequestId = 0
const analysisVisible = ref(false)
const currentRecord = ref(null)
const selectedFollowupRecord = ref(null)
const followupVisible = ref(false)
const reviewScopes = [
  { key: 'today', label: '今日' },
  { key: 'overdue', label: '逾期' },
  { key: 'upcoming', label: '即将复盘' },
  { key: 'completed', label: '已完成' }
]
const todayTasks = computed(() => scope.value === 'today' ? reviewTasks.value : [])
const reviewEmptyText = computed(() => scope.value === 'today' ? '今天没有待复盘任务' : '没有符合条件的复盘任务')

const followupSegments = computed(() => splitAnalysisSegments(selectedFollowupRecord.value?.ai_analysis || ''))
const followupIntro = computed(() => {
  if (!selectedFollowupRecord.value?.question) return ''
  return `这是你之前做过的一道题，我们可以继续复盘。\n\n你可以勾选 AI 分析里还没看懂的地方，或者直接输入你想继续追问的问题。`
})
const followupContext = computed(() => {
  const record = selectedFollowupRecord.value
  if (!record?.question) return ''
  return [
    `题目：${record.question.title}`,
    `题干：${record.question.content || ''}`,
    `我的答案：${record.user_answer || ''}`,
    `正确答案：${record.question.correct_answer || ''}`,
    `标准解析：${record.question.explanation || ''}`,
    `AI分析：${record.ai_analysis || ''}`,
    `作答结果：${record.is_correct ? '正确' : '错误'}`
  ].filter(Boolean).join('\n')
})

onMounted(async () => {
  await Promise.all([loadHistory(), loadReviewTasks()])
  openRecordFromQuery()
})

watch(scope, loadReviewTasks)

watch(
  () => route.query.record_id,
  () => {
    openRecordFromQuery()
  }
)

const loadHistory = async () => {
  loading.value = true
  try {
    const data = await api.getPracticeHistory(user.value.id, { limit: 30 })
    records.value = data.records || []
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

async function loadReviewTasks() {
  if (!user.value.id) return
  const requestId = ++reviewRequestId
  const requestedScope = scope.value
  reviewLoading.value = true
  try {
    const data = await api.getReviewTasks(user.value.id, requestedScope)
    if (requestId !== reviewRequestId) return
    reviewTasks.value = data.tasks || []
    reviewSummary.value = data.summary || reviewSummary.value
  } finally {
    if (requestId === reviewRequestId) reviewLoading.value = false
  }
}

function startTodayReview() {
  if (todayTasks.value[0]) startReviewTask(todayTasks.value[0])
}

function startReviewTask(task) {
  if (!task?.id) return
  router.push(`/review-session/${task.id}`)
}

function reviewTaskStatus(task) {
  if (task.status === 'completed') return '已完成'
  return task.is_overdue ? '已逾期' : '待复盘'
}

function formatReviewTime(value) {
  if (!value) return '待安排'
  return new Date(value).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function openRecordFromQuery() {
  const recordId = typeof route.query.record_id === 'string' ? route.query.record_id : ''
  if (!recordId || !records.value.length) return
  const match = records.value.find((item) => String(item.id) === recordId)
  if (!match) return
  if (match.is_correct) {
    viewAnalysis(match)
  } else {
    openFollowup(match)
  }
}

const formatTime = (seconds) => {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins}分${secs}秒`
}

const formatDate = (dateStr) => {
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

const viewAnalysis = (record) => {
  currentRecord.value = record
  analysisVisible.value = true
}

function openFollowup(record) {
  selectedFollowupRecord.value = record
  followupVisible.value = true
}

function renderMarkdown(content) {
  return marked.parse(content || '')
}

function splitAnalysisSegments(text) {
  return String(text || '')
    .split(/\n{2,}/)
    .map(item => item.replace(/^#{1,6}\s*/gm, '').trim())
    .filter(item => item.length >= 12)
    .slice(0, 8)
    .map(item => ({
      label: item.length > 48 ? `${item.slice(0, 48)}...` : item,
      value: item
    }))
}
</script>

<style scoped>
.history-actions {
  display: flex;
  justify-content: flex-end;
  flex-wrap: nowrap;
  gap: 8px;
}

.history-followup-button {
  min-width: 68px;
  color: #fff !important;
  background: var(--brand-600) !important;
  border-color: var(--brand-600) !important;
  box-shadow: 0 4px 10px rgba(69, 91, 165, 0.18);
}

.history-followup-button:hover,
.history-followup-button:focus-visible {
  color: #fff !important;
  background: var(--brand-700) !important;
  border-color: var(--brand-700) !important;
}

.review-dashboard { display:grid; gap:12px; margin:2px 0 18px; padding:14px; border:1px solid var(--line-soft); border-radius:14px; background:var(--surface-muted); }
.review-head { display:flex; align-items:center; justify-content:space-between; gap:12px; }.review-metrics { display:flex; flex-wrap:wrap; gap:8px; }.review-metrics > div { min-width:92px; padding:8px 10px; border:1px solid var(--line-soft); border-radius:10px; background:var(--surface-raised); }.review-metrics span { display:block; color:var(--ink-faint); font-size:.7rem; }.review-metrics strong { display:block; margin-top:3px; color:var(--ink-strong); font-size:.9rem; }
.review-filters { display:flex; flex-wrap:wrap; gap:6px; border-bottom:1px solid var(--line-soft); padding-bottom:8px; }.review-filters button { border:0; border-radius:8px; padding:6px 10px; background:transparent; color:var(--ink-soft); font:600 .78rem/1 inherit; cursor:pointer; }.review-filters button.active { background:var(--brand-soft); color:var(--brand-700); }.task-list { display:grid; }.task-row { display:grid; grid-template-columns:minmax(0,1fr) 128px auto; align-items:center; gap:10px; padding:10px 2px; border-bottom:1px solid var(--line-soft); }.task-copy { min-width:0; display:grid; gap:3px; }.task-copy strong { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:var(--ink-strong); font-size:.84rem; }.task-copy span,.task-row time,.review-empty { color:var(--ink-faint); font-size:.75rem; }.task-row time { text-align:right; }.review-empty { margin:6px 0 0; }

.analysis-dialog {
  display: grid;
  gap: 16px;
}

.record-summary {
  padding: 16px;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.record-summary h3 {
  margin: 0 0 12px;
}

.record-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  color: var(--color-muted);
}

.analysis-box {
  padding: 16px;
  background: var(--surface-strong);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.full-button {
  width: 100%;
}

.markdown-body :deep(h1),
.markdown-body :deep(h2),
.markdown-body :deep(h3),
.markdown-body :deep(h4) {
  margin-top: 0;
}

.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  padding-left: 20px;
}

@media (max-width: 640px) { .review-head { align-items:stretch; flex-direction:column; }.review-head :deep(.el-button) { width:100%; }.review-metrics { display:grid; grid-template-columns:repeat(3,1fr); }.review-metrics > div { min-width:0; }.task-row { grid-template-columns:minmax(0,1fr) auto; }.task-row time { grid-column:1; text-align:left; }.task-row :deep(.el-button) { grid-column:2; grid-row:1 / span 2; } }
</style>
