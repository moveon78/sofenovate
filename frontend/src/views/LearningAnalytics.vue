<template>
  <div class="page-stack analytics-page bits-ready">
    <section class="section-card">
      <div class="head">
        <div>
          <h2>分析</h2>
          <p class="sub">正确率、练习量与薄弱知识点集中展示</p>
        </div>
        <div class="head-actions">
          <button type="button" class="btn-primary" @click="generateDiagnosis" :disabled="diagnosisLoading">
            {{ diagnosisLoading ? '诊断中…' : diagnosis ? '更新学情诊断' : 'AI 学情诊断' }}
          </button>
          <button type="button" class="btn-secondary" @click="runEvaluate" :disabled="evaluating">
            {{ evaluating ? '评估中…' : '刷新评估' }}
          </button>
          <StarBorder tag="button" type="button" @click="goPractice">去练习</StarBorder>
        </div>
      </div>
      <MetricStrip :items="summaryMetrics" />
    </section>

    <section class="section-card data-analysis-card" v-loading="analyticsLoading || diagnosisLoading">
      <div class="head">
        <div>
          <h3>学习数据诊断</h3>
          <p class="sub">按科目或题库路径查看真实练习记录，再生成可执行建议。</p>
        </div>
        <span class="data-note">{{ analytics.data_limited ? '记录较少，结果仅供参考' : '依据已保存学习记录' }}</span>
      </div>
      <div class="analytics-filters">
        <div class="filter-group">
          <button type="button" :class="{ active: dimension === 'subject' }" @click="changeDimension('subject')">按科目</button>
          <button type="button" :class="{ active: dimension === 'bank_path' }" @click="changeDimension('bank_path')">按题库路径</button>
        </div>
        <div class="filter-group">
          <button v-for="item in rangeOptions" :key="item.value" type="button" :class="{ active: rangeKey === item.value }" @click="changeRange(item.value)">{{ item.label }}</button>
        </div>
      </div>
      <div class="analytics-summary-line">
        <span>已练 <strong>{{ analytics.summary.total_practiced || 0 }}</strong> 题</span>
        <span>正确率 <strong>{{ Number(analytics.summary.accuracy || 0).toFixed(1) }}%</strong></span>
        <span>平均用时 <strong>{{ analytics.summary.average_duration_seconds || 0 }} 秒</strong></span>
      </div>
      <section v-if="analytics.trend.length" class="trend-section" aria-label="练习数量与正确率趋势图">
        <div class="trend-heading">
          <div><strong>练习数量与正确率</strong><span>当前筛选范围内的每日变化</span></div>
          <div class="trend-legend"><span><i class="practice-dot" />练习数量</span><span><i class="accuracy-dot" />正确率</span></div>
        </div>
        <div class="analytics-chart" role="img" aria-label="每日练习数量与正确率趋势">
          <svg viewBox="0 0 100 50" preserveAspectRatio="none">
            <polyline class="practice-line" :points="practicePoints" />
            <polyline class="accuracy-line" :points="accuracyPoints" />
          </svg>
          <div class="chart-axis"><span v-for="item in chartLabels" :key="item.date">{{ item.label }}</span></div>
        </div>
      </section>
      <div v-if="analytics.rows.length" class="analytics-rows">
        <article v-for="row in analytics.rows.slice(0, 6)" :key="`${row.path}-${row.name}`" class="analytics-row">
          <div><strong>{{ row.name }}</strong><small>{{ row.path }}</small></div>
          <span>{{ row.total_practiced }} 题 · {{ Number(row.accuracy || 0).toFixed(1) }}%</span>
          <button type="button" class="row-action" @click="goWeakPractice(row)">专项练习</button>
        </article>
      </div>
      <el-empty v-else description="当前范围内还没有练习记录" :image-size="42" />

      <div class="diagnosis-panel">
        <div class="diagnosis-heading"><strong>AI 学情诊断</strong><span v-if="diagnosisCreatedAt">{{ formatDate(diagnosisCreatedAt) }}</span></div>
        <el-empty v-if="!diagnosis && !diagnosisLoading" description="点击上方“AI 学情诊断”生成当前范围分析" :image-size="42" />
        <template v-else-if="diagnosis">
          <p class="diagnosis-overview">{{ diagnosis.overview }}</p>
          <div class="diagnosis-grid">
            <article><strong>主要薄弱点</strong><ul v-if="diagnosis.weak_points?.length"><li v-for="item in diagnosis.weak_points" :key="`${item.subject}-${item.topic}`">{{ item.subject }} · {{ item.topic }} <small>错 {{ item.wrong_count }} 题</small></li></ul><span v-else>暂无集中的薄弱点。</span></article>
            <article><strong>原因与下一步</strong><ul v-if="diagnosis.reasons?.length"><li v-for="reason in diagnosis.reasons" :key="reason">{{ reason }}</li></ul><span v-else>继续完成练习后可获得更具体的建议。</span></article>
          </div>
          <div v-if="diagnosis.recommendations?.length" class="diagnosis-actions">
            <button v-for="item in diagnosis.recommendations" :key="`${item.action}-${item.subject}-${item.topic}`" type="button" class="row-action" @click="runDiagnosisAction(item)">{{ item.text }}</button>
          </div>
        </template>
      </div>
    </section>

    <section v-if="weakPoints.length" class="section-card weak-card">
      <div class="head">
        <div>
          <h3>薄弱点</h3>
          <p class="sub">建议优先巩固这些内容</p>
        </div>
        <button type="button" class="btn-primary" @click="goWeakPractice">去练这些</button>
      </div>
      <div class="weak-tags">
        <button
          v-for="point in weakPoints"
          :key="point"
          type="button"
          class="weak-tag"
          @click="goWeakPractice(point)"
        >
          {{ point }}
        </button>
      </div>
    </section>

    <Progress />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import Progress from './Progress.vue'
