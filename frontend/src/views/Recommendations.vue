<template>
  <div class="page-stack recommendation-page">
    <section class="hero-grid recommendation-layout">
      <el-card class="recommend-main-card">
        <div class="section-title">
          <div>
            <h2>AI 学习推荐</h2>
            <p>优先根据你的做题进度给出复习建议；如果还没开始练习，也会先给你一条起步路线。</p>
          </div>
        </div>

        <div class="recommend-toolbar">
          <el-select v-model="selectedSubject" placeholder="请选择科目" size="large" class="recommend-subject">
            <el-option
              v-for="subject in subjects"
              :key="subject"
              :label="subject"
              :value="subject"
            />
          </el-select>

          <el-button
            type="primary"
            size="large"
            class="recommend-primary-action"
            @click="getRecommendations"
            :loading="loading"
            :disabled="!selectedSubject"
          >
            <el-icon><MagicStick /></el-icon>
            生成推荐
          </el-button>
        </div>

        <div class="stats-strip recommendation-stats">
          <div class="stat-box">
            <span>总练习</span>
            <strong>{{ stats.total_questions || 0 }}</strong>
          </div>
          <div class="stat-box">
            <span>总正确率</span>
            <strong>{{ formatPercent(stats.accuracy || 0) }}</strong>
          </div>
          <div class="stat-box">
            <span>当前科目状态</span>
            <strong>{{ currentSubjectSummary }}</strong>
          </div>
        </div>

        <div v-if="recommendations" class="recommend-result">
          <div class="recommend-badge-row">
            <el-tag :type="recommendationMode === 'progress_based' ? 'success' : 'warning'" effect="plain" size="large">
              {{ recommendationMode === 'progress_based' ? '基于做题进度' : '起步路线推荐' }}
            </el-tag>
            <el-tag v-if="selectedSubject" effect="plain">{{ selectedSubject }}</el-tag>
          </div>

          <div class="ai-panel">
            <div class="ai-panel-head">
              <el-icon><MagicStick /></el-icon>
              <strong>AI 个性化建议</strong>
            </div>
            <div class="text-block">{{ recommendations }}</div>
          </div>

          <div class="route-grid">
            <article class="route-card">
              <h3>推荐路线</h3>
              <ol>
                <li v-for="(step, index) in routeSteps" :key="index">{{ step }}</li>
              </ol>
            </article>

            <article class="route-card">
              <h3>优先知识点</h3>
              <div class="tag-wrap">
                <el-tag
                  v-for="(topic, index) in routeTopics"
                  :key="index"
                  effect="plain"
                  type="primary"
                >
                  {{ topic }}
                </el-tag>
              </div>
            </article>

            <article class="route-card">
              <h3>配套动作</h3>
              <ul>
                <li v-for="(item, index) in resourceSuggestions" :key="index">{{ item }}</li>
              </ul>
            </article>
          </div>

          <div v-if="weakPoints.length > 0" class="weak-card">
            <div class="section-title">
              <div>
                <h3>需要加强的知识点</h3>
                <p>这些内容来自你的错题记录，建议优先复盘。</p>
              </div>
            </div>
            <div class="weak-points-list">
              <el-tag
                v-for="(point, index) in weakPoints"
                :key="index"
                type="danger"
                effect="plain"
                size="large"
              >
                {{ point }}
              </el-tag>
            </div>
          </div>

          <div class="action-row">
            <el-button type="primary" size="large" @click="practiceWeakPoints">
              去做推荐题目
            </el-button>
            <el-button plain size="large" @click="generateLearningPathFromRecommendation" :loading="pathGenerating">
              生成学习路径
            </el-button>
            <el-button text size="large" @click="generateResourceFromRecommendation" :loading="resourceGenerating">
              生成配套资源
            </el-button>
          </div>
        </div>

        <el-empty v-else-if="!loading" description="选择科目后即可生成推荐；没有做题数据时也会给你起步路线" />
      </el-card>

      <aside class="tips-column recommendation-side-column">
        <article class="tip-card">
          <el-icon><TrendCharts /></el-icon>
          <div>
            <h3>进度优先</h3>
            <p>做过题的科目会优先根据正确率和错题标题给出推荐。</p>
          </div>
        </article>
        <article class="tip-card">
          <el-icon><Guide /></el-icon>
          <div>
            <h3>无数据也能开始</h3>
            <p>还没练习时，系统会自动给你一条适合入门的推荐路线。</p>
          </div>
        </article>
        <article class="tip-card">
          <el-icon><ChatDotRound /></el-icon>
          <div>
            <h3>建议联动使用</h3>
            <p>推荐结果可以直接衔接学习路径、资源中心和 AI 辅导。</p>
          </div>
        </article>
      </aside>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'

