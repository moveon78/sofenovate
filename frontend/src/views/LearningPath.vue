<template>
  <div class="page-stack learning-path-page">
    <section class="path-hero section-card">
      <div class="path-hero-main">
        <div class="hero-copy">

          <h1>{{ currentPath?.title || '个性化学习路径' }}</h1>
          <p>{{ currentPath?.description || '从画像、练习反馈和课程资料里整理出一条真正可继续推进的学习路线。' }}</p>
        </div>

        <div class="hero-controls">
          <el-select v-model="selectedSubject" placeholder="选择科目" @change="loadEvaluations">
            <el-option v-for="subject in subjects" :key="subject" :label="subject" :value="subject" />
          </el-select>
          <el-button type="primary" @click="generatePath" :loading="generating" :disabled="!selectedSubject">
            生成学习路径
          </el-button>
          <el-button plain @click="runEvaluation" :loading="evaluating" :disabled="!selectedSubject">
            重新评估
          </el-button>
        </div>
      </div>

      <div class="hero-summary-grid">
        <article class="summary-card highlight">
          <span>当前阶段</span>
          <strong>{{ currentStageLabel }}</strong>
          <p>{{ currentStageGoal }}</p>
        </article>
        <article class="summary-card">
          <span>路线位置</span>
          <strong>{{ routePositionLabel }}</strong>
          <p>{{ nextStageLabel }}</p>
        </article>
        <article class="summary-card action">
          <span>下一步动作</span>
          <strong>{{ primaryActionText }}</strong>
          <el-button type="primary" @click="continueCurrentStage" :disabled="!currentPath">
            继续当前阶段
          </el-button>
        </article>
      </div>
    </section>

    <section v-if="currentPath" class="route-layout">
      <article class="section-card route-board">
        <div class="section-title compact">
          <div>
            <h3>路线总览</h3>
            <p>每个阶段都是可点击站点，先看详情，再进入资源或练习。</p>
          </div>
          <div class="route-meta">
            <span>{{ progressPercent }}% 已推进</span>
            <span>{{ stageCount }} 个阶段</span>
          </div>
        </div>

        <div class="route-track">
          <div class="route-spine" aria-hidden="true"></div>
          <button
            v-for="stage in routeStages"
            :key="stage.key"
            :id="`route-stop-${stage.stageIndex}`"
            type="button"
            class="route-stop"
            :class="stage.state"
            @click="focusStage(stage.stageIndex)"
          >
            <div class="stop-marker">
              <span>{{ stage.step }}</span>
            </div>
            <div class="stop-card">
              <div class="stop-head">
                <strong>{{ stage.title }}</strong>
                <small>{{ stage.stateLabel }}</small>
              </div>
              <p>{{ stage.objective }}</p>
              <div class="stop-meta">
                <span>{{ stage.timeLabel }}</span>
                <span>{{ stage.topicLabel }}</span>
              </div>
            </div>
          </button>
        </div>
      </article>

      <aside class="section-card detail-layer">
        <div class="detail-topbar">

          <div class="detail-nav">
            <el-button plain size="small" @click="jumpAdjacentStage(-1)" :disabled="!hasPreviousStage">
              上一阶段
            </el-button>
            <el-button plain size="small" @click="jumpAdjacentStage(1)" :disabled="!hasNextStage">
              下一阶段
            </el-button>
          </div>
        </div>

        <div class="detail-header">
          <div>
            <h3>{{ displayStageLabel }}</h3>
            <p>{{ displayStageGoal }}</p>
          </div>
          <span class="detail-state" :class="displayStageState">{{ displayStageStateLabel }}</span>
        </div>

        <div class="detail-block">
          <span>为什么先学这个</span>
          <p>{{ displayStageReason }}</p>
        </div>

        <div class="detail-block">
          <span>先学什么</span>
          <div class="detail-list">
            <article v-for="item in displayLearningChecklist" :key="item.title" class="detail-list-item">
              <strong>{{ item.title }}</strong>
              <p>{{ item.copy }}</p>
            </article>
          </div>
        </div>

        <div class="detail-block">
          <span>推荐资源</span>
          <div v-if="displayStageResources.length" class="resource-pill-list">
            <button
              v-for="item in displayStageResources"
              :key="item"
              type="button"
              class="resource-pill"
              @click="openStageResources(item)"
            >
              {{ item }}
            </button>
          </div>
          <p v-else class="detail-fallback">当前阶段暂无显式资源字段，进入资源页后会按目标和主题自动兜底推荐。</p>
        </div>

        <div class="detail-actions">
          <el-button type="primary" @click="startStageLearning">
            开始学习
          </el-button>
          <el-button plain @click="openStagePractice">
            去练习
          </el-button>
          <el-button plain @click="openStageGraph">
            查看相关图谱
          </el-button>
          <el-button text @click="openStageResources()">
            查看扩展资源
          </el-button>
        </div>

        <div v-if="latestEvaluation" class="detail-feedback">
          <div class="feedback-head">
            <strong>最近评估提示</strong>
            <span>{{ Number(latestEvaluation.overall_score || 0).toFixed(0) }}</span>
          </div>
          <p>{{ latestEvaluation.motivational_message || latestEvaluation.specific_feedback || '—' }}</p>
          <div class="feedback-tags">
            <span v-for="item in evaluationFocusTags" :key="item">{{ item }}</span>
          </div>
        </div>
      </aside>
    </section>

    <section v-if="paths.length > 1" class="path-catalog">
      <div class="section-title compact">
        <div>
          <h3>其他可切换路径</h3>
          <p>多路径用户在这里快速切换，但不干扰当前路线的主线阅读。</p>
        </div>
      </div>

      <div class="catalog-grid">
        <button
          v-for="path in orderedPaths"
          :key="path.id"
          type="button"
          class="catalog-card section-card"
          :class="{ active: currentPath?.id === path.id }"
          @click="switchPath(path)"
        >
          <span class="section-kicker">{{ path.subject || '综合方向' }}</span>
          <strong>{{ path.title || '学习路径' }}</strong>
          <p>{{ path.description || '根据画像和练习反馈生成的阶段式路线。' }}</p>
          <small>{{ (path.stages || []).length }} 个阶段</small>
        </button>
      </div>
    </section>

    <section v-if="!currentPath" class="empty-path">
      <article class="section-card empty-card">
        <h3>还没有学习路径</h3>
        <p>先选择科目并生成路径，页面会切换成“路线 + 阶段详情层”的学习主线视图。</p>
        <el-button type="primary" size="large" @click="generatePath" :disabled="!selectedSubject" :loading="generating">
          开始规划
        </el-button>
      </article>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { buildResourceRoute } from '../utils/learningContext'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const paths = ref([])