import MetricStrip from '../components/ui/MetricStrip.vue'
import { StarBorder } from '../components/bits'
import { buildPracticeRoute } from '../utils/learningContext'

const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const stats = ref({
  total_questions: 0,
  correct_count: 0,
  accuracy: 0,
  subject_stats: {}
})
const paths = ref([])
const evaluating = ref(false)
const evaluationWeak = ref([])
const analyticsLoading = ref(false)
const diagnosisLoading = ref(false)
const dimension = ref('subject')
const rangeKey = ref('7d')
const diagnosis = ref(null)
const diagnosisCreatedAt = ref(null)
const rangeOptions = [
  { value: '7d', label: '近 7 天' },
  { value: '30d', label: '近 30 天' },
  { value: 'all', label: '全部时间' }
]
const analytics = ref({ summary: { total_practiced: 0, accuracy: 0, average_duration_seconds: 0 }, trend: [], rows: [], weak_points: [], data_limited: true })

const chartLabels = computed(() => {
  const trend = analytics.value.trend || []
  if (trend.length <= 7) return trend.map(item => ({ ...item, label: String(item.date || '').slice(5) }))
  return [trend[0], trend[Math.floor(trend.length / 2)], trend[trend.length - 1]]
    .map(item => ({ ...item, label: String(item.date || '').slice(5) }))
})
const practicePoints = computed(() => makePoints(analytics.value.trend, item => item.total_practiced))
const accuracyPoints = computed(() => makePoints(analytics.value.trend, item => item.accuracy, 100))

function makePoints(items, valueOf, fixedMax = null) {
  if (!items?.length) return ''
  const max = fixedMax || Math.max(...items.map(item => Number(valueOf(item) || 0)), 1)
  const denominator = Math.max(items.length - 1, 1)
  return items.map((item, index) => {
    const x = (index / denominator) * 100
    const y = 48 - (Number(valueOf(item) || 0) / max) * 43
    return `${x},${y}`
  }).join(' ')
}

