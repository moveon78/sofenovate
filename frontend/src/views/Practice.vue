<template>
  <div class="practice-page">
    <el-card v-if="question" v-loading="loading" class="practice-card">
      <div class="practice-head">
        <div class="question-meta">
          <el-tag :type="getDifficultyType(question.difficulty)" effect="plain">
            {{ getDifficultyText(question.difficulty) }}
          </el-tag>
          <el-tag type="info" effect="plain">{{ question.subject }}</el-tag>
          <el-tag type="warning" effect="plain">{{ getQuestionTypeText(question.question_type) }}</el-tag>
        </div>

        <div class="timer-chip">
          <el-icon><Timer /></el-icon>
          <span>{{ formatTime(timeSpent) }}</span>
        </div>
      </div>

      <section class="question-block">
        <MathText tag="h2" :text="question.title" block />
        <MathText tag="p" :text="question.content" block />
      </section>

      <div v-if="!submitted" class="answer-input">
        <QuestionRenderer v-model="answerData" :question="question" />
      </div>

      <div v-if="!submitted" class="submit-row">
        <el-button
          type="primary"
          size="large"
          @click="submitAnswer"
          :disabled="!hasAnswer"
          :loading="submitting"
        >
          提交答案
        </el-button>
        <el-button size="large" @click="returnToPracticeCenter">
          返回练习中心
        </el-button>
      </div>

      <section v-if="submitted" class="result-section">
        <div class="result-card" :class="{ correct: result.is_correct, wrong: !result.is_correct }">
          <el-icon><component :is="result.is_correct ? 'CircleCheckFilled' : 'CircleCloseFilled'" /></el-icon>
          <div>
            <h3>{{ result.is_correct ? '正确' : '错误' }}</h3>
            <p>用时 {{ formatTime(timeSpent) }}</p>
          </div>
        </div>

        <div class="answer-review">
          <div>
            <span>你的答案</span>
            <strong>{{ displayAnswer() }}</strong>
          </div>
          <div>
            <span>正确答案</span>
            <strong>{{ correctAnswer }}</strong>
          </div>
          <div v-if="explanation" class="review-explanation">
            <span>解析</span>
            <MathText tag="p" :text="explanation" block />
          </div>
        </div>

        <div v-if="aiAnalysis" class="ai-analysis">
          <div class="ai-analysis-head">
            <el-icon><MagicStick /></el-icon>
            <strong>AI 智能分析</strong>
          </div>
          <div class="text-block">{{ aiAnalysis }}</div>
        </div>

        <div v-if="submitted" class="followup-entry-card">
          <div>
            <strong>继续追问</strong>
          </div>
          <div class="followup-entry-actions">
            <el-button type="primary" class="followup-open-button" @click="followupVisible = true">打开追问</el-button>
            <el-button plain @click="openKnowledgeExploration">知识探索</el-button>
          </div>
        </div>

        <div class="next-strip">
          <span class="next-label">下一步</span>
          <div class="action-buttons">
            <el-button type="primary" size="large" @click="nextQuestion">
              <el-icon><DArrowRight /></el-icon>
              再来一题
            </el-button>
            <el-button size="large" @click="followupVisible = true">本题追问</el-button>
            <el-button size="large" @click="goStageResource">看相关讲解</el-button>
            <el-button size="large" @click="returnToPracticeCenter">返回练习中心</el-button>
            <el-button size="large" @click="$router.push('/home')">回今日任务</el-button>
          </div>
        </div>
      </section>
    </el-card>

    <QuestionFollowupDialog
      v-model="followupVisible"
      :user-id="user.id"
      scenario="practice_followup"
      :conversation-key="String(result?.id || '')"
      :question-id="question?.id"
      :record-id="result?.id || ''"
      :title="`${question?.subject || ''} · ${question?.title || '当前题目'} · 题后复盘`"
      :subject="question?.subject || ''"
      :context="followupContext"
      :root-content="followupContext"
      :intro-message="followupIntro"
      :segment-options="followupSegments"
      placeholder="例如：为什么这里应该选 B？你能再画一个遍历过程图给我吗？"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import QuestionFollowupDialog from '../components/QuestionFollowupDialog.vue'
