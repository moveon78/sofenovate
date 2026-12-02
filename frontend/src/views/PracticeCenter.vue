<template>
  <div class="pc bits-ready">
    <MasteryAssessmentPanel
      v-if="masteryMode"
      :path-id="masteryContext.pathId"
      :stage-index="masteryContext.stageIndex"
      :assessment-type="masteryContext.assessmentType"
      :resource-id="masteryContext.resourceId"
      :subject="contextSubject"
      :stage-name="stageName"
    />
    <template v-else>
    <!-- Stage / weak context banner -->
    <section v-if="contextBanner" class="context-banner">
      <div>
        <span class="ctx-label">{{ contextBanner.label }}</span>
        <strong>{{ contextBanner.title }}</strong>
        <p>{{ contextBanner.summary }}</p>
      </div>
      <button type="button" class="btn-text" @click="clearContext">清除筛选</button>
    </section>

    <header class="bar">
      <div class="tabs" role="tablist">
        <button
          v-for="item in tabItems"
          :key="item.key"
          type="button"
          role="tab"
          class="tab"
          :class="{ active: activeTab === item.key }"
          @click="setTab(item.key)"
        >
          {{ item.label }}
        </button>
      </div>
      <div class="nums">
        <span>题数 <b><CountUp :value="stats.total_questions || 0" /></b></span>
        <span>正确率 <b><CountUp :value="Number(stats.accuracy || 0).toFixed(0)" suffix="%" /></b></span>
        <span>错题 <b><CountUp :value="wrongCount" /></b></span>
      </div>
    </header>

    <div v-if="weakPointList.length || recommendedSubjects.length || stageTopic" class="filters">
      <template v-if="stageTopic">
        <span class="lab">阶段</span>
        <button type="button" class="chip active" @click="goToBankSubject(contextSubject || stageTopic)">
          {{ stageTopic }}
        </button>
      </template>
      <template v-if="weakPointList.length">
        <span class="lab">薄弱</span>
        <button
          v-for="point in weakPointList.slice(0, 4)"
          :key="point"
          type="button"
          class="chip danger"
          @click="goToBankSubject(point)"
        >
          {{ point }}
        </button>
      </template>
      <template v-if="recommendedSubjects.length">
        <span class="lab">再练</span>
        <button
          v-for="subject in recommendedSubjects"
          :key="subject"
          type="button"
          class="chip"
          @click="goToBankSubject(subject)"
        >
          {{ subject }}
        </button>
      </template>
      <button type="button" class="btn-text end" @click="router.push('/analytics')">分析</button>
      <button type="button" class="btn-text" @click="router.push('/home')">今日</button>
    </div>

    <section class="body">
      <KeepAlive :max="3">
        <component :is="activeComponent" :key="activeTab" :embedded="true" />
      </KeepAlive>
    </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../api'
import QuestionBank from './QuestionBank.vue'
import History from './History.vue'
import WrongQuestions from './WrongQuestions.vue'
import Progress from './Progress.vue'
import MasteryAssessmentPanel from '../components/mastery/MasteryAssessmentPanel.vue'
import { CountUp } from '../components/bits'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const stats = ref({ total_questions: 0, correct_count: 0, accuracy: 0, subject_stats: {} })

const tabItems = [
  { key: 'bank', label: '推荐练习' },
  { key: 'all', label: '全部题目' },
  { key: 'wrong', label: '错题库' },
  { key: 'history', label: '复盘' }
]

const activeTab = computed(() => {
  const queryTab = typeof route.query.tab === 'string' ? route.query.tab : 'bank'
  if (queryTab === 'progress') return 'history'
  if (queryTab === 'all') return 'all'
  if (queryTab === 'history') return 'history'
  if (queryTab === 'wrong') return 'wrong'
  return 'bank'
})

const activeComponent = computed(() => {
  if (activeTab.value === 'history') return History
  if (activeTab.value === 'wrong') return WrongQuestions
  return QuestionBank
})

const wrongCount = computed(() =>
  Math.max((stats.value.total_questions || 0) - (stats.value.correct_count || 0), 0)
)

const weakPointList = computed(() => {
  const pool = new Set()
  Object.values(stats.value.subject_stats || {}).forEach((item) => {
    for (const point of normalizeWeakPoints(item?.weak_points)) {
      pool.add(point)
    }
  })
  return [...pool]
})

const recommendedSubjects = computed(() => {
  return Object.entries(stats.value.subject_stats || {})
    .sort(([, a], [, b]) => Number(a?.accuracy || 0) - Number(b?.accuracy || 0))
    .map(([subject]) => subject)
    .slice(0, 3)
})

const stageTopic = computed(() =>
  typeof route.query.topic === 'string' ? route.query.topic : ''
)
const stageName = computed(() =>
  typeof route.query.stage_name === 'string' ? route.query.stage_name : ''
)
const contextSubject = computed(() =>
  typeof route.query.subject === 'string' ? route.query.subject : ''
)
const contextMode = computed(() =>
  typeof route.query.mode === 'string' ? route.query.mode : ''
)
const masteryContext = computed(() => ({
  pathId: Number(route.query.path_id || 0),
  stageIndex: Number(route.query.stage_index || 0),
  assessmentType: typeof route.query.assessment_type === 'string' ? route.query.assessment_type : '',
  resourceId: Number(route.query.resource_id || 0) || null
}))
const masteryMode = computed(() =>
  contextMode.value === 'mastery' &&
  masteryContext.value.pathId > 0 &&
  masteryContext.value.stageIndex > 0 &&
  ['diagnostic', 'exit_ticket', 'stage_gate', 'delayed_review'].includes(masteryContext.value.assessmentType)
)