const primarySubject = computed(() => {
  const pathSubject = paths.value[0]?.subject
  if (pathSubject && pathSubject !== 'general') return pathSubject
  const subjects = Object.keys(stats.value.subject_stats || {})
  return subjects[0] || ''
})

const weakPoints = computed(() => {
  const pool = new Set(evaluationWeak.value.filter(Boolean))
  for (const point of analytics.value.weak_points || []) {
    if (point?.topic) pool.add(point.topic)
  }
  Object.values(stats.value.subject_stats || {}).forEach((item) => {
    for (const point of normalizeWeakPoints(item?.weak_points)) {
      pool.add(point)
    }
  })
  return [...pool].slice(0, 8)
})

const summaryMetrics = computed(() => [
  { label: '累计', value: stats.value.total_questions || 0, unit: '题' },
  { label: '正确率', value: Number(stats.value.accuracy || 0).toFixed(0), unit: '%' },
  { label: '正确', value: stats.value.correct_count || 0, unit: '' },
  {
    label: '科目',
    value: Object.keys(stats.value.subject_stats || {}).length,
    unit: ''
  }
])

onMounted(async () => {
  try {
    const [statsData, pathData] = await Promise.all([
      api.getPracticeStatistics(user.value.id),
      api.getPaths(user.value.id).catch(() => ({ paths: [] }))
    ])
    stats.value = statsData
    paths.value = pathData.paths || []

    try {
      const evals = await api.getEvaluations(user.value.id, { limit: 1 })
      const latest = (evals.evaluations || [])[0]
      if (latest?.weaknesses_to_address) {
        evaluationWeak.value = normalizeWeakPoints(latest.weaknesses_to_address)
      }
    } catch {}
    await reloadAnalyticsScope()
  } catch (error) {
    console.error(error)
  }
})

function goPractice() {
  router.push(
    buildPracticeRoute({
      source: 'analytics',
      subject: primarySubject.value,
      tab: 'bank'
    })
  )
}

function goWeakPractice(point) {
  const target = point && typeof point === 'object' ? point : {}
  const topic = typeof point === 'string' ? point : target.topic || weakPoints.value[0] || ''
  router.push(
    buildPracticeRoute({
      source: 'analytics',
      subject: target.subject || primarySubject.value,
      topic,
      mode: 'weak',
      bankScope: target.question_bank_id ? 'custom' : '',
      bankId: target.question_bank_id ? String(target.question_bank_id) : '',
      tab: 'bank'
    })
  )
}

async function loadAnalytics() {
  if (!user.value.id) return
  analyticsLoading.value = true
  try {
    analytics.value = await api.getLearningAnalytics(user.value.id, { dimension: dimension.value, range_key: rangeKey.value })
  } catch (error) {
    ElMessage.warning(error?.response?.data?.detail || '学习数据加载失败')
  } finally { analyticsLoading.value = false }
}

async function loadDiagnosis() {
  if (!user.value.id) return
  try {
    const result = await api.getLearningDiagnosis(user.value.id, { dimension: dimension.value, range_key: rangeKey.value })
    diagnosis.value = result.diagnosis || null
    diagnosisCreatedAt.value = result.created_at || null
  } catch {
    diagnosis.value = null
    diagnosisCreatedAt.value = null
  }
}