const currentPath = ref(null)
const subjects = ref([])
const selectedSubject = ref('')
const generating = ref(false)
const evaluating = ref(false)
const evaluations = ref([])
const focusedStageIndex = ref(null)

const stageCount = computed(() => currentPath.value?.stages?.length || 0)
const currentStageIndex = computed(() => currentPath.value?.current_stage || 1)
const displayStageIndex = computed(() => {
  if (!currentPath.value) return 1
  const fallback = currentPath.value.current_stage || 1
  const index = focusedStageIndex.value || fallback
  return Math.min(Math.max(index, 1), Math.max(stageCount.value, 1))
})
const currentStage = computed(() => currentPath.value?.stages?.[Math.max(currentStageIndex.value - 1, 0)] || null)
const displayStage = computed(() => currentPath.value?.stages?.[Math.max(displayStageIndex.value - 1, 0)] || null)
const latestEvaluation = computed(() => normalizeEvaluation(evaluations.value[0] || null))
const progressPercent = computed(() => {
  if (!stageCount.value) return 0
  return Math.round((Math.min(currentStageIndex.value, stageCount.value) / stageCount.value) * 100)
})
const currentStageLabel = computed(() => currentStage.value?.name || (currentPath.value ? `阶段 ${currentStageIndex.value}` : '等待生成'))
const currentStageGoal = computed(() => currentStage.value?.goals?.[0] || currentStage.value?.topics?.slice(0, 2).join(' · ') || '—')
const routePositionLabel = computed(() => currentPath.value ? `${currentStageIndex.value}/${stageCount.value}` : '未开始')
const nextStageLabel = computed(() => {
  if (!currentPath.value) return '先生成路径'
  const nextStage = currentPath.value.stages?.[currentStageIndex.value]
  return nextStage?.name ? `下一站：${nextStage.name}` : '当前就是最后阶段'
})
const primaryActionText = computed(() => currentPath.value ? `进入 ${currentStageLabel.value} 的详情层` : '先生成一条学习路径')
const displayStageLabel = computed(() => displayStage.value?.name || `阶段 ${displayStageIndex.value}`)
const displayStageGoal = computed(() => displayStage.value?.goals?.[0] || displayStage.value?.topics?.slice(0, 2).join(' · ') || '进入资源或练习前，先明确这个阶段的主目标。')
const displayStageResources = computed(() => displayStage.value?.resources?.filter(Boolean) || [])
const displayStageReason = computed(() => {
  if (!currentPath.value) return '系统会根据当前阶段位置、资源覆盖和练习反馈决定先后顺序。'
  const topicLead = displayStage.value?.topics?.[0]
  const prerequisite = displayStage.value?.prerequisites?.[0]
  if (topicLead && prerequisite) {
    return `这一阶段会先把「${prerequisite}」和「${topicLead}」接起来，避免直接跳进更后的内容。`
  }
  if (topicLead) {
    return `当前主线优先推进「${topicLead}」，因为它会影响后续阶段的理解和练习效率。`
  }
  return '当前阶段'
})
const displayStageState = computed(() => {
  if (displayStageIndex.value < currentStageIndex.value) return 'done'
  if (displayStageIndex.value === currentStageIndex.value) return 'current'
  return 'upcoming'
})
const displayStageStateLabel = computed(() => {
  if (displayStageState.value === 'done') return '已完成'
  if (displayStageState.value === 'current') return '进行中'
  return '未开始'
})
const displayLearningChecklist = computed(() => {
  const goals = displayStage.value?.goals || []
  const topics = displayStage.value?.topics || []
  const prerequisites = displayStage.value?.prerequisites || []
  const list = [
    goals[0] ? { title: '阶段目标', copy: goals[0] } : null,
    topics[0] ? { title: '优先主题', copy: topics.slice(0, 3).join(' · ') } : null,
    prerequisites[0] ? { title: '进入前提', copy: prerequisites.slice(0, 2).join(' · ') } : null
  ].filter(Boolean)
  return list.length ? list : [{ title: '默认动作', copy: '先打开该阶段推荐资源，再做一轮对应练习，最后回到路线看是否需要前后切换。' }]
})
const evaluationFocusTags = computed(() => [
  ...(latestEvaluation.value?.weaknesses_to_address || []),
  ...(latestEvaluation.value?.next_focus_recommendations || [])
].filter(Boolean).slice(0, 4))
const hasPreviousStage = computed(() => displayStageIndex.value > 1)
const hasNextStage = computed(() => displayStageIndex.value < stageCount.value)
const orderedPaths = computed(() => {
  if (!currentPath.value) return paths.value
  return [currentPath.value, ...paths.value.filter(item => item.id !== currentPath.value.id)]
})
const routeStages = computed(() => {
  return (currentPath.value?.stages || []).map((stage, index) => {
    const stageIndex = index + 1
    const state = stageIndex < currentStageIndex.value ? 'done' : stageIndex === currentStageIndex.value ? 'current' : 'upcoming'
    return {
      key: `${stage.name || 'stage'}-${index}`,
      stageIndex,
      step: String(stageIndex).padStart(2, '0'),
      title: stage.name || `阶段 ${stageIndex}`,
      objective: stage.goals?.[0] || stage.topics?.slice(0, 2).join(' · ') || '继续推进这一阶段。',
      timeLabel: `${stage.estimated_hours || 0}h`,
      topicLabel: `${(stage.topics || []).length} 个主题`,
      state,
      stateLabel: state === 'done' ? '已完成' : state === 'current' ? '当前阶段' : '待开始'
    }
  })
})