const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const loading = ref(false)
const subjects = ref([])
const selectedSubject = ref('')
const recommendations = ref('')
const weakPoints = ref([])
const routeTopics = ref([])
const routeSteps = ref([])
const resourceSuggestions = ref([])
const recommendationMode = ref('starter_route')
const stats = ref({ total_questions: 0, accuracy: 0, subject_stats: {} })
const pathGenerating = ref(false)
const resourceGenerating = ref(false)

const currentSubjectStats = computed(() => {
  return stats.value.subject_stats?.[selectedSubject.value] || null
})

const currentSubjectSummary = computed(() => {
  if (!selectedSubject.value) return '等待选择'
  if (!currentSubjectStats.value || !currentSubjectStats.value.total) return '暂无练习'
  return `${currentSubjectStats.value.total}题 / ${formatPercent(currentSubjectStats.value.accuracy || 0)}`
})

onMounted(async () => {
  await Promise.all([loadSubjects(), loadStats()])
})

const loadSubjects = async () => {
  try {
    const data = await api.getSubjects()
    subjects.value = data.subjects
    if (!selectedSubject.value && subjects.value.length > 0) {
      selectedSubject.value = subjects.value[0]
    }
  } catch (error) {
    console.error(error)
  }
}

const loadStats = async () => {
  try {
    stats.value = await api.getPracticeStatistics(user.value.id)
  } catch (error) {
    console.error(error)
  }
}