async function reloadAnalyticsScope() { await Promise.all([loadAnalytics(), loadDiagnosis()]) }
async function changeDimension(value) { if (dimension.value !== value) { dimension.value = value; await reloadAnalyticsScope() } }
async function changeRange(value) { if (rangeKey.value !== value) { rangeKey.value = value; await reloadAnalyticsScope() } }
async function generateDiagnosis() {
  if (!user.value.id) return
  diagnosisLoading.value = true
  try {
    const result = await api.generateLearningDiagnosis(user.value.id, { dimension: dimension.value, range_key: rangeKey.value })
    diagnosis.value = result.diagnosis || null
    diagnosisCreatedAt.value = result.created_at || null
    analytics.value = result.snapshot || analytics.value
    ElMessage.success(result.message || '学情诊断已生成')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '学情诊断生成失败，请稍后重试')
  } finally { diagnosisLoading.value = false }
}
function runDiagnosisAction(item) {
  if (item.action === 'practice') return goWeakPractice(item)
  const ids = [...new Set(item.review_question_ids || [])]
  if (!ids.length) { ElMessage.warning('当前建议没有可加入的真实错题'); return }
  Promise.all(ids.map(id => api.createReviewTask({ user_id: user.value.id, source_type: 'question', source_id: String(id) })))
    .then(() => ElMessage.success(`已加入 ${ids.length} 个复盘任务`))
    .catch(() => ElMessage.warning('加入复盘失败，请稍后再试'))
}
function formatDate(value) { return value ? new Date(value).toLocaleString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '' }

async function runEvaluate() {
  if (!primarySubject.value) {
    ElMessage.warning('暂无科目数据，先去练习几题吧')
    return
  }
  evaluating.value = true
  try {
    let profileData = null
    try {
      const p = await api.getProfile(user.value.id)
      if (p.exists) profileData = p.profile
    } catch {}
    const result = await api.evaluateLearning({
      user_id: user.value.id,
      subject: primarySubject.value,
      profile: profileData
    })
    evaluationWeak.value = normalizeWeakPoints(
      result?.weaknesses_to_address || result?.next_focus_recommendations || []
    )
    ElMessage.success('评估已更新')
  } catch (error) {
    console.error(error)
    ElMessage.error('评估失败')
  } finally {
    evaluating.value = false
  }
}

function normalizeWeakPoints(value) {
  if (!value) return []
  if (Array.isArray(value)) return value.map(String).filter(Boolean)
  if (typeof value === 'string') {
    try {
      const parsed = JSON.parse(value)
      if (Array.isArray(parsed)) return parsed.map(String).filter(Boolean)
    } catch {}
    return value.split(/[,，;；\n]/).map((s) => s.trim()).filter(Boolean)
  }
  return []
}
</script>

<style scoped>
.head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.head h2,
.head h3 {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 650;
  color: var(--ink-strong);
}

.sub {
  margin: 4px 0 0;
  font-size: 0.8rem;
  color: var(--ink-faint);
}

.head-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.btn-primary,
.btn-secondary {
  border: 0;
  border-radius: 10px;
  min-height: 36px;
  padding: 0 14px;
  font-weight: 600;
  font-size: 0.85rem;
  cursor: pointer;
}

.btn-primary {
  background: linear-gradient(145deg, var(--brand-500), var(--brand-700));
  color: #fff;
}

.btn-secondary {
  background: var(--surface-raised);
  border: 1px solid var(--line-default);
  color: var(--ink-default);
}

.btn-primary:disabled,
.btn-secondary:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.weak-card {
  padding: 20px;
}

.weak-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.weak-tag {
  border: 1px solid rgba(196, 60, 60, 0.22);
  background: var(--danger-soft);
  color: var(--danger-500);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
}

.weak-tag:hover {
  filter: brightness(0.97);
}