onMounted(async () => {
  syncRouteContext()
  await Promise.all([loadSubjects(), loadPaths(), loadEvaluations()])
  if (route.query.auto_generate === '1' && selectedSubject.value) {
    await generatePath()
  }
})

watch(
  () => route.query,
  async () => {
    syncRouteContext()
    await Promise.all([loadPaths(), loadEvaluations()])
  }
)

async function loadSubjects() {
  try {
    const data = await api.getSubjects()
    subjects.value = data.subjects || []
    if (!selectedSubject.value && subjects.value.length) {
      selectedSubject.value = subjects.value[0]
    }
  } catch (error) {
    console.error(error)
  }
}

async function loadPaths() {
  try {
    const data = await api.getPaths(user.value.id)
    paths.value = data.paths || []
    if (!paths.value.length) {
      currentPath.value = null
      return
    }

    const routedSubject = typeof route.query.subject === 'string' ? route.query.subject : ''
    const routedPathId = typeof route.query.path_id === 'string' ? route.query.path_id : ''
    currentPath.value = routedPathId
      ? paths.value.find(item => String(item.id) === routedPathId) || null
      : null

    if (!currentPath.value) {
      currentPath.value = routedSubject
        ? paths.value.find(item => item.subject === routedSubject) || paths.value[0]
        : paths.value[0]
    }

    if (currentPath.value?.subject && currentPath.value.subject !== 'general') {
      selectedSubject.value = currentPath.value.subject
    }

    syncStageFocus()
    await scrollToFocusedStage()
  } catch (error) {
    console.error(error)
  }
}