const contextBanner = computed(() => {
  if (!contextSubject.value && !stageTopic.value && !stageName.value) return null
  if (contextMode.value === 'weak') {
    return {
      label: '针对性巩固',
      title: stageTopic.value || '薄弱点练习',
      summary: `根据错题与评估，优先练习「${stageTopic.value || contextSubject.value}」。`
    }
  }
  if (stageName.value || stageTopic.value) {
    return {
      label: '阶段练习',
      title: stageName.value || stageTopic.value,
      summary: contextSubject.value
        ? `围绕 ${contextSubject.value} · ${stageTopic.value || stageName.value} 选题。`
        : `围绕「${stageTopic.value || stageName.value}」选题。`
    }
  }
  if (contextSubject.value) {
    return {
      label: '科目筛选',
      title: contextSubject.value,
      summary: `当前已按 ${contextSubject.value} 筛选题库。`
    }
  }
  return null
})

onMounted(() => {
  loadStats()
})

async function loadStats() {
  try {
    stats.value = await api.getPracticeStatistics(user.value.id)
  } catch (error) {
    console.error(error)
  }
}

function setTab(tab) {
  if (tab === activeTab.value) return
  const nextQuery = { ...route.query, tab: tab === 'all' ? 'all' : tab }
  if (tab === 'bank' || tab === 'all') {
    // keep subject/topic for recommended; all can clear category focus later in bank
  }
  if (tab !== 'history') {
    delete nextQuery.record_id
    delete nextQuery.question_id
  }
  router.replace({ path: '/practice-center', query: nextQuery })
}

function goToBankSubject(subject) {
  // subject chip may be a weak point title — still pass as subject for filter when known
  const isKnownSubject = recommendedSubjects.value.includes(subject) || subject === contextSubject.value
  router.replace({
    path: '/practice-center',
    query: {
      tab: 'bank',
      subject: isKnownSubject ? subject : (contextSubject.value || subject),
      topic: isKnownSubject ? (stageTopic.value || '') : subject,
      mode: isKnownSubject ? (contextMode.value || 'stage') : 'weak'
    }
  })
}

function clearContext() {
  router.replace({ path: '/practice-center', query: { tab: ['history', 'wrong'].includes(activeTab.value) ? activeTab.value : 'bank' } })
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(0)}%`
}

function normalizeWeakPoints(value) {
  if (!value) return []
  if (Array.isArray(value)) return value.filter(Boolean)
  if (typeof value === 'string') {
    try {
      const parsed = JSON.parse(value)
      return Array.isArray(parsed) ? parsed.filter(Boolean) : []
    } catch {
      return value.split(/[,，;；]/).map((s) => s.trim()).filter(Boolean)
    }
  }
  return []
}
</script>

<style scoped>
.pc {
  display: grid;
  gap: 14px;
}

.context-banner {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding: 14px 16px;
  border-radius: 14px;
  border: 1px solid rgba(var(--brand-rgb), 0.2);
  background: linear-gradient(90deg, rgba(var(--brand-rgb), 0.12), var(--surface-chip));
}

.ctx-label {
  display: inline-block;
  margin-bottom: 4px;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--brand-600);
  text-transform: uppercase;
}

.context-banner strong {
  display: block;
  font-size: 0.95rem;
  color: var(--ink-strong);
}

.context-banner p {
  margin: 4px 0 0;
  font-size: 0.82rem;
  color: var(--ink-soft);
  line-height: 1.5;
}

.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 8px 4px;
}

.tabs {
  display: flex;
  gap: 4px;
  padding: 4px;
  border-radius: 12px;
  background: var(--surface-raised);
  border: 1px solid var(--line-soft);
}

.tab {
  border: 0;
  background: transparent;
  min-height: 36px;
  padding: 0 14px;
  border-radius: 9px;
  font-weight: 600;
  font-size: 0.875rem;
  color: var(--ink-soft);
  cursor: pointer;
}

.tab.active {
  background: var(--surface-strong);
  color: var(--ink-strong);
  box-shadow: 0 2px 8px rgba(15, 17, 21, 0.06);
}

.nums {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 0.8rem;
  color: var(--ink-soft);
}

.nums b {
  color: var(--ink-strong);
  font-variant-numeric: tabular-nums;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.lab {
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--ink-faint);
  letter-spacing: 0.04em;
}

.chip {
  border: 1px solid var(--line-default);
  background: var(--surface-raised);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 0.8rem;
  cursor: pointer;
  color: var(--ink-default);
}

.chip.active,
.chip:hover {
  border-color: rgba(var(--brand-rgb), 0.35);
  background: rgba(var(--brand-rgb), 0.1);
  color: var(--brand-700);
}

.chip.danger {
  border-color: rgba(196, 60, 60, 0.25);
  background: var(--danger-soft);
  color: var(--danger-500);
}

.btn-text {
  border: 0;
  background: transparent;
  color: var(--brand-600);
  font-weight: 600;
  font-size: 0.82rem;
  cursor: pointer;
  padding: 4px 6px;
}

.btn-text.end {
  margin-left: auto;
}

.body {
  min-height: 320px;
}
</style>