.data-analysis-card { padding: 20px; }
.data-note { color: var(--ink-faint); font-size: .75rem; }
.analytics-filters { display:flex; justify-content:space-between; gap:10px; flex-wrap:wrap; padding:12px 0; border-top:1px solid var(--line-soft); border-bottom:1px solid var(--line-soft); }
.filter-group { display:flex; flex-wrap:wrap; gap:6px; }
.filter-group button { min-height:31px; padding:0 10px; border:1px solid var(--line-default); border-radius:9px; color:var(--ink-soft); background:var(--surface-raised); font:inherit; font-size:.78rem; cursor:pointer; }
.filter-group button.active { border-color:rgba(var(--brand-rgb),.4); color:var(--brand-700); background:var(--brand-soft); }
.analytics-summary-line { display:flex; flex-wrap:wrap; gap:16px; padding:13px 0; color:var(--ink-soft); font-size:.82rem; }
.analytics-summary-line strong { color:var(--ink-strong); }
.trend-section { display:grid; gap:9px; padding:12px 0 14px; border-top:1px solid var(--line-soft); }
.trend-heading { display:flex; justify-content:space-between; align-items:center; gap:10px; color:var(--ink-strong); font-size:.84rem; }
.trend-heading > div:first-child { display:grid; gap:3px; }.trend-heading span { color:var(--ink-faint); font-size:.74rem; font-weight:400; }
.trend-legend { display:flex; gap:10px; white-space:nowrap; }.trend-legend span { color:var(--ink-faint); }.trend-legend i { display:inline-block; width:7px; height:7px; margin-right:4px; border-radius:50%; }.practice-dot { background:#6f8db9; }.accuracy-dot { background:#d7a65c; }
.analytics-chart { position:relative; height:190px; padding:12px 14px 27px; overflow:hidden; border:1px solid var(--line-soft); border-radius:13px; background:repeating-linear-gradient(to bottom, transparent 0, transparent 45px, rgba(132,145,163,.16) 46px); }.analytics-chart svg { width:100%; height:100%; overflow:visible; }.analytics-chart polyline { fill:none; stroke-width:1.35; vector-effect:non-scaling-stroke; }.practice-line { stroke:#6f8db9; }.accuracy-line { stroke:#d7a65c; stroke-dasharray:4 3; }.chart-axis { position:absolute; left:14px; right:14px; bottom:7px; display:flex; justify-content:space-between; color:var(--ink-faint); font-size:.72rem; }
.analytics-rows { display:grid; gap:7px; }
.analytics-row { display:grid; grid-template-columns:minmax(0,1fr) auto auto; align-items:center; gap:10px; padding:10px 0; border-top:1px solid var(--line-soft); color:var(--ink-soft); font-size:.82rem; }
.analytics-row strong,.diagnosis-heading strong { display:block; color:var(--ink-strong); }
.analytics-row small { display:block; margin-top:3px; overflow:hidden; color:var(--ink-faint); text-overflow:ellipsis; white-space:nowrap; font-size:.72rem; }
.row-action { min-height:30px; padding:0 9px; border:1px solid rgba(var(--brand-rgb),.28); border-radius:8px; color:var(--brand-700); background:var(--surface-raised); font:inherit; font-size:.76rem; cursor:pointer; }
.row-action:hover { background:var(--brand-soft); }
.diagnosis-panel { margin-top:14px; padding:14px; border:1px solid var(--line-soft); border-radius:13px; background:var(--surface-muted); }
.diagnosis-heading { display:flex; justify-content:space-between; gap:10px; }
.diagnosis-heading span { color:var(--ink-faint); font-size:.72rem; }
.diagnosis-overview { margin:10px 0; color:var(--ink-soft); line-height:1.7; font-size:.84rem; }
.diagnosis-grid { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.diagnosis-grid article { padding:10px; border-radius:10px; background:var(--surface-strong); color:var(--ink-soft); font-size:.78rem; line-height:1.7; }
.diagnosis-grid ul { margin:6px 0 0; padding-left:17px; }
.diagnosis-grid small { color:var(--ink-faint); }
.diagnosis-actions { display:flex; flex-wrap:wrap; gap:7px; margin-top:11px; }

@media (max-width: 640px) {
  .analytics-filters { flex-direction:column; }
  .analytics-row { grid-template-columns:minmax(0,1fr) auto; }
  .analytics-row > span { display:none; }
  .diagnosis-grid { grid-template-columns:1fr; }
}
</style>
