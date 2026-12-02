<template>
  <div class="page-stack progress-page" :class="{ embedded }">
    <el-card v-loading="loading" class="progress-shell">
      <div class="section-title">
        <div>
          <h2>各科目学习进度</h2>
          <p v-if="!embedded">正确率、练习量和薄弱知识点集中展示</p>
        </div>
        <el-button v-if="!embedded" type="primary" @click="$router.push('/practice-center')">
          <el-icon><VideoPlay /></el-icon>
          开始练习
        </el-button>
      </div>

      <div v-if="progresses.length > 0" class="progress-grid">
        <article v-for="progress in progresses" :key="progress.id" class="progress-card">
          <div class="progress-head">
            <h3>{{ progress.subject }}</h3>
            <strong>{{ formatProgressPercent(progress.accuracy_rate) }}</strong>
          </div>

          <el-progress
            :percentage="normalizePercent(progress.accuracy_rate)"
            :color="getProgressColor(normalizePercent(progress.accuracy_rate))"
            :stroke-width="8"
          />

          <div class="progress-stats">
            <div>
              <span>总题数</span>
              <strong>{{ progress.total_questions }}</strong>
            </div>
            <div>
              <span>正确数</span>
              <strong>{{ progress.correct_count }}</strong>
            </div>
          </div>

          <div v-if="progress.weak_points" class="weak-points">
            <span>薄弱知识点</span>
            <div>
              <el-tag
                v-for="(point, index) in parseWeakPoints(progress.weak_points)"
                :key="index"
                type="danger"
                effect="plain"
                size="small"
              >
                {{ point }}
              </el-tag>
            </div>
          </div>
        </article>
      </div>

      <el-empty v-else description="暂无学习数据，快去练习吧" />
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api'

defineProps({
  embedded: { type: Boolean, default: false }
})

const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const loading = ref(false)
const progresses = ref([])

onMounted(async () => {
  await loadProgress()
})

const loadProgress = async () => {
  loading.value = true
  try {
    progresses.value = await api.getLearningProgress(user.value.id)
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

const normalizePercent = (value) => Number((Number(value || 0) * 100).toFixed(1))

const formatProgressPercent = (value) => `${normalizePercent(value).toFixed(1)}%`

const getProgressColor = (percentage) => {
  if (percentage >= 80) return 'var(--brand-600)'
  if (percentage >= 60) return 'var(--brand-500)'
  return 'var(--warning-500)'
}

const parseWeakPoints = (points) => {
  try {
    const parsed = JSON.parse(points)
    return parsed.slice(0, 4)
  } catch {
    return []
  }
}
</script>

<style scoped>
.progress-shell :deep(.el-card__body) {
  display: grid;
  gap: 16px;
}

.section-title p {
  color: var(--color-text-soft);
}

.progress-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.progress-card {
  display: grid;
  gap: 12px;
  padding: 16px;
  background: var(--surface-base);
  border: 1px solid var(--line-default);
  border-radius: 18px;
}

.progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.progress-head h3 {
  margin: 0;
  font-size: 1rem;
  letter-spacing: -0.02em;
}

.progress-head strong {
  color: var(--brand-700);
  font-size: 1.25rem;
}

.progress-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.progress-stats div {
  padding: 10px 12px;
  background: var(--surface-base);
  border: 1px solid var(--line-default);
  border-radius: 14px;
}

.progress-stats span,
.weak-points > span {
  display: block;
  margin-bottom: 4px;
  color: var(--color-text-soft);
  font-size: 12px;
}

.progress-stats strong {
  font-size: 1.05rem;
}

.weak-points div {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

@media (max-width: 760px) {
  .progress-grid {
    grid-template-columns: 1fr;
  }
}
</style>