const getRecommendations = async () => {
  if (!selectedSubject.value) {
    ElMessage.warning('请先选择科目')
    return
  }

  loading.value = true
  try {
    const data = await api.getRecommendations(user.value.id, selectedSubject.value)
    recommendations.value = data.recommendations || ''
    weakPoints.value = data.weak_points || []
    routeTopics.value = data.route_topics || []
    routeSteps.value = data.route_steps || []
    resourceSuggestions.value = data.resource_suggestions || []
    recommendationMode.value = data.mode || 'starter_route'
    await loadStats()
    ElMessage.success(data.has_progress ? '已根据你的做题进度生成推荐' : '已生成起步路线推荐')
  } catch (error) {
    console.error(error)
    ElMessage.error('获取推荐失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

const practiceWeakPoints = async () => {
  try {
    const params = { subject: selectedSubject.value, limit: 1 }
    const data = await api.getQuestions(params)
    if (data.length > 0) {
      router.push({
        path: `/practice/${data[0].id}`,
        query: {
          return_to: 'bank',
          subject: selectedSubject.value,
          topic: weakPoints.value[0] || routeTopics.value[0] || '',
          mode: 'weak'
        }
      })
    } else {
      ElMessage.warning('暂无相关题目')
    }
  } catch (error) {
    console.error(error)
  }
}

const buildRecommendationContext = () => {
  const routeSummary = routeSteps.value.length ? `推荐路线：${routeSteps.value.join(' -> ')}` : ''
  const topicSummary = routeTopics.value.length ? `优先知识点：${routeTopics.value.join('、')}` : ''
  const weakSummary = weakPoints.value.length ? `薄弱点：${weakPoints.value.join('、')}` : ''
  return [recommendations.value, routeSummary, topicSummary, weakSummary].filter(Boolean).join('\n')
}

const generateLearningPathFromRecommendation = async () => {
  if (!selectedSubject.value || !recommendations.value) {
    ElMessage.warning('请先生成推荐')
    return
  }

  let profileData = null
  try {
    const profileRes = await api.getProfile(user.value.id)
    if (profileRes.exists) profileData = profileRes.profile
  } catch (error) {
    console.error(error)
  }

  pathGenerating.value = true
  try {
    await api.planPath({
      user_id: user.value.id,
      subject: selectedSubject.value,
      profile: profileData,
      progress_data: stats.value,
      recommendation_context: buildRecommendationContext()
    })
    ElMessage.success('已根据当前推荐生成学习路径')
    router.push({
      path: '/learning-plan',
      query: {
        subject: selectedSubject.value,
        source: 'recommendation',
        view: 'path',
        topic: routeTopics.value[0] || '',
      }
    })
  } catch (error) {
    console.error(error)
    ElMessage.error('生成学习路径失败')
  } finally {
    pathGenerating.value = false
  }
}

const generateResourceFromRecommendation = async () => {
  if (!selectedSubject.value || !recommendations.value) {
    ElMessage.warning('请先生成推荐')
    return
  }

  let profileData = null
  try {
    const profileRes = await api.getProfile(user.value.id)
    if (profileRes.exists) profileData = profileRes.profile
  } catch (error) {
    console.error(error)
  }

  resourceGenerating.value = true
  const topic = weakPoints.value[0] || routeTopics.value[0] || selectedSubject.value
  try {
    await api.generateResource({
      resource_type: 'lecture_doc',
      topic,
      user_id: user.value.id,
      profile: profileData,
      difficulty: currentSubjectStats.value?.accuracy >= 80 ? 'hard' : currentSubjectStats.value?.accuracy >= 60 ? 'medium' : 'easy',
      subject: selectedSubject.value,
      context: buildRecommendationContext()
    })
    ElMessage.success('已生成与推荐联动的配套资源')
    router.push({
      path: '/resources',
      query: {
        subject: selectedSubject.value,
        topic,
        source: 'recommendation',
        type: 'lecture_doc'
      }
    })
  } catch (error) {
    console.error(error)
    ElMessage.error('生成资源失败')
  } finally {
    resourceGenerating.value = false
  }
}

const formatPercent = (value) => `${Number(value || 0).toFixed(1)}%`
</script>

<style scoped>
.hero-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(248px, 0.62fr);
  gap: 14px;
}

.recommend-main-card :deep(.el-card__body) {
  display: grid;
  gap: 14px;
}

.recommend-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
}

.recommend-subject {
  width: 260px;
  max-width: 100%;
}

.recommend-primary-action {
  min-width: 122px;
}

.stats-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.stat-box {
  min-height: 84px;
  padding: 14px 15px;
  background: rgba(248, 250, 255, 0.82);
  border: 1px solid rgba(214, 221, 234, 0.62);
  border-radius: 18px;
}

.stat-box span {
  display: block;
  color: var(--color-muted);
  font-size: 12px;
}

.stat-box strong {
  display: block;
  margin-top: 6px;
  font-size: 22px;
}

.recommend-result {
  display: grid;
  gap: 14px;
  margin-top: 4px;
}

.recommend-badge-row,
.weak-points-list,
.tag-wrap,
.action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.ai-panel,
.weak-card,
.route-card,
.tip-card {
  padding: 16px;
  background: rgba(248, 250, 255, 0.82);
  border: 1px solid rgba(214, 221, 234, 0.62);
  border-radius: 20px;
}

.ai-panel-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  color: var(--color-primary);
  font-size: 15px;
}

.route-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.route-card h3,
.tip-card h3 {
  margin: 0 0 8px;
}

.route-card ol,
.route-card ul {
  margin: 0;
  padding-left: 20px;
  color: #374151;
  line-height: 1.8;
}

.tips-column {
  display: grid;
  gap: 10px;
  align-content: start;
}

.tip-card .el-icon {
  color: var(--color-primary);
  font-size: 22px;
  flex: 0 0 auto;
}

.tip-card p {
  margin: 0;
  color: var(--color-muted);
  line-height: 1.65;
}

.tip-card {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr);
  align-items: start;
  gap: 12px;
  min-height: 0;
}

@media (max-width: 1100px) {
  .hero-grid,
  .route-grid {
    grid-template-columns: 1fr;
  }

  .tips-column {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 760px) {
  .recommend-toolbar,
  .tips-column {
    flex-direction: column;
    grid-template-columns: 1fr;
  }

  .recommend-subject,
  .recommend-toolbar .el-button,
  .stats-strip {
    width: 100%;
    grid-template-columns: 1fr;
  }
}
</style>
