<template>
  <div class="wrong-questions">
    <div class="wrong-filter-row">
      <el-select v-model="filters.subject" clearable placeholder="科目"><el-option v-for="value in filterValues.subjects" :key="value" :label="value" :value="value" /></el-select>
      <el-select v-model="filters.question_bank_path" clearable placeholder="题库路径"><el-option v-for="value in filterValues.paths" :key="value" :label="value" :value="value" /></el-select>
      <el-select v-model="filters.knowledge_point" clearable placeholder="知识点"><el-option v-for="value in filterValues.points" :key="value" :label="value" :value="value" /></el-select>
      <el-select v-model="filters.question_type" clearable placeholder="题型"><el-option v-for="value in filterValues.types" :key="value" :label="typeLabel(value)" :value="value" /></el-select>
      <el-select v-model="filters.mastery_status" clearable placeholder="掌握状态"><el-option label="待巩固" value="pending_consolidation" /><el-option label="需强化" value="needs_reinforcement" /><el-option label="已掌握" value="mastered" /></el-select>
      <el-button plain @click="load">筛选</el-button>
      <el-button text @click="resetFilters">重置</el-button>
    </div>
    <div v-if="filterCatalog.length" class="wrong-summary" aria-label="错题分类概览">
      <button type="button" :class="{ active: !filters.mastery_status }" @click="setStatusFilter('')">全部 {{ filterCatalog.length }}</button>
      <button v-for="item in statusSummary" :key="item.value" type="button" :class="{ active: filters.mastery_status === item.value }" @click="setStatusFilter(item.value)">{{ item.label }} {{ item.count }}</button>
    </div>
    <el-empty v-if="!items.length" description="暂无符合条件的错题，继续练习会自动归档。" />
    <article v-for="item in items" :key="item.id" class="wrong-card">
      <div class="card-meta"><el-tag size="small" effect="plain">{{ typeLabel(item.question_type) }}</el-tag><span>{{ item.subject }} · {{ item.question_bank_path }}</span></div>
      <h3>{{ item.title }}</h3>
      <p>知识点：{{ item.knowledge_point }} · 错误 {{ item.error_count }} 次 · {{ statusLabel(item.mastery_status) }}</p>
      <p class="reason">{{ item.latest_error_reason }}</p>
      <div class="wrong-actions"><el-button size="small" type="primary" @click="practice(item)">重新练习</el-button><el-button size="small" @click="showExplanation(item)">查看解析</el-button><el-button size="small" @click="analyze(item)">AI 分析错误原因</el-button><el-button size="small" @click="joinReview(item)">加入复盘</el-button><el-button size="small" type="danger" plain @click="remove(item)">移出错题库</el-button></div>
    </article>
  </div>
</template>
<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
const router = useRouter(); const user = ref(JSON.parse(localStorage.getItem('user') || '{}')); const items = ref([]); const filterCatalog = ref([])
const filters = reactive({ subject: '', question_bank_path: '', knowledge_point: '', question_type: '', mastery_status: '' })
const filterValues = computed(() => ({ subjects: [...new Set(filterCatalog.value.map(x => x.subject).filter(Boolean))], paths: [...new Set(filterCatalog.value.map(x => x.question_bank_path).filter(Boolean))], points: [...new Set(filterCatalog.value.map(x => x.knowledge_point).filter(Boolean))], types: [...new Set(filterCatalog.value.map(x => x.question_type).filter(Boolean))] }))
const statusSummary = computed(() => ['needs_reinforcement', 'pending_consolidation', 'mastered'].map(value => ({ value, label: statusLabel(value), count: filterCatalog.value.filter(item => item.mastery_status === value).length })).filter(item => item.count))
onMounted(load)
async function load () { try { const data = await api.getWrongQuestions(user.value.id, filters); items.value = data.items || []; if (!filterCatalog.value.length) filterCatalog.value = (await api.getWrongQuestions(user.value.id)).items || [] } catch { ElMessage.warning('错题库读取失败') } }
function resetFilters () { Object.keys(filters).forEach(key => { filters[key] = '' }); load() }
function setStatusFilter (status) { filters.mastery_status = status; load() }
function practice (item) { router.push({ path: `/practice/${item.question_id}`, query: { return_to: 'wrong' } }) }
async function showExplanation (item) { await ElMessageBox.alert(item.explanation || '暂无解析', item.title) }
async function analyze (item) { try { const result = await api.analyzeWrongQuestion(item.id, user.value.id); item.latest_error_reason = result.analysis } catch { ElMessage.warning('AI 分析暂不可用') } }
async function joinReview (item) { try { const result = await api.addWrongQuestionToReview(item.id, user.value.id); ElMessage.success('已加入复盘'); router.push(`/review-session/${result.task.id}`) } catch { ElMessage.warning('加入复盘失败') } }
async function remove (item) { try { await api.removeWrongQuestion(item.id, user.value.id); items.value = items.value.filter(x => x.id !== item.id); ElMessage.success('已移出错题库') } catch { ElMessage.warning('操作失败') } }
function typeLabel (value) { return ({ single_choice: '单选题', multiple_choice: '多选题', true_false: '判断题', fill_blank: '填空题', short_answer: '简答题' })[value] || value }
function statusLabel (value) { return ({ needs_reinforcement: '需强化', pending_consolidation: '待巩固', mastered: '已掌握' })[value] || value }
</script>
<style scoped>
.wrong-questions{padding:4px}.wrong-filter-row,.wrong-actions,.card-meta,.wrong-summary{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.wrong-filter-row :deep(.el-select){width:150px}.wrong-summary{padding:12px 0;border-bottom:1px solid var(--line-soft)}.wrong-summary button{border:1px solid var(--line-default);border-radius:999px;padding:5px 10px;background:var(--surface-raised);color:var(--ink-soft);font:inherit;font-size:.78rem;cursor:pointer}.wrong-summary button.active{border-color:rgba(var(--brand-rgb),.35);background:var(--brand-soft);color:var(--brand-700);font-weight:700}.wrong-card{margin-top:14px;padding:16px;border:1px solid var(--line-soft);border-radius:14px;background:var(--surface-base)}.wrong-card h3{margin:9px 0}.wrong-card p{color:var(--ink-soft);margin:7px 0}.reason{padding:8px;background:var(--brand-soft);border-radius:8px}.wrong-actions{margin-top:12px}.card-meta{color:var(--ink-faint);font-size:.78rem}
</style>