import MathText from '../components/ui/MathText.vue'
import QuestionRenderer from '../components/questions/QuestionRenderer.vue'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))

const loading = ref(false)
const submitting = ref(false)
const question = ref(null)
const answerData = ref({})
const submitted = ref(false)
const result = ref(null)
const correctAnswer = ref('')
const explanation = ref('')
const aiAnalysis = ref('')
const followupVisible = ref(false)

const returnTarget = computed(() => {
  const requestedTab = typeof route.query.return_to === 'string' ? route.query.return_to : 'bank'
  const tab = ['bank', 'all', 'wrong', 'history'].includes(requestedTab) ? requestedTab : 'bank'
  const query = { tab }
  for (const key of ['subject', 'topic', 'mode', 'stage_name', 'bank_id', 'bank_scope']) {
    const value = route.query[key]
    if (typeof value === 'string' && value) query[key] = value
  }
  return { path: '/practice-center', query }
})

const normalizedQuestionType = computed(() => question.value?.question_type === 'essay' ? 'short_answer' : question.value?.question_type || 'single_choice')
const hasAnswer = computed(() => {
  if (normalizedQuestionType.value === 'multiple_choice') return Array.isArray(answerData.value.selected) && answerData.value.selected.length > 0
  if (normalizedQuestionType.value === 'true_false') return typeof answerData.value.value === 'boolean'
  if (normalizedQuestionType.value === 'fill_blank') return (answerData.value.blanks || []).some(item => String(item || '').trim())
  if (normalizedQuestionType.value === 'short_answer') return Boolean(String(answerData.value.text || '').trim())
  return Boolean(answerData.value.selected)
})