async function loadEvaluations() {
  try {
    const params = selectedSubject.value ? { subject: selectedSubject.value } : {}
    const data = await api.getEvaluations(user.value.id, params)
    evaluations.value = data.evaluations || []
  } catch (error) {
    console.error(error)
  }
}

async function generatePath() {
  if (!selectedSubject.value) return

  let profileData = null
  let statsData = {}
  try {
    const profileRes = await api.getProfile(user.value.id)
    if (profileRes.exists) profileData = profileRes.profile
  } catch (error) {
    console.error(error)
  }
  try {
    statsData = await api.getPracticeStatistics(user.value.id)
  } catch (error) {
    console.error(error)
  }

  generating.value = true
  try {
    currentPath.value = await api.planPath({
      user_id: user.value.id,
      subject: selectedSubject.value,
      profile: profileData,
      progress_data: statsData
    })
    ElMessage.success('学习路径已生成')
    focusedStageIndex.value = currentPath.value?.current_stage || 1
    await Promise.all([loadPaths(), loadEvaluations()])
  } catch (error) {
    console.error(error)
    ElMessage.error('生成路径失败')
  } finally {
    generating.value = false
  }
}

async function runEvaluation() {
  if (!selectedSubject.value) return

  let profileData = null
  let statsData = {}
  try {
    const profileRes = await api.getProfile(user.value.id)
    if (profileRes.exists) profileData = profileRes.profile
  } catch (error) {
    console.error(error)
  }
  try {
    statsData = await api.getPracticeStatistics(user.value.id)
  } catch (error) {
    console.error(error)
  }

  evaluating.value = true
  try {
    const result = await api.evaluateLearning({
      user_id: user.value.id,
      subject: selectedSubject.value,
      profile: profileData,
      stats: statsData
    })
    ElMessage.success(result.adjusted_path_id ? '评估完成，路径已自动调整' : '评估报告已生成')
    await Promise.all([loadEvaluations(), loadPaths()])
  } catch (error) {
    console.error(error)
    ElMessage.error('评估失败')
  } finally {
    evaluating.value = false
  }
}

function switchPath(path) {
  currentPath.value = path
  focusedStageIndex.value = path.current_stage || 1
  if (path.subject && path.subject !== 'general') {
    selectedSubject.value = path.subject
  }
  loadEvaluations()
  replaceStageQuery()
}

function focusStage(stageIndex) {
  focusedStageIndex.value = stageIndex
  replaceStageQuery()
  scrollToFocusedStage()
}

function continueCurrentStage() {
  if (!currentPath.value) return
  focusStage(currentPath.value.current_stage || 1)
}

function jumpAdjacentStage(delta) {
  const nextIndex = displayStageIndex.value + delta
  if (nextIndex < 1 || nextIndex > stageCount.value) return
  focusStage(nextIndex)
}

function startStageLearning() {
  openStageResources(displayStageResources.value[0] || '')
}

function openStageResources(resourceName = '') {
  router.push(buildResourceRoute({
    source: 'learning-plan',
    subject: currentPath.value?.subject || '',
    topic: resourceName || displayStage.value?.topics?.[0] || displayStage.value?.name || '',
    stageName: displayStage.value?.name || '',
    pathId: currentPath.value?.id || '',
    pathTitle: currentPath.value?.title || '',
    type: 'lecture_doc'
  }))
}

