<template>
  <main class="review-session" v-loading="loading">
    <nav class="review-nav"><el-button text size="small" @click="exitReview">返回练习中心</el-button><span>{{ task?.subject || '智能复盘' }}</span></nav>
    <section v-if="task" class="review-card">
      <div class="review-source">{{ sourceLabel }}</div><h1>{{ task.title }}</h1><p class="review-prompt">{{ task.source_content }}</p>
      <template v-if="!checked"><QuestionRenderer v-model="answerData" :question="reviewQuestion" /><div class="review-actions"><el-button type="primary" :disabled="!hasAnswer" @click="checkAnswer">提交答案</el-button></div></template>
      <template v-else><section class="solution" :class="{ wrong: result?.is_correct === false }"><strong>{{ result?.is_correct === false ? '这次没有答对' : '答案与解析' }}</strong><p v-if="result?.correct_answer">{{ isSubjectiveQuestion ? '参考要点' : '正确答案' }}：{{ result.correct_answer }}</p><p>{{ result?.explanation || '请根据自己的回忆判断掌握程度。' }}</p></section><p v-if="result?.is_correct === false" class="wrong-note">实际答错会按“忘记了”重新安排复盘。</p><div class="rating-row"><el-button v-for="item in ratings" :key="item.key" :type="item.key === 'mastered' ? 'primary' : 'default'" @click="finishReview(item.key)">{{ item.label }}</el-button></div></template>
    </section>
  </main>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import QuestionRenderer from '../components/questions/QuestionRenderer.vue'
const route = useRoute(); const router = useRouter(); const user = ref(JSON.parse(localStorage.getItem('user') || '{}')); const task = ref(null); const answerData = ref({}); const checked = ref(false); const result = ref(null); const loading = ref(false); const startedAt = ref(Date.now())
const ratings = [{ key: 'forgot', label: '忘记了' }, { key: 'difficult', label: '困难' }, { key: 'mastered', label: '掌握' }, { key: 'easy', label: '简单' }]
const reviewQuestion = computed(() => ({ ...task.value, question_type: task.value?.question_type || (task.value?.options ? 'single_choice' : 'short_answer') }))
const normalizedType = computed(() => reviewQuestion.value.question_type === 'essay' ? 'short_answer' : reviewQuestion.value.question_type)
const isSubjectiveQuestion = computed(() => normalizedType.value === 'short_answer')
const sourceLabel = computed(() => ({ question: '题目复盘', knowledge_detail: '知识详解复盘', knowledge_card: '知识卡片复盘', resource: '学习资源复盘' }[task.value?.source_type] || '复盘'))
const hasAnswer = computed(() => { if (normalizedType.value === 'multiple_choice') return (answerData.value.selected || []).length > 0; if (normalizedType.value === 'true_false') return typeof answerData.value.value === 'boolean'; if (normalizedType.value === 'fill_blank') return (answerData.value.blanks || []).some(x => String(x || '').trim()); if (isSubjectiveQuestion.value) return Boolean(String(answerData.value.text || '').trim()); return Boolean(answerData.value.selected) })
onMounted(loadTask)
async function loadTask() { if (!user.value.id) return exitReview(); loading.value = true; try { const data = await api.getReviewTask(route.params.taskId, user.value.id); task.value = data.task; answerData.value = emptyAnswer(data.task); startedAt.value = Date.now() } catch { exitReview() } finally { loading.value = false } }
async function checkAnswer() { if (!hasAnswer.value || !task.value) return; loading.value = true; try { result.value = await api.checkReviewAnswer(task.value.id, { user_id: user.value.id, answer_data: answerData.value, user_answer: displayAnswer() }); checked.value = true } finally { loading.value = false } }
async function finishReview(rating) { if (!task.value) return; loading.value = true; try { await api.submitReview(task.value.id, { user_id: user.value.id, answer_data: answerData.value, user_answer: displayAnswer(), rating, time_spent: Math.max(0, Math.round((Date.now() - startedAt.value) / 1000)) }); const data = await api.getReviewTasks(user.value.id, 'today'); const next = (data.tasks || []).find(item => item.id !== task.value.id); if (next) router.replace(`/review-session/${next.id}`); else { ElMessage.success('本轮复盘已完成'); exitReview() } } finally { loading.value = false } }
function emptyAnswer(item) { const type = item?.question_type; if (type === 'multiple_choice') return { selected: [] }; if (type === 'true_false') return { value: null }; if (type === 'fill_blank') return { blanks: [] }; if (type === 'short_answer') return { text: '' }; return { selected: '' } }
function displayAnswer() { if (normalizedType.value === 'multiple_choice') return (answerData.value.selected || []).join(', '); if (normalizedType.value === 'true_false') return answerData.value.value ? '正确' : '错误'; if (normalizedType.value === 'fill_blank') return (answerData.value.blanks || []).join('；'); if (isSubjectiveQuestion.value) return answerData.value.text || ''; return answerData.value.selected || '' }
function exitReview() { router.replace({ path: '/practice-center', query: { tab: 'history' } }) }
</script>
<style scoped>
.review-session{min-height:100vh;padding:14px 18px;background:var(--page-bg,#f6f3ee)}.review-nav{display:flex;align-items:center;gap:10px;max-width:820px;margin:0 auto 14px;color:var(--ink-soft);font-size:.84rem;font-weight:650}.review-card{max-width:820px;margin:0 auto;padding:28px;border:1px solid var(--line-soft);border-radius:22px;background:var(--surface-base)}.review-source{color:var(--brand-700);font-size:.8rem;font-weight:700}.review-card h1{margin:8px 0 16px;color:var(--ink-strong);font-size:1.35rem}.review-prompt{margin:0 0 22px;white-space:pre-wrap;line-height:1.85;color:var(--ink-soft)}.review-actions{display:flex;justify-content:flex-end;margin-top:16px}.solution{margin-top:16px;padding:15px;border:1px solid var(--line-soft);border-radius:14px;background:#fffdf9;line-height:1.75}.solution.wrong{border-color:#f3c7c7}.solution p{margin:7px 0 0}.wrong-note{color:#ba5e5e;font-size:.82rem}.rating-row{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px;margin-top:18px}
</style>