const followupSegments = computed(() => {
  const blocks = [aiAnalysis.value, explanation.value]
    .map(text => String(text || '').trim())
    .filter(Boolean)
    .flatMap(text => text.split(/\n{2,}/))
    .map(text => text.replace(/^#{1,6}\s*/gm, '').trim())
    .filter(text => text.length >= 12)
    .slice(0, 8)
  return blocks.map(text => ({
    label: text.length > 48 ? `${text.slice(0, 48)}...` : text,
    value: text
  }))
})

const followupIntro = computed(() => {
  const outcome = result.value?.is_correct
    ? '你这道题答对了，我们可以继续往“为什么这样想”再深挖一层。'
    : '这道题答错了没关系，我们就借这次机会把知识点真正吃透。'
  return `${outcome}\n\n你可以：\n- 勾选刚才讲解里还没看懂的部分\n- 直接问我为什么正确答案是 **${correctAnswer.value || '当前答案'}**\n- 让我换一个更直观的例子或图解继续讲`
})

const followupContext = computed(() => {
  return [
    `题目：${question.value?.title || ''}`,
    `题干：${question.value?.content || ''}`,
    `我的答案：${displayAnswer()}`,
    `正确答案：${correctAnswer.value || ''}`,
    `标准解析：${explanation.value || ''}`,
    `AI分析：${aiAnalysis.value || ''}`,
    `作答结果：${result.value?.is_correct ? '正确' : '错误'}`
  ].filter(Boolean).join('\n')
})

const timeSpent = ref(0)
let timer = null

onMounted(async () => {
  await loadQuestion()
  if (!submitted.value) startTimer()
})

onUnmounted(() => {
  stopTimer()
})

const loadQuestion = async () => {
  loading.value = true
  try {
    const questionId = route.params.id
    question.value = await api.getQuestion(questionId, user.value.id)
    answerData.value = emptyAnswer(question.value)
    submitted.value = false
    result.value = null
    aiAnalysis.value = ''
    correctAnswer.value = ''
    explanation.value = ''
    timeSpent.value = 0
    followupVisible.value = false
    const recordId = typeof route.query.record_id === 'string' ? route.query.record_id : ''
    if (recordId && user.value.id) {
      const savedRecord = await api.getPracticeRecord(recordId, user.value.id)
      if (Number(savedRecord.question_id) === Number(questionId)) {
        const fullQuestion = await api.getQuestionFull(questionId, user.value.id)
        answerData.value = savedRecord.answer_data || emptyAnswer(question.value)
        result.value = savedRecord
        correctAnswer.value = fullQuestion.correct_answer
        explanation.value = fullQuestion.explanation
        aiAnalysis.value = savedRecord.ai_analysis || ''
        timeSpent.value = Number(savedRecord.time_spent || 0)
        submitted.value = true
      }
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('加载题目失败')
  } finally {
    loading.value = false
  }
}

const startTimer = () => {
  stopTimer()
  timer = setInterval(() => {
    timeSpent.value++
  }, 1000)
}

const stopTimer = () => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

const formatTime = (seconds) => {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

const getDifficultyType = (difficulty) => {
  const types = { easy: 'success', medium: 'warning', hard: 'danger' }
  return types[difficulty] || 'info'
}

const getDifficultyText = (difficulty) => {
  const texts = { easy: '简单', medium: '中等', hard: '困难' }
  return texts[difficulty] || difficulty
}

const getQuestionTypeText = (type) => {
  const texts = {
    single_choice: '单选题',
    multiple_choice: '多选题',
    true_false: '判断题',
    fill_blank: '填空题',
    short_answer: '简答题',
    essay: '简答题'
  }
  return texts[type] || type
}

const submitAnswer = async () => {
  submitting.value = true
  stopTimer()

  try {
    const practiceData = {
      question_id: question.value.id,
      user_answer: displayAnswer(),
      answer_data: answerData.value,
      time_spent: timeSpent.value
    }

    result.value = await api.submitPractice(practiceData, user.value.id)

    const fullQuestion = await api.getQuestionFull(question.value.id, user.value.id)
    correctAnswer.value = fullQuestion.correct_answer
    explanation.value = fullQuestion.explanation
    aiAnalysis.value = result.value.ai_analysis

    submitted.value = true
    followupVisible.value = true

    if (result.value.is_correct) {
      ElMessage.success('回答正确！')
    } else {
      ElMessage.error('回答错误，请查看解析')
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('提交失败')
    startTimer()
  } finally {
    submitting.value = false
  }
}

function emptyAnswer(currentQuestion) {
  const type = currentQuestion?.question_type === 'essay' ? 'short_answer' : currentQuestion?.question_type
  if (type === 'multiple_choice') return { selected: [] }
  if (type === 'true_false') return { value: null }
  if (type === 'fill_blank') return { blanks: [] }
  if (type === 'short_answer') return { text: '' }
  return { selected: '' }
}

function displayAnswer() {
  if (normalizedQuestionType.value === 'multiple_choice') return (answerData.value.selected || []).join(', ')
  if (normalizedQuestionType.value === 'true_false') return answerData.value.value === true ? '正确' : answerData.value.value === false ? '错误' : ''
  if (normalizedQuestionType.value === 'fill_blank') return (answerData.value.blanks || []).join('；')
  if (normalizedQuestionType.value === 'short_answer') return answerData.value.text || ''
  return answerData.value.selected || ''
}

const nextQuestion = async () => {
  try {
    const params = {
      limit: 1,
      user_id: user.value.id,
      exclude_completed: true
    }
    if (typeof route.query.subject === 'string' && route.query.subject) params.subject = route.query.subject
    if (typeof route.query.topic === 'string' && route.query.topic) params.category = route.query.topic
    if (route.query.bank_scope === 'custom') {
      params.bank_scope = 'custom'
      if (route.query.bank_id) params.question_bank_id = Number(route.query.bank_id)
    }
    const data = await api.getQuestions(params)
    if (data.length > 0) {
      const nextQuery = { ...route.query }
      delete nextQuery.record_id
      await router.push({ path: `/practice/${data[0].id}`, query: nextQuery })
      await loadQuestion()
      startTimer()
    } else {
      ElMessage.success('当前范围的题目已完成，可在“全部题目”中回看')
    }
  } catch (error) {
    console.error(error)
  }
}

function returnToPracticeCenter() {
  router.push(returnTarget.value)
}

function goStageResource() {
  router.push({
    path: '/resources',
    query: {
      source: 'practice',
      subject: question.value?.subject || '',
      topic: question.value?.title || question.value?.category || '',
      type: 'lecture_doc',
      auto_generate: '1'
    }
  })
}

function openKnowledgeExploration() {
  if (!question.value?.id) return
  router.push({
    path: `/knowledge-exploration/${question.value.id}`,
    query: { ...route.query, record_id: String(result.value?.id || ''), return_to: 'practice' }
  })
}
</script>

<style scoped>
.practice-page {
  max-width: 920px;
  margin: 0 auto;
}

.practice-card :deep(.el-card__body) {
  padding: 24px;
}

.practice-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
}

.question-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.timer-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 36px;
  padding: 0 12px;
  color: var(--color-primary);
  background: var(--color-primary-soft);
  border-radius: var(--radius);
  font-weight: 700;
}

.question-block {
  padding: 18px;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.question-block h2 {
  margin: 0 0 14px;
  font-size: 24px;
}

.question-block p {
  margin: 0;
  color: #374151;
  font-size: 17px;
  line-height: 1.9;
}

.options {
  margin: 22px 0;
}

.options :deep(.el-radio-group) {
  display: grid;
  width: 100%;
  gap: 12px;
}

.option-card {
  width: 100%;
  height: auto;
  min-height: 48px;
  margin: 0;
  padding: 12px 14px;
  white-space: normal;
  background: var(--surface-strong);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.option-card:hover {
  border-color: var(--color-primary);
}

.answer-input {
  margin: 22px 0;
}

.submit-row,
.next-strip {
  margin-top: 8px;
  padding: 16px;
  border-radius: 14px;
  border: 1px solid var(--line-soft);
  background: rgba(var(--brand-rgb), 0.06);
}

.next-label {
  display: block;
  margin-bottom: 10px;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--ink-faint);
}

.action-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 0;
}

.result-section {
  display: grid;
  gap: 18px;
  margin-top: 24px;
}

.result-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border-radius: var(--radius);
}

.result-card .el-icon {
  font-size: 34px;
}

.result-card h3 {
  margin: 0 0 6px;
}

.result-card p {
  margin: 0;
}

.result-card.correct {
  color: #166534;
  background: #f0fdf4;
}

.result-card.wrong {
  color: #991b1b;
  background: #fef2f2;
}

.answer-review {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.answer-review > div,
.ai-analysis {
  padding: 16px;
  background: var(--surface-strong);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.answer-review span {
  display: block;
  margin-bottom: 6px;
  color: var(--color-muted);
  font-size: 13px;
}

.review-explanation {
  grid-column: 1 / -1;
}

.review-explanation p {
  margin: 0;
  line-height: 1.8;
}

.ai-analysis-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  color: var(--color-primary);
}

.followup-entry-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 16px;
  background: var(--surface-raised);
  border: 1px solid #fde68a;
  border-radius: var(--radius);
}

.followup-entry-card p {
  margin: 6px 0 0;
  color: #7c5c00;
  line-height: 1.7;
}

.followup-entry-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 10px;
}

.followup-open-button {
  min-width: 104px;
  font-weight: 700;
  color: #fff !important;
  background: #536dfe !important;
  border-color: #536dfe !important;
  box-shadow: 0 5px 12px rgba(83, 109, 254, 0.24);
}

.followup-open-button:hover,
.followup-open-button:focus-visible {
  color: #fff !important;
  background: #4159df !important;
  border-color: #4159df !important;
}

@media (max-width: 760px) {
  .practice-card :deep(.el-card__body) {
    padding: 16px;
  }

  .practice-head,
  .answer-review {
    grid-template-columns: 1fr;
    align-items: stretch;
    flex-direction: column;
  }

  .submit-row .el-button,
  .action-buttons .el-button {
    width: 100%;
  }

  .followup-entry-card {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