function openStagePractice() {
  router.push({
    path: '/practice-center',
    query: {
      tab: 'bank',
      subject: currentPath.value?.subject || '',
      category: displayStage.value?.topics?.[0] || displayStage.value?.name || ''
    }
  })
}

function openStageGraph() {
  router.push({
    path: '/knowledge-graph',
    query: {
      subject: currentPath.value?.subject || '',
      topic: displayStage.value?.topics?.[0] || displayStage.value?.name || ''
    }
  })
}

function replaceStageQuery() {
  router.replace({
    path: '/learning-plan',
    query: {
      ...route.query,
      path_id: String(currentPath.value?.id || ''),
      subject: currentPath.value?.subject || '',
      stage_index: String(focusedStageIndex.value || currentPath.value?.current_stage || 1)
    }
  })
}

function syncRouteContext() {
  if (typeof route.query.subject === 'string' && route.query.subject) {
    selectedSubject.value = route.query.subject
  }
  focusedStageIndex.value = null
  if (typeof route.query.stage_index === 'string' && route.query.stage_index) {
    const parsed = Number(route.query.stage_index)
    if (Number.isFinite(parsed) && parsed > 0) {
      focusedStageIndex.value = parsed
    }
  }
}

function syncStageFocus() {
  if (!currentPath.value) {
    focusedStageIndex.value = null
    return
  }
  if (!focusedStageIndex.value) {
    focusedStageIndex.value = currentPath.value.current_stage || 1
    return
  }
  const max = currentPath.value.stages?.length || 0
  if (focusedStageIndex.value > max) {
    focusedStageIndex.value = max || null
  }
}

