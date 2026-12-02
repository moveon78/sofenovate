<template>
  <div class="home" :class="{ 'bits-ready': bitsReady }">
    <router-link class="block" style="display:block;padding:1rem" to="/study">打开课程手记 · 采集、练习与复习 →</router-link>
    <!-- Empty: no path -->
    <section v-if="!loading && !currentPath" class="block empty-hero">
      <div class="empty-copy">
        <span class="status-pill warning">待开始</span>
        <h2>还没有学习路径</h2>
        <p>选一个科目，系统会生成分阶段计划，并在这里给出「今日唯一任务」。</p>
      </div>
      <div class="empty-form">
        <label>科目</label>
        <div class="subject-row">
          <button
            v-for="s in subjects"
            :key="s"
            type="button"
            class="chip"
            :class="{ on: planSubject === s }"
            @click="planSubject = s"
          >
            {{ s }}
          </button>
        </div>
        <StarBorder
          tag="button"
          type="button"
          block
          :disabled="!planSubject || generating"
          @click="generatePath"
        >
          {{ generating ? '正在生成…' : '生成我的学习计划' }}
        </StarBorder>
        <button type="button" class="btn-text" @click="router.push('/setup')">完整设置向导</button>
        <PathGenerationProgress
          :state="generationState"
          @retry="generatePath"
        />
      </div>
    </section>

    <!-- Has path: today task -->
    <template v-else-if="currentPath">
      <ElectricBorder :active="true">
        <SpotlightCard class="block task" tag="section" radius="20" elevated>
          <div class="task-main">
            <div class="task-meta">
              <span class="status-pill" :class="todayTask.statusClass">{{ todayTask.status }}</span>
              <span class="meta">{{ subjectLabel }}</span>
              <span class="meta">{{ todayTask.duration }}</span>
              <span class="meta">阶段 {{ currentStageIndex + 1 }}/{{ stageCount }}</span>
            </div>
            <h2>{{ todayTask.title }}</h2>
            <p class="task-why">{{ todayTask.why }}</p>
            <div class="progress-line" aria-hidden="true">
              <div class="progress-fill" :style="{ width: `${pathProgressPercent}%` }"></div>
            </div>
          </div>
          <div class="task-actions">
            <StarBorder tag="button" type="button" @click="goTaskAction">
              {{ todayTask.actionLabel }}
            </StarBorder>
          </div>
        </SpotlightCard>
      </ElectricBorder>

      <section v-if="dueReviews.length" class="block review-due">
        <div>
          <span class="status-pill warning">到期复测</span>
          <h3>{{ dueReviews[0].objective_title }}</h3>
          <p>用 3–5 道短题确认知识是否已经形成稳定掌握。</p>
        </div>
        <StarBorder tag="button" type="button" tone="accent" @click="goDueReview(dueReviews[0])">
          开始复测
        </StarBorder>
      </section>

      <section class="block stats">
        <div v-for="m in progressMetrics" :key="m.label" class="stat">
          <span class="stat-label">{{ m.label }}</span>
          <div class="stat-value">
            <strong><CountUp :value="m.value" /></strong>
            <em v-if="m.unit">{{ m.unit }}</em>
          </div>
        </div>
      </section>

      <div class="split">
        <SpotlightCard class="block" tag="section" radius="20">
          <header class="block-head">
            <h3>路径阶段</h3>
          </header>
          <ol v-if="stagePreview.length" class="stages">
            <li
              v-for="(s, i) in stagePreview"
              :key="s.name + i"
              :class="{ current: s.current, done: s.done }"
            >
              <span class="n">{{ i + 1 }}</span>
              <div>
                <strong>{{ s.name }}</strong>
                <em v-if="s.hint">{{ s.hint }}</em>
              </div>
            </li>
          </ol>
        </SpotlightCard>

        <SpotlightCard class="block" tag="section" radius="20">
          <header class="block-head">
            <h3>今日待办</h3>
            <span class="todo-count">{{ todayTodoItems.length }} 项</span>
          </header>
          <ol class="todo-list">
            <li v-for="item in todayTodoItems" :key="item.key" class="todo-item">
              <div class="todo-copy">
                <span class="todo-status" :class="item.statusClass">{{ item.status }}</span>
                <div>
                  <strong>{{ item.title }}</strong>
                  <p>{{ item.description }}</p>
                </div>
              </div>
              <button type="button" class="btn-text todo-action" @click="item.run()">
                {{ item.actionLabel }}
              </button>
            </li>
          </ol>
        </SpotlightCard>
      </div>

      <SpotlightCard class="block" tag="section" radius="20">
        <header class="block-head">
          <h3>最近练习</h3>
          <button
            type="button"
            class="btn-text"
            @click="router.push({ path: '/practice-center', query: { tab: 'history' } })"
          >
            全部
          </button>
        </header>

        <table v-if="recentRecords.length" class="table">
          <thead>
            <tr>
              <th>题目</th>
              <th>科目</th>
              <th>结果</th>
              <th>时间</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in recentRecords" :key="item.id">
              <td class="title">{{ item.title }}</td>
              <td>{{ item.subject }}</td>
              <td>
                <span class="status-pill" :class="item.correct ? 'success' : 'warning'">
                  {{ item.correct ? '正确' : '错' }}
                </span>
              </td>
              <td class="muted">{{ item.timeLabel }}</td>
              <td>
                <button type="button" class="btn-text" @click="continueRecord(item)">
                  {{ item.correct ? '查看' : '复盘' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>

        <EmptyState
          v-else
          title="还没有练习记录"
          description="完成题目后会显示在这里"
          action-label="去练习"
          @action="goPractice"
        />
      </SpotlightCard>
    </template>

    <div v-else class="block loading-block">加载中…</div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { GUIDED_STORAGE_KEY } from '../config/onboarding'
import {
  buildResourceRoute,
  buildPracticeRoute,
  buildLearnRoute,
  planLearningPathForUser
} from '../utils/learningContext'
import EmptyState from '../components/ui/EmptyState.vue'
import PathGenerationProgress from '../components/PathGenerationProgress.vue'
import {
  CountUp,
  ElectricBorder,
  SpotlightCard,
  StarBorder
} from '../components/bits'
import { buildMasteryAssessmentRoute } from '../utils/mastery.mjs'
import { useSubjectContext } from '../composables/useSubjectContext'
import { buildSubjectQuery, resolveActivePath } from '../utils/subjectContext.mjs'
import {
  advancePathGeneration,
  createPathGenerationState,
  failPathGeneration
} from '../utils/pathGeneration.mjs'

const router = useRouter()
const route = useRoute()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const { context, loadContext, switchContext } = useSubjectContext()
const guidedIntake = ref(JSON.parse(localStorage.getItem(GUIDED_STORAGE_KEY) || 'null'))
const loading = ref(true)
const bitsReady = ref(false)
const generating = ref(false)
const generationState = ref(createPathGenerationState())
const subjects = ref([])
const planSubject = ref('')
const stats = ref({
  total_questions: 0,
  correct_count: 0,
  accuracy: 0,
  subject_stats: {}
})
const paths = ref([])
const currentPath = ref(null)
const latestEvaluation = ref(null)
const recommendation = ref(null)
const historyRecords = ref([])
const resources = ref([])
const stageProgress = ref(null)
const dueReviews = ref([])
let pathsRequestEpoch = 0

const currentStageIndex = computed(() => Math.max((currentPath.value?.current_stage || 1) - 1, 0))
const currentStage = computed(() => currentPath.value?.stages?.[currentStageIndex.value] || null)
const stageCount = computed(() => currentPath.value?.stages?.length || 0)
const stageCompletion = computed(
  () => stageProgress.value?.completion || currentStage.value?.completion || null
)

const subjectLabel = computed(() => {
  return currentPath.value?.subject
    || guidedIntake.value?.subject
    || guidedIntake.value?.label
    || '未设定'
})

const pathProgressPercent = computed(() => {
  if (!currentPath.value?.stages?.length) return 0
  const total = currentPath.value.stages.length
  const current = Math.min(currentPath.value.current_stage || 1, total)
  return Math.round((current / total) * 100)
})

const hasWeakPoints = computed(() => {
  const weak = latestEvaluation.value?.weaknesses_to_address
    || recommendation.value?.weak_points
    || []
  return weak.filter(Boolean).length > 0
})

const stageResourcesPending = computed(() => {
  if (!resources.value.length) return true
  const topic = currentStage.value?.topics?.[0] || currentStage.value?.name || ''
  if (!topic) return false
  const related = resources.value.filter((r) => {
    const hay = `${r.title || ''}${r.topic || ''}${JSON.stringify(r.tags || [])}`
    return hay.includes(topic) || (r.subject && r.subject === currentPath.value?.subject)
  })
  if (!related.length) return true
  return related.some((r) => r.learning_status !== 'completed')
})

const todayTask = computed(() => {
  if (!currentPath.value) {
    return {
      title: '生成学习路径',
      duration: '约 2 分钟',
      status: '待开始',
      statusClass: 'warning',
      actionLabel: '生成',
      action: 'plan',
      why: '有路径之后，这里会给出今天唯一该做的事。'
    }
  }

  const topic = currentStage.value?.topics?.[0]
    || recommendation.value?.route_topics?.[0]
    || currentStage.value?.name
    || '当前阶段'
  const weak = (latestEvaluation.value?.weaknesses_to_address
    || recommendation.value?.weak_points
    || []).filter(Boolean)
  const hours = currentStage.value?.estimated_hours
  const duration = hours ? `约 ${hours} 小时` : '约 25 分钟'
  const stageName = currentStage.value?.name || '当前阶段'

  const completion = stageCompletion.value
  const checklistHint = completion?.summary
    || `学完阶段规定讲义并完成练习后即可过关`

  // Prefer stage checklist next_action when available
  const next = stageProgress.value?.next_action
  if (stageProgress.value?.can_complete) {
    return {
      title: `完成本阶段：${stageName}`,
      duration,
      status: '可过关',
      statusClass: 'success',
      actionLabel: '去完成阶段',
      action: 'complete-stage',
      why: checklistHint
    }
  }

  if (next?.type === 'diagnostic') {
    return {
      title: `先诊断：${stageName}`,
      duration: '约 5 分钟',
      status: '诊断',
      statusClass: 'info',
      actionLabel: '开始阶段诊断',
      action: 'mastery-diagnostic',
      why: '先识别已经掌握的知识点，通过的内容可以跳过对应讲义。'
    }
  }

  if (next?.type === 'stage_gate') {
    return {
      title: `阶段测验：${stageName}`,
      duration: '约 15 分钟',
      status: '测验',
      statusClass: 'warning',
      actionLabel: '参加阶段测验',
      action: 'mastery-stage_gate',
      why: checklistHint
    }
  }

  if (weak.length && (!next || next.type === 'practice')) {
    return {
      title: `巩固：${weak[0]}`,
      duration,
      status: '练习',
      statusClass: 'warning',
      actionLabel: '开始针对性练习',
      action: 'practice',
      why: `根据最近错题与评估，建议先把「${weak[0]}」练扎实。${checklistHint}`
    }
  }

  if (next?.type === 'practice' || (!stageResourcesPending.value && next?.type !== 'learn')) {
    return {
      title: `练习：${next?.topic || topic}`,
      duration,
      status: '练习',
      statusClass: 'info',
      actionLabel: '开始阶段练习',
      action: 'stage-practice',
      why: checklistHint
    }
  }

  return {
    title: `学习：${next?.topic || topic}`,
    duration,
    status: '学习',
    statusClass: 'info',
    actionLabel: '看本阶段讲义',
    action: 'resource',
    why: checklistHint
  }
})

const stagePreview = computed(() => {
  const stages = currentPath.value?.stages || []
  if (!stages.length) return []
  const current = currentPath.value?.current_stage || 1
  return stages.slice(0, 5).map((s, i) => ({
    name: s.name || `阶段 ${i + 1}`,
    hint: (s.topics || []).slice(0, 2).join(' · ') || '',
    current: i + 1 === current,
    done: i + 1 < current
  }))
})

const todayTodoItems = computed(() => {
  const topic = currentStage.value?.topics?.[0] || currentStage.value?.name || '当前阶段'
  const weak = (latestEvaluation.value?.weaknesses_to_address
    || recommendation.value?.weak_points
    || []).filter(Boolean)
  const todos = [
    {
      key: 'primary',
      status: '优先',
      statusClass: todayTask.value.statusClass,
      title: todayTask.value.title,
      description: todayTask.value.why,
      actionLabel: todayTask.value.actionLabel,
      run: goTaskAction
    }
  ]

  if (!['practice', 'stage-practice'].includes(todayTask.value.action)) {
    todos.push({
      key: 'stage-practice',
      status: '练习',
      statusClass: 'info',
      title: `练习：${topic}`,
      description: '进入当前阶段对应题库，完成一轮针对性练习。',
      actionLabel: '去题库练习',
      run: () => goPractice(false)
    })
  }

  if (weak.length && todayTask.value.action !== 'practice') {
    todos.push({
      key: 'weak-practice',
      status: '巩固',
      statusClass: 'warning',
      title: `巩固：${weak[0]}`,
      description: '根据近期错题与学习分析安排的专项题库练习。',
      actionLabel: '去题库练习',
      run: () => goPractice(true)
    })
  }

  return todos.slice(0, 3)
})

const todayAnsweredCount = computed(() => {
  const start = new Date()
  start.setHours(0, 0, 0, 0)
  return historyRecords.value.filter((item) => {
    if (!item.created_at) return false
    return new Date(item.created_at) >= start
  }).length
})

const progressMetrics = computed(() => [
  { label: '今日', value: todayAnsweredCount.value, unit: '题' },
  { label: '正确率', value: Number(stats.value.accuracy || 0).toFixed(0), unit: '%' },
  { label: '累计', value: stats.value.total_questions || 0, unit: '题' },
  { label: '路径', value: pathProgressPercent.value, unit: '%' }
])

const recentRecords = computed(() => {
  return historyRecords.value.slice(0, 5).map((row) => ({
    id: row.id,
    title: row.question?.title || '题目已删除',
    subject: row.question?.subject || '—',
    correct: !!row.is_correct,
    timeLabel: formatRelativeTime(row.created_at),
    raw: row
  }))
})

onMounted(async () => {
  loading.value = true
  try {
    await loadContext(api, user.value.id)
    await Promise.all([loadSubjects(), loadStatistics(), loadPaths(), loadEvaluations(), loadHistory(), loadResources(), loadDueReviews()])
    await loadRecommendation()
  } finally {
    loading.value = false
    requestAnimationFrame(() => {
      bitsReady.value = true
    })
  }
})

watch(
  () => [route.query.subject, route.query.path_id],
  async () => {
    loading.value = true
    try {
      await loadPaths()
      await Promise.all([loadRecommendation(), loadResources(), loadEvaluations(), loadDueReviews()])
    } finally {
      loading.value = false
    }
  }
)

async function loadSubjects() {
  try {
    const data = await api.getSubjects()
    subjects.value = data.subjects || []
    planSubject.value = guidedIntake.value?.subject
      || (subjects.value.includes('Python') ? 'Python' : subjects.value[0] || '')
  } catch {
    subjects.value = ['Python', '数学', '英语', '物理', '化学', '数据结构']
    planSubject.value = 'Python'
  }
}

async function generatePath() {
  if (!planSubject.value) return
  generating.value = true
  generationState.value = advancePathGeneration(createPathGenerationState(), 'profile')
  try {
    const plannedPath = await planLearningPathForUser(api, user.value.id, planSubject.value, {
      onProgress: ({ phase, progress }) => {
        generationState.value = advancePathGeneration(generationState.value, phase, { progress })
      }
    })
    if (!plannedPath?.id) throw new Error('学习路径生成结果缺少 id')
    generationState.value = advancePathGeneration(generationState.value, 'switching')
    const nextContext = await switchContext(api, user.value.id, {
      subject: plannedPath.subject || planSubject.value,
      path_id: plannedPath.id
    })
    generationState.value = advancePathGeneration(generationState.value, 'complete')
    currentPath.value = nextContext.current_path || plannedPath
    await router.replace({ path: '/home', query: buildSubjectQuery(currentPath.value) })
    ElMessage.success('学习路径已生成')
    await loadPaths()
    await loadRecommendation()
  } catch (error) {
    console.error(error)
    generationState.value = failPathGeneration(generationState.value, error)
  } finally {
    generating.value = false
  }
}

function goTaskAction() {
  const action = todayTask.value.action
  if (action === 'plan') {
    generatePath()
    return
  }
  if (action === 'complete-stage') {
    goLearningPlan()
    return
  }
  if (action === 'practice' || action === 'stage-practice') {
    goPractice(action === 'practice')
    return
  }
  if (action.startsWith('mastery-')) {
    const assessmentType = action.replace('mastery-', '')
    router.push(buildMasteryAssessmentRoute({
      pathId: currentPath.value?.id,
      stageIndex: currentPath.value?.current_stage || 1,
      assessmentType,
      subject: currentPath.value?.subject || '',
      stageName: currentStage.value?.name || ''
    }))
    return
  }
  goLearningPlan()
}

function goLearningPlan() {
  if (!currentPath.value) {
    router.push('/learn')
    return
  }
  router.push(buildLearnRoute({
    pathId: currentPath.value.id,
    subject: currentPath.value.subject,
    stageIndex: currentPath.value.current_stage || 1,
    source: 'home'
  }))
}

function goCurrentStageResources() {
  router.push(buildResourceRoute({
    source: 'home',
    subject: currentPath.value?.subject || '',
    topic: currentStage.value?.topics?.[0] || currentStage.value?.name || '',
    stageName: currentStage.value?.name || '',
    pathId: currentPath.value?.id || '',
    pathTitle: currentPath.value?.title || '',
    type: 'lecture_doc',
    autoGenerate: true
  }))
}

function goPractice(weakMode = false) {
  router.push(buildPracticeRoute({
    source: 'home',
    subject: currentPath.value?.subject || '',
    topic: weakMode
      ? (recommendation.value?.weak_points?.[0] || currentStage.value?.topics?.[0] || '')
      : (currentStage.value?.topics?.[0] || currentStage.value?.name || ''),
    stageName: currentStage.value?.name || '',
    tab: 'bank',
    mode: weakMode ? 'weak' : 'stage'
  }))
}

function continueRecord(item) {
  const query = { tab: 'history' }
  if (item?.id) query.record_id = String(item.id)
  if (item?.raw?.question_id) query.question_id = String(item.raw.question_id)
  router.push({ path: '/practice-center', query })
}

async function loadStatistics() {
  try {
    stats.value = await api.getPracticeStatistics(user.value.id)
  } catch (error) {
    console.error(error)
  }
}

async function loadPaths() {
  const requestEpoch = ++pathsRequestEpoch
  try {
    const data = await api.getPaths(user.value.id)
    if (requestEpoch !== pathsRequestEpoch) return
    paths.value = data.paths || []
    currentPath.value = resolveActivePath(paths.value, context.value || {}, route.query)
    await loadStageProgress()
  } catch (error) {
    console.error(error)
  }
}

async function loadStageProgress() {
  if (!currentPath.value?.id) {
    stageProgress.value = null
    return
  }
  try {
    const stageIndex = currentPath.value.current_stage || 1
    stageProgress.value = await api.getStageProgress(
      currentPath.value.id,
      stageIndex,
      user.value.id
    )
  } catch (error) {
    console.error(error)
    stageProgress.value = null
  }
}

async function loadEvaluations() {
  try {
    const data = await api.getEvaluations(user.value.id, { limit: 1 })
    latestEvaluation.value = normalizeEvaluation((data.evaluations || [])[0] || null)
  } catch (error) {
    console.error(error)
  }
}

async function loadHistory() {
  try {
    const data = await api.getPracticeHistory(user.value.id, { limit: 20 })
    historyRecords.value = data.records || []
  } catch (error) {
    console.error(error)
  }
}

async function loadResources() {
  try {
    const data = await api.getUserResources(user.value.id, { limit: 50 })
    resources.value = data.resources || data || []
    if (!Array.isArray(resources.value)) resources.value = []
  } catch {
    resources.value = []
  }
}

async function loadRecommendation() {
  const subject = currentPath.value?.subject
  if (!subject || subject === 'general') return
  try {
    recommendation.value = await api.getRecommendations(user.value.id, subject)
  } catch (error) {
    console.error(error)
  }
}

async function loadDueReviews() {
  try {
    const data = await api.getDueMasteryReviews(user.value.id)
    dueReviews.value = data.reviews || []
  } catch {
    dueReviews.value = []
  }
}

function goDueReview(review) {
  router.push(buildMasteryAssessmentRoute({
    pathId: review.path_id,
    stageIndex: review.stage_index,
    assessmentType: 'delayed_review',
    subject: '',
    stageName: review.path_title || ''
  }))
}

function cleanJsonLikeText(text) {
  return String(text || '')
    .replace(/```json/gi, '')
    .replace(/```/g, '')
    .replace(/[“”]/g, '"')
    .replace(/[‘’]/g, "'")
    .replace(/：/g, ':')
    .trim()
}

function parseJsonLikeText(text) {
  const cleaned = cleanJsonLikeText(text)
  if (!cleaned) return null
  const candidates = [cleaned]
  const match = cleaned.match(/\{[\s\S]*\}/)
  if (match) candidates.unshift(match[0])
  for (const candidate of candidates) {
    try {
      return JSON.parse(candidate)
    } catch {}
  }
  return null
}

function normalizeStringList(value) {
  if (Array.isArray(value)) return value.map(item => String(item).trim()).filter(Boolean)
  if (typeof value === 'string' && value.trim()) {
    return value
      .split(/[\n,;；]/)
      .map(item => item.replace(/^[-*]\s*/, '').trim())
      .filter(Boolean)
  }
  return []
}

function normalizeEvaluation(raw) {
  if (!raw) return null
  let payload = { ...raw }
  const embedded = parseJsonLikeText(raw.report) || parseJsonLikeText(raw.specific_feedback)
  if (embedded && typeof embedded === 'object') {
    payload = { ...payload, ...embedded }
  }
  const specificFeedback = typeof payload.specific_feedback === 'string'
    ? cleanJsonLikeText(payload.specific_feedback)
    : ''
  return {
    ...payload,
    weaknesses_to_address: normalizeStringList(payload.weaknesses_to_address),
    next_focus_recommendations: normalizeStringList(payload.next_focus_recommendations),
    motivational_message: typeof payload.motivational_message === 'string' ? payload.motivational_message.trim() : '',
    specific_feedback: /^[\[{]/.test(specificFeedback) ? '' : specificFeedback
  }
}

function formatRelativeTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  const diff = Date.now() - date.getTime()
  const minutes = Math.floor(diff / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} 天前`
  return date.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' })
}
</script>

<style scoped>
.home {
  display: grid;
  gap: 16px;
}

.block {
  position: relative;
  isolation: isolate;
  padding: 18px 20px;
  border-radius: 20px;
  border: 1px solid var(--line-default);
  background: var(--layer-1, var(--surface-strong));
  box-shadow: var(--shadow-sm);
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
  overflow: hidden;
}

.block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.block-head h3 {
  margin: 0;
  font-size: 0.72rem;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--ink-faint);
}

.empty-hero {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 28px;
  padding: 28px 24px;
  border-color: rgba(var(--brand-rgb), 0.16);
  background:
    radial-gradient(100% 120% at 100% 0%, rgba(var(--brand-rgb), 0.16), transparent 52%),
    radial-gradient(90% 100% at 0% 100%, var(--accent-soft), transparent 48%),
    var(--layer-1, var(--surface-raised));
  box-shadow: var(--shadow-sm);
}

.empty-copy h2 {
  margin: 12px 0 8px;
  font-size: 1.45rem;
  letter-spacing: -0.03em;
  color: var(--ink-strong);
}

.empty-copy p {
  margin: 0;
  color: var(--ink-soft);
  line-height: 1.6;
  max-width: 36ch;
}

.empty-form label {
  display: block;
  margin-bottom: 8px;
  font-size: 0.75rem;
  font-weight: 650;
  color: var(--ink-faint);
  letter-spacing: 0.04em;
}

.subject-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.chip {
  border: 1px solid var(--line-default);
  background: var(--surface-raised);
  border-radius: 999px;
  padding: 8px 14px;
  font-size: 0.85rem;
  cursor: pointer;
  color: var(--ink-default);
}

.chip.on {
  border-color: rgba(var(--brand-rgb), 0.4);
  background: rgba(var(--brand-rgb), 0.12);
  color: var(--brand-700);
  font-weight: 600;
}

.task {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 22px 24px;
  border: 1px solid rgba(var(--brand-rgb), 0.18);
  background:
    linear-gradient(105deg, rgba(var(--brand-rgb), 0.1) 0%, transparent 42%),
    linear-gradient(255deg, var(--accent-soft) 0%, transparent 38%),
    var(--layer-1, var(--surface-raised));
  box-shadow: var(--shadow-sm);
}

.task :deep(.spotlight-body) {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  width: 100%;
}

.home :deep(.spotlight-card.block) {
  padding: 18px 20px;
}

.home :deep(.spotlight-card.task) {
  padding: 22px 24px;
}

.home :deep(.electric-border) {
  border-radius: 20px;
}

.home :deep(.electric-border .spotlight-card.task) {
  border-radius: 20px;
}

@media (max-width: 760px) {
  .task :deep(.spotlight-body) {
    flex-direction: column;
    align-items: stretch;
  }
}

.task-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.meta {
  color: var(--ink-soft);
  font-size: 0.75rem;
  font-weight: 500;
}

.task h2 {
  margin: 0;
  max-width: 36em;
  font-size: 1.3rem;
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.35;
  color: var(--ink-strong);
}

.task-why {
  margin: 10px 0 0;
  max-width: 48ch;
  color: var(--ink-soft);
  font-size: 0.88rem;
  line-height: 1.55;
}

.progress-line {
  margin-top: 14px;
  height: 6px;
  border-radius: 99px;
  background: var(--track-bg);
  overflow: hidden;
  max-width: 280px;
}

.progress-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--brand-500), var(--brand-700));
}

.task-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
}

.btn-primary,
.btn-secondary {
  border: 0;
  border-radius: 10px;
  min-height: 42px;
  padding: 0 18px;
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
}

.btn-primary {
  background: var(--brand-600);
  color: var(--brand-on, #fff);
  box-shadow: 0 6px 16px rgba(var(--brand-rgb), 0.32);
  border: none;
}

.btn-primary:hover {
  background: var(--brand-700);
}

.btn-primary:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  box-shadow: none;
}

.btn-secondary {
  background: var(--layer-1, var(--surface-raised));
  border: 1px solid rgba(var(--brand-rgb), 0.28);
  color: var(--brand-700);
}

.btn-secondary:hover {
  background: var(--brand-soft);
  border-color: rgba(var(--brand-rgb), 0.4);
}

.btn-text {
  border: 0;
  background: transparent;
  color: var(--brand-600);
  font-weight: 600;
  font-size: 0.85rem;
  cursor: pointer;
  padding: 4px 6px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0;
  padding: 4px 4px;
  background:
    linear-gradient(180deg, rgba(var(--brand-rgb), 0.04), transparent 48%),
    var(--layer-1, var(--surface-strong));
}

.stat {
  position: relative;
  display: grid;
  gap: 8px;
  padding: 16px 18px 18px;
  min-width: 0;
}

.stat:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 20%;
  right: 0;
  bottom: 20%;
  width: 1px;
  background: linear-gradient(180deg, transparent, rgba(var(--brand-rgb), 0.14), transparent);
}

.stat-label {
  display: block;
  color: var(--ink-faint);
  font-size: 0.8rem;
  font-weight: 650;
  letter-spacing: 0.04em;
}

.stat-value {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 6px;
  min-width: 0;
}

.stat-value strong {
  font-size: clamp(1.55rem, 1.3rem + 0.7vw, 1.9rem);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.035em;
  line-height: 1;
  color: var(--ink-strong);
}

.stat-value em {
  font-style: normal;
  font-size: 0.95rem;
  font-weight: 650;
  color: var(--ink-soft);
  line-height: 1;
}

.stat:last-child .stat-value strong {
  color: var(--brand-600);
}

.stat:last-child .stat-value em {
  color: var(--brand-600);
  opacity: 0.75;
}

.split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.stages {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 2px;
}

.stages li {
  display: grid;
  grid-template-columns: 26px 1fr;
  gap: 10px;
  align-items: start;
  padding: 10px;
  border-radius: 12px;
}

.stages li.current {
  background: var(--brand-soft);
  box-shadow: inset 3px 0 0 0 var(--brand-600);
}

.stages .n {
  display: grid;
  width: 24px;
  height: 24px;
  place-items: center;
  border-radius: 8px;
  background: var(--layer-2, var(--surface-muted));
  color: var(--ink-soft);
  font-size: 0.72rem;
  font-weight: 650;
}

.stages li.current .n {
  background: var(--brand-600);
  color: var(--brand-on, #fff);
  box-shadow: 0 2px 8px rgba(var(--brand-rgb), 0.3);
}

.stages li.done .n {
  background: var(--success-soft);
  color: var(--success-500);
}

.stages strong {
  display: block;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--ink-strong);
}

.stages em {
  display: block;
  margin-top: 2px;
  font-style: normal;
  color: var(--ink-faint);
  font-size: 0.75rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.todo-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 8px;
}

.todo-count {
  color: var(--ink-faint);
  font-size: 0.75rem;
}

.todo-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px;
  border: 1px solid var(--line-soft);
  border-radius: 12px;
  background: var(--layer-2, var(--surface-chip));
}

.todo-copy {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: start;
  gap: 8px;
  min-width: 0;
}

.todo-status {
  display: inline-flex;
  align-items: center;
  min-height: 22px;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-700);
  font-size: 0.68rem;
  font-weight: 650;
}

.todo-status.warning { background: var(--warning-soft); color: var(--warning-500); }
.todo-status.success { background: var(--success-soft); color: var(--success-500); }

.todo-copy strong {
  display: block;
  overflow: hidden;
  color: var(--ink-strong);
  font-size: 0.84rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.todo-copy p {
  margin: 4px 0 0;
  color: var(--ink-faint);
  font-size: 0.75rem;
  line-height: 1.45;
}

.todo-action {
  flex: 0 0 auto;
  color: var(--brand-700);
}

.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}

.table th {
  text-align: left;
  padding: 10px 8px;
  color: var(--ink-faint);
  font-weight: 600;
  font-size: 0.7rem;
  border-bottom: 1px solid var(--line-soft);
}

.table td {
  padding: 12px 8px;
  border-bottom: 1px solid var(--line-soft);
  vertical-align: middle;
}

.table tr:last-child td { border-bottom: 0; }

.table .title {
  font-weight: 500;
  color: var(--ink-strong);
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.muted { color: var(--ink-faint); }

.loading-block {
  text-align: center;
  color: var(--ink-soft);
  padding: 48px;
}

.review-due {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  border-color: var(--warning-soft);
  background:
    linear-gradient(100deg, var(--warning-soft), transparent 70%),
    var(--surface-raised);
}

.review-due h3 { margin: 8px 0 4px; }
.review-due p { margin: 0; color: var(--ink-soft); }

.status-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 650;
  background: var(--brand-soft);
  color: var(--brand-700);
  border: 1px solid rgba(var(--brand-rgb), 0.16);
}

.status-pill.warning {
  background: var(--accent-soft);
  color: var(--accent-text, var(--accent-600));
  border-color: rgba(var(--accent-rgb), 0.24);
}

.status-pill.success {
  background: var(--success-soft);
  color: var(--success-500);
  border-color: transparent;
}

.status-pill.info {
  background: var(--accent-soft);
  color: var(--accent-text, var(--accent-600));
  border-color: rgba(var(--accent-rgb), 0.24);
}

@media (max-width: 900px) {
  .empty-hero,
  .task {
    grid-template-columns: 1fr;
    flex-direction: column;
    align-items: flex-start;
  }
  .split { grid-template-columns: 1fr; }
  .stats { grid-template-columns: 1fr 1fr; }
  .stat:nth-child(2)::after { display: none; }
  .stat-value strong { font-size: 1.55rem; }
  .task-actions { width: 100%; flex-direction: row; }
}
</style>