async function scrollToFocusedStage() {
  if (!focusedStageIndex.value) return
  await nextTick()
  const target = document.getElementById(`route-stop-${focusedStageIndex.value}`)
  target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

function cleanJsonLikeText(text) {
  return String(text || '')
    .replace(/```json/gi, '')
    .replace(/```/g, '')
    .replace(/[“”]/g, '"')
    .replace(/[‘’]/g, '"')
    .replace(/：/g, ':')
    .trim()
}

function parseJsonLikeText(text) {
  const cleaned = cleanJsonLikeText(text)
  if (!cleaned) return null
  const directCandidates = [cleaned]
  const match = cleaned.match(/\{[\s\S]*\}/)
  if (match) directCandidates.unshift(match[0])
  for (const candidate of directCandidates) {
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

  const dimensions = payload.dimensions && typeof payload.dimensions === 'object' ? payload.dimensions : {}
  const quickDimensions = payload.quick_stats?.dimensions && typeof payload.quick_stats.dimensions === 'object'
    ? payload.quick_stats.dimensions
    : {}

  return {
    ...payload,
    overall_score: Number(payload.overall_score ?? payload.quick_stats?.overall_score ?? 0) || 0,
    dimensions: {
      accuracy_score: Number(dimensions.accuracy_score ?? quickDimensions.accuracy_score ?? 0) || 0,
      efficiency_score: Number(dimensions.efficiency_score ?? quickDimensions.efficiency_score ?? 0) || 0,
      stability_score: Number(dimensions.stability_score ?? quickDimensions.stability_score ?? 0) || 0,
      progress_score: Number(dimensions.progress_score ?? quickDimensions.progress_score ?? 0) || 0,
      coverage_score: Number(dimensions.coverage_score ?? quickDimensions.coverage_score ?? 0) || 0
    },
    strengths: normalizeStringList(payload.strengths),
    weaknesses_to_address: normalizeStringList(payload.weaknesses_to_address),
    next_focus_recommendations: normalizeStringList(payload.next_focus_recommendations),
    specific_feedback: typeof payload.specific_feedback === 'string' ? cleanJsonLikeText(payload.specific_feedback) : '',
    motivational_message: typeof payload.motivational_message === 'string' ? payload.motivational_message.trim() : ''
  }
}
</script>

<style scoped>
.learning-path-page {
  gap: 22px;
}

.path-hero,
.route-board,
.detail-layer,
.catalog-card,
.empty-card {
  padding: 28px;
}

.path-hero {
  display: grid;
  gap: 20px;
}

.path-hero-main,
.hero-controls,
.hero-summary-grid,
.route-layout {
  display: grid;
  gap: 14px;
}

.path-hero-main {
  grid-template-columns: minmax(0, 1fr) minmax(320px, 0.9fr);
  align-items: end;
}

.hero-copy h1 {
  margin: 10px 0;
  font-size: clamp(2rem, 1.7rem + 0.8vw, 2.9rem);
  line-height: 1.08;
  letter-spacing: -0.05em;
}

.hero-copy p,
.summary-card p,
.stop-card p,
.detail-header p,
.detail-block p,
.detail-list-item p,
.detail-feedback p,
.catalog-card p {
  margin: 0;
  color: var(--ink-soft);
  line-height: 1.76;
}

.hero-controls {
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
}

.hero-summary-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.summary-card {
  display: grid;
  gap: 8px;
  padding: 18px;
  border: 1px solid rgba(33, 36, 42, 0.08);
  border-radius: var(--radius-lg);
  background: var(--surface-base);
  box-shadow: 0 12px 30px rgba(34, 37, 41, 0.04);
}

.summary-card.highlight {
  background:
    radial-gradient(circle at top right, rgba(202, 212, 228, 0.76), transparent 30%),
    var(--surface-base);
}

.summary-card.action {
  align-content: start;
}

.summary-card span,
.detail-block > span,
.detail-feedback strong:first-child {
  color: var(--ink-faint);
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.summary-card strong {
  color: var(--ink-strong);
  font-size: 1.16rem;
}

.route-layout {
  grid-template-columns: minmax(0, 1.08fr) minmax(320px, 0.92fr);
  align-items: start;
}

.route-meta {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.route-meta span,
.stop-meta span,
.catalog-card small {
  display: inline-flex;
  min-height: 30px;
  align-items: center;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(245, 240, 234, 0.96);
  color: var(--ink-soft);
  font-size: 0.8rem;
}

.route-track {
  position: relative;
  display: grid;
  gap: 18px;
  margin-top: 18px;
}

.route-spine {
  position: absolute;
  top: 18px;
  bottom: 18px;
  left: 18px;
  width: 2px;
  background: linear-gradient(
    180deg,
    rgba(var(--brand-rgb), 0.16),
    rgba(var(--brand-rgb), 0.32),
    rgba(var(--brand-rgb), 0.16)
  );
}

.route-stop {
  position: relative;
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
  padding: 0;
  text-align: left;
  background: transparent;
}

.stop-marker {
  position: relative;
  z-index: 1;
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: rgba(245, 240, 234, 0.98);
  border: 1px solid rgba(111, 133, 168, 0.18);
  color: var(--ink-soft);
  font-weight: 700;
}

.stop-card {
  display: grid;
  gap: 10px;
  padding: 18px;
  border: 1px solid rgba(33, 36, 42, 0.08);
  border-radius: var(--radius-lg);
  background: var(--surface-base);
  box-shadow: 0 12px 30px rgba(34, 37, 41, 0.04);
  transition:
    transform var(--motion-fast) var(--ease-standard),
    box-shadow var(--motion-base) var(--ease-premium),
    border-color var(--motion-fast) var(--ease-standard);
}

.route-stop:hover .stop-card,
.route-stop.current .stop-card,
.route-stop:focus-visible .stop-card {
  transform: translateY(-2px);
  border-color: rgba(var(--brand-rgb), 0.22);
  box-shadow: 0 18px 34px rgba(34, 37, 41, 0.08);
}

.route-stop.current .stop-card {
  background:
    radial-gradient(circle at top right, rgba(var(--brand-rgb), 0.1), transparent 30%),
    var(--surface-base);
}

.route-stop.current .stop-marker,
.detail-state.current {
  background: var(--brand-600);
  color: var(--brand-on, #f7faf9);
}

.route-stop.done .stop-marker,
.detail-state.done {
  background: var(--success-500, #3d6b4f);
  color: var(--brand-on, #f7faf9);
}

.stop-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: center;
}

.stop-head strong,
.detail-header h3,
.detail-list-item strong,
.feedback-head strong,
.catalog-card strong {
  color: var(--ink-strong);
}

.stop-head small,
.detail-fallback {
  color: var(--ink-soft);
}

.stop-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.detail-layer {
  display: grid;
  gap: 18px;
  position: sticky;
  top: 24px;
}

.detail-topbar,
.detail-nav,
.detail-actions,
.feedback-head,
.feedback-tags {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
}

.detail-topbar,
.detail-header,
.feedback-head {
  justify-content: space-between;
}

.detail-header {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.detail-header h3 {
  margin: 0 0 8px;
  font-size: 1.5rem;
}

.detail-state {
  display: inline-flex;
  min-height: 34px;
  align-items: center;
  padding: 0 14px;
  border-radius: 999px;
  background: rgba(245, 240, 234, 0.96);
  color: var(--ink-soft);
  font-size: 0.84rem;
  font-weight: 700;
}

.detail-block {
  display: grid;
  gap: 12px;
}

.detail-list {
  display: grid;
  gap: 10px;
}

.detail-list-item {
  padding: 14px 16px;
  border: 1px solid rgba(33, 36, 42, 0.08);
  border-radius: var(--radius-md);
  background: var(--surface-base);
}

.resource-pill-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.resource-pill {
  display: inline-flex;
  min-height: 34px;
  align-items: center;
  padding: 0 14px;
  border: 1px solid var(--brand-soft);
  border-radius: 999px;
  background: rgba(245, 240, 234, 0.96);
  color: var(--ink-default);
  transition:
    transform var(--motion-fast) var(--ease-standard),
    border-color var(--motion-fast) var(--ease-standard),
    box-shadow var(--motion-fast) var(--ease-standard);
}

.resource-pill:hover {
  transform: translateY(-1px);
  border-color: rgba(79, 70, 229, 0.22);
  box-shadow: 0 12px 22px rgba(34, 37, 41, 0.08);
}

.detail-actions {
  margin-top: 4px;
}

.detail-feedback {
  display: grid;
  gap: 10px;
  padding: 18px;
  border-radius: var(--radius-md);
  background: rgba(245, 240, 234, 0.76);
  border: 1px solid rgba(33, 36, 42, 0.06);
}

.feedback-head span {
  display: inline-flex;
  min-width: 48px;
  justify-content: center;
  align-items: center;
  padding: 0 12px;
  border-radius: 999px;
  background: var(--surface-base);
  color: var(--ink-strong);
  font-weight: 700;
}

.feedback-tags span {
  display: inline-flex;
  min-height: 30px;
  align-items: center;
  padding: 0 12px;
  border-radius: 999px;
  background: var(--surface-base);
  color: var(--ink-soft);
  font-size: 0.82rem;
}

.path-catalog {
  display: grid;
  gap: 14px;
}

.catalog-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}

.catalog-card {
  display: grid;
  gap: 10px;
  text-align: left;
  border: 1px solid rgba(33, 36, 42, 0.08);
  transition:
    transform var(--motion-fast) var(--ease-standard),
    box-shadow var(--motion-base) var(--ease-premium),
    border-color var(--motion-fast) var(--ease-standard);
}

.catalog-card:hover,
.catalog-card.active {
  transform: translateY(-2px);
  border-color: rgba(79, 70, 229, 0.22);
  box-shadow: 0 18px 34px rgba(34, 37, 41, 0.07);
}

.empty-card {
  display: grid;
  justify-items: center;
  gap: 12px;
  padding: 40px 20px;
  text-align: center;
}

.empty-card h3 {
  margin: 0;
}

.empty-card p {
  max-width: 38ch;
  margin: 0;
  color: var(--ink-soft);
  line-height: 1.76;
}

@media (max-width: 1180px) {
  .route-layout {
    grid-template-columns: 1fr;
  }

  .detail-layer {
    position: static;
  }
}

@media (max-width: 900px) {
  .path-hero-main,
  .hero-summary-grid {
    grid-template-columns: 1fr;
  }

  .hero-controls {
    grid-template-columns: 1fr;
  }

  .hero-controls :deep(.el-select),
  .hero-controls :deep(.el-button) {
    width: 100%;
  }
}

@media (max-width: 760px) {
  .path-hero,
  .route-board,
  .detail-layer,
  .catalog-card {
    padding: 18px;
  }

  .detail-header,
  .detail-topbar,
  .feedback-head {
    flex-direction: column;
    align-items: stretch;
  }

  .detail-actions :deep(.el-button),
  .detail-nav :deep(.el-button) {
    width: 100%;
  }
}
</style>
