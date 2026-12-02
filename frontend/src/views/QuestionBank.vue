<template>
  <div class="page-stack question-bank-page" :class="{ embedded }">
    <el-card v-if="!embedded" class="catalog-hero-card">
      <div class="section-title">
        <div>
          <h2>科目</h2>
        </div>
        <el-tag effect="plain">{{ totalQuestions }} 题</el-tag>
      </div>

      <div class="category-grid" v-loading="categoryLoading">
        <button
          v-for="category in visibleCategories"
          :key="category.subject"
          type="button"
          class="category-item"
          :class="{ active: filters.subject === category.subject }"
          @click="selectCategory(category.subject)"
        >
          <span>{{ category.subject }}</span>
          <strong>{{ category.total }}</strong>
          <small>
            简单 {{ category.easy }} / 中等 {{ category.medium }} / 困难 {{ category.hard }}
          </small>
        </button>
      </div>

      <div v-if="specializationCards.length" class="specialization-panel">
        <div class="section-title compact">
          <div>
            <h3>{{ filters.subject || '专题题库' }}</h3>
          </div>
        </div>
        <div class="specialization-grid">
          <button
            v-for="item in specializationCards"
            :key="item.name"
            type="button"
            class="specialization-item"
            :class="{ active: filters.category === item.name }"
            @click="selectSpecialization(item.name)"
          >
            <span>{{ item.name }}</span>
            <strong>{{ item.total }}</strong>
          </button>
        </div>
      </div>
    </el-card>

    <el-card class="catalog-filter-card">
      <div class="section-title" v-if="embedded">
        <div>
          <h2>题库</h2>
        </div>
        <el-tag effect="plain">{{ totalQuestions || questions.length }} 题</el-tag>
      </div>

      <div v-if="embedded" class="category-scroll" v-loading="categoryLoading">
        <button
          type="button"
          class="category-chip"
          :class="{ active: !filters.subject }"
          @click="selectCategory('')"
        >
          全部
        </button>
        <button
          v-for="category in visibleCategories"
          :key="category.subject"
          type="button"
          class="category-chip"
          :class="{ active: filters.subject === category.subject }"
          @click="selectCategory(category.subject)"
        >
          {{ category.subject }}
          <em>{{ category.total }}</em>
        </button>
      </div>

      <div class="toolbar">
        <div class="bank-scope-bar">
          <el-button size="small" :type="bankScope === 'system' ? 'primary' : 'default'" @click="setBankScope('system')">官方题库</el-button>
          <el-button size="small" :type="bankScope === 'custom' ? 'primary' : 'default'" @click="setBankScope('custom')">我的题库</el-button>
          <el-button v-if="bankScope === 'custom'" size="small" plain @click="createBank('directory')">新建目录</el-button>
          <el-button v-if="bankScope === 'custom'" size="small" plain @click="createBank('bank')">新建题库</el-button>
        </div>
        <el-select v-model="filters.subject" placeholder="科目" clearable @change="onFilterChange">
          <el-option
            v-for="subject in subjects"
            :key="subject"
            :label="subject"
            :value="subject"
          />
        </el-select>

        <el-select v-model="filters.difficulty" placeholder="难度" clearable @change="onFilterChange">
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>

        <el-select v-model="filters.category" placeholder="专题" clearable @change="onFilterChange">
          <el-option
            v-for="item in specializationOptions"
            :key="item"
            :label="item"
            :value="item"
          />
        </el-select>

        <el-button type="primary" @click="loadQuestions">搜索</el-button>
        <el-button @click="generatorVisible = true">生成题</el-button>
      </div>

      <div v-if="bankScope === 'custom'" class="custom-bank-layout">
        <aside class="bank-tree-panel">
          <div class="tree-actions"><span>题库目录</span><div><el-button v-if="selectedBankNode" text size="small" @click="renameSelectedBank">重命名</el-button><el-button text size="small" @click="openQuestionBankTrash">回收站</el-button><el-button v-if="selectedBankNode" text type="danger" size="small" @click="deleteSelectedBank">删除</el-button></div></div>
          <el-tree :data="bankTree" node-key="id" :props="{ label: 'name', children: 'children' }" highlight-current default-expand-all @node-click="selectCustomBank">
            <template #default="{ data }"><span class="tree-node-label">{{ data.name }} <em>{{ data.question_count || 0 }} 题</em></span></template>
          </el-tree>
        </aside>
        <div class="custom-bank-hint">
          <nav class="bank-breadcrumb" aria-label="题库路径">
            <button type="button" @click="selectCustomBank(null)">我的题库</button>
            <template v-for="node in bankBreadcrumb" :key="node.id"><span>/</span><button type="button" @click="selectCustomBank(node)">{{ node.name }}</button></template>
          </nav>
          <div><strong>{{ selectedBankNode?.name || '全部自建题库' }} · {{ questions.length }} 题</strong><span>选择目录会汇总其下所有题库的题目；选择具体题库只显示该题库的题目。</span></div>
          <el-button v-if="selectedBankNode" size="small" plain @click="openDirectoryLearningPath">学习路径</el-button>
        </div>
      </div>

      <el-table
        :data="pagedQuestions"
        class="question-table"
        style="width: 100%"
        v-loading="loading"
        :height="tableHeight"
        row-key="id"
      >
        <el-table-column prop="title" label="题目标题" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="title-cell">
              <span>{{ row.title }}</span>
              <el-tag v-if="row.ai_generated" size="small" type="success" effect="plain">AI</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="subject" label="科目" width="100" show-overflow-tooltip />
        <el-table-column prop="difficulty" label="难度" width="88">
          <template #default="{ row }">
            <el-tag :type="getDifficultyType(row.difficulty)" effect="plain" size="small">
              {{ getDifficultyText(row.difficulty) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="question_type" label="题型" width="100">
          <template #default="{ row }">
            {{ getQuestionTypeText(row.question_type) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="216" fixed="right">
          <template #default="{ row }">
            <div class="table-actions">
              <el-button type="primary" size="small" @click="startPractice(row.id)">
                练习
              </el-button>
              <el-button size="small" @click="viewDetail(row.id)">
                详情
              </el-button>
              <el-button v-if="bankScope === 'custom'" size="small" @click="openMoveQuestion(row)">移动</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager-row">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          :total="questions.length"
          layout="total, sizes, prev, pager, next"
          background
          small
        />
      </div>
    </el-card>

    <el-dialog v-model="detailVisible" title="题目详情" width="680px">
      <div v-if="currentQuestion" class="detail-dialog">
        <div class="detail-head">
          <div>
            <MathText tag="h3" :text="currentQuestion.title" block />
            <MathText tag="p" :text="currentQuestion.content" block />
          </div>
          <div class="detail-tags">
            <el-tag v-if="currentQuestion.ai_generated" type="success" effect="plain">AI生成</el-tag>
            <el-tag effect="plain">{{ currentQuestion.subject }}</el-tag>
            <el-tag type="primary" effect="plain">{{ currentQuestion.category || '通用专题' }}</el-tag>
            <el-tag :type="getDifficultyType(currentQuestion.difficulty)" effect="plain">
              {{ getDifficultyText(currentQuestion.difficulty) }}
            </el-tag>
            <el-tag type="info" effect="plain">
              {{ getQuestionTypeText(currentQuestion.question_type) }}
            </el-tag>
          </div>
        </div>

        <div v-if="currentQuestion.options" class="option-preview">
          <div v-for="(option, index) in parseOptions(currentQuestion.options)" :key="index">
            <MathText :text="option" />
          </div>
        </div>

        <div class="answer-panel">
          <div>
            <span>正确答案</span>
            <strong>{{ currentQuestion.correct_answer }}</strong>
          </div>
          <div>
            <span>解析</span>
            <MathText tag="p" :text="currentQuestion.explanation || '暂无解析'" block />
          </div>
        </div>

        <el-button type="primary" class="full-button" @click="getAIExplanation" :loading="aiLoading">
          <el-icon><MagicStick /></el-icon>
          获取 AI 详细讲解
        </el-button>

        <div v-if="aiExplanation" class="ai-note text-block markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(aiExplanation))">
        </div>

        <div v-if="aiExplanation" class="followup-entry">
          <el-button type="warning" plain class="full-button" @click="followupVisible = true">
            还有没看懂的地方？继续追问
          </el-button>
        </div>
      </div>
    </el-dialog>

    <el-dialog v-model="generatorVisible" title="AI 生成习题" width="560px">
      <el-form label-position="top" class="generator-form">
        <el-form-item label="课程 / 科目">
          <el-select v-model="generatorForm.subject" placeholder="请选择科目">
            <el-option v-for="subject in subjects" :key="subject" :label="subject" :value="subject" />
          </el-select>
        </el-form-item>
        <el-form-item label="知识点 / 练习主题">
          <el-input v-model="generatorForm.topic" placeholder="例如：递归、二叉树遍历、极限定义、数据库索引" />
        </el-form-item>
        <div class="generator-grid">
          <el-form-item label="难度">
            <el-select v-model="generatorForm.difficulty">
              <el-option label="简单" value="easy" />
              <el-option label="中等" value="medium" />
              <el-option label="困难" value="hard" />
            </el-select>
          </el-form-item>
          <el-form-item label="题型">
            <el-select v-model="generatorForm.question_type">
              <el-option label="单选题" value="single_choice" />
              <el-option label="多选题" value="multiple_choice" />
              <el-option label="填空题" value="fill_blank" />
              <el-option label="判断题" value="true_false" />
              <el-option label="简答题" value="short_answer" />
            </el-select>
          </el-form-item>
          <el-form-item label="生成数量">
            <el-input-number v-model="generatorForm.count" :min="1" :max="10" />
          </el-form-item>
        </div>
        <el-button type="primary" class="full-button" :loading="generatorLoading" @click="generateAIQuestions">
          开始生成并保存到题库
        </el-button>
      </el-form>
    </el-dialog>

    <el-dialog v-model="moveQuestionVisible" title="移动题目" width="460px">
      <p class="move-hint">请选择要移动到的具体题库；目录仅用于归类。</p>
      <el-tree :data="bankTree" node-key="id" :props="{ label: 'name', children: 'children' }" :expand-on-click-node="false" @node-click="moveQuestionTarget = $event" />
      <template #footer><el-button @click="moveQuestionVisible = false">取消</el-button><el-button type="primary" :disabled="!moveQuestionTarget || moveQuestionTarget.node_type !== 'bank'" @click="moveQuestionToBank">移动到此题库</el-button></template>
    </el-dialog>

    <el-dialog v-model="questionBankTrashVisible" title="题库回收站" width="520px">
      <el-empty v-if="!questionBankTrash.length" description="回收站为空" :image-size="54" />
      <div v-for="item in questionBankTrash" :key="item.id" class="trash-item"><span><strong>{{ item.name }}</strong><small>{{ item.node_type === 'directory' ? '目录' : '题库' }}</small></span><el-button size="small" @click="restoreQuestionBank(item)">恢复</el-button></div>
    </el-dialog>

    <QuestionFollowupDialog
      v-model="followupVisible"
      :user-id="user.id"
      scenario="question_explain_followup"
      :conversation-key="String(currentQuestion?.id || '')"
      :title="`${currentQuestion?.title || '题目'} · 详细讲解追问`"
      :subject="currentQuestion?.subject || ''"
      :context="followupContext"
      :intro-message="followupIntro"
      :segment-options="explanationSegments"
      placeholder="你也可以直接补充自己的问题，比如：能否换一种更简单的讲法？"
    />
  </div>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import api from '../api'
import QuestionFollowupDialog from '../components/QuestionFollowupDialog.vue'
import MathText from '../components/ui/MathText.vue'

const props = defineProps({
  embedded: { type: Boolean, default: false }
})

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const loading = ref(false)
const categoryLoading = ref(false)
const questions = ref([])
const subjects = ref([])
const categories = ref([])
const currentPage = ref(1)
const pageSize = ref(20)
const filters = ref({
  subject: '',
  difficulty: '',
  category: ''
})
const bankScope = ref('system')
const bankTree = ref([])
const selectedBankNode = ref(null)
const questionBankTrashVisible = ref(false)
const questionBankTrash = ref([])
const moveQuestionVisible = ref(false)
const movingQuestion = ref(null)
const moveQuestionTarget = ref(null)
const bankNodeIndex = computed(() => {
  const index = new Map()
  const walk = (nodes, parent = null) => {
    for (const node of nodes || []) {
      const indexed = { ...node, parent }
      index.set(node.id, indexed)
      walk(node.children, indexed)
    }
  }
  walk(bankTree.value)
  return index
})
const bankBreadcrumb = computed(() => {
  const path = []
  let current = selectedBankNode.value ? bankNodeIndex.value.get(selectedBankNode.value.id) : null
  while (current) {
    path.unshift(current)
    current = current.parent
  }
  return path
})
const totalQuestions = computed(() => categories.value.reduce((sum, item) => sum + (item.total || 0), 0))
const selectedCategoryMeta = computed(() => {
  return categories.value.find(item => item.subject === filters.value.subject) || null
})
const specializationCards = computed(() => selectedCategoryMeta.value?.specializations || [])
const specializationOptions = computed(() => {
  if (filters.value.subject && selectedCategoryMeta.value) {
    return specializationCards.value.map(item => item.name)
  }
  return [...new Set(categories.value.flatMap(item => (item.specializations || []).map(spec => spec.name)))]
})
const visibleCategories = computed(() => categories.value.slice(0, props.embedded ? 12 : 24))
const pagedQuestions = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return questions.value.slice(start, start + pageSize.value)
})
const tableHeight = computed(() => (props.embedded ? 420 : undefined))

const detailVisible = ref(false)
const currentQuestion = ref(null)
const aiExplanation = ref('')
const aiLoading = ref(false)
const followupVisible = ref(false)
const generatorVisible = ref(false)
const generatorLoading = ref(false)
const generatorForm = ref({
  subject: '',
  topic: '',
  difficulty: 'medium',
  question_type: 'single_choice',
  count: 5
})

const explanationSegments = computed(() => splitExplanationSegments(aiExplanation.value))
const followupIntro = computed(() => {
  if (!currentQuestion.value) return ''
  return `你可以继续围绕这道题追问我。\n\n- 勾选你在详细讲解里没看懂的部分\n- 或者直接输入你还想问的问题\n- 这道题的追问记录会单独保存，之后还能继续回来追问`
})
const followupContext = computed(() => {
  if (!currentQuestion.value) return ''
  return [
    `题目：${currentQuestion.value.title}`,
    `题干：${currentQuestion.value.content}`,
    `正确答案：${currentQuestion.value.correct_answer || ''}`,
    `标准解析：${currentQuestion.value.explanation || ''}`,
    `AI详细讲解：${aiExplanation.value || ''}`
  ].filter(Boolean).join('\n')
})

onMounted(async () => {
  if (route.query.bank_scope === 'custom') bankScope.value = 'custom'
  if (typeof route.query.subject === 'string' && route.query.subject) {
    filters.value.subject = route.query.subject
  }
  if (typeof route.query.category === 'string' && route.query.category) {
    filters.value.category = route.query.category
  } else if (typeof route.query.topic === 'string' && route.query.topic) {
    // Stage topic from learning path — use as soft category when matches specialization
    filters.value.category = route.query.topic
  }
  await Promise.all([loadSubjects(), loadCategories(), loadCustomBanks()])
  const requestedBankId = Number(route.query.bank_id || 0)
  if (bankScope.value === 'custom' && requestedBankId) {
    const requested = findBankNode(bankTree.value, requestedBankId)
    if (requested) selectedBankNode.value = requested
  }
  // If topic didn't match a real category, clear category but keep subject
  if (
    filters.value.category &&
    specializationOptions.value.length &&
    !specializationOptions.value.includes(filters.value.category)
  ) {
    filters.value.category = ''
  }
  await loadQuestions()
  if (subjects.value.length && !generatorForm.value.subject) {
    generatorForm.value.subject = filters.value.subject || subjects.value[0]
  }
})

watch(
  () => route.query.subject,
  (subject) => {
    if (typeof subject === 'string' && subject !== filters.value.subject) {
      filters.value.subject = subject
      loadQuestions()
    }
  }
)

watch(() => filters.value.subject, (subject) => {
  if (!subject) {
    filters.value.category = ''
    return
  }
  if (filters.value.category && !specializationOptions.value.includes(filters.value.category)) {
    filters.value.category = ''
  }
})

const loadSubjects = async () => {
  try {
    const data = await api.getSubjects()
    subjects.value = data.subjects || []
    if (!generatorForm.value.subject && subjects.value.length) {
      generatorForm.value.subject = subjects.value[0]
    }
  } catch (error) {
    console.error(error)
  }
}

const loadCategories = async () => {
  categoryLoading.value = true
  try {
    const data = await api.getQuestionCategories()
    categories.value = data.categories || []
  } catch (error) {
    console.error(error)
  } finally {
    categoryLoading.value = false
  }
}

const loadQuestions = async () => {
  loading.value = true
  try {
    const params = { limit: 100 }
    if (user.value.id) params.user_id = user.value.id
    // 推荐练习只显示尚未提交的题目；“全部题目”保留已完成内容供回看。
    params.exclude_completed = route.query.tab !== 'all'
    if (filters.value.subject) params.subject = filters.value.subject
    if (route.query.document_id) params.source_document_id = Number(route.query.document_id)
    if (filters.value.difficulty) params.difficulty = filters.value.difficulty
    if (filters.value.category) params.category = filters.value.category
    params.bank_scope = bankScope.value
    if (bankScope.value === 'custom' && selectedBankNode.value?.id) {
      params.question_bank_id = selectedBankNode.value.id
    }

    const data = await api.getQuestions(params)
    questions.value = Array.isArray(data) ? data : (data.questions || data.items || [])
    currentPage.value = 1
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

async function loadCustomBanks() {
  if (!user.value.id) return
  try {
    const data = await api.getQuestionBankTree(user.value.id)
    bankTree.value = data.nodes || []
  } catch (error) {
    console.error(error)
  }
}

async function setBankScope(scope) {
  bankScope.value = scope
  selectedBankNode.value = null
  if (scope === 'custom') await loadCustomBanks()
  await loadQuestions()
}

async function selectCustomBank(node) {
  selectedBankNode.value = node
  if (node?.subject) filters.value.subject = node.subject
  await loadQuestions()
}

function openDirectoryLearningPath() {
  if (!selectedBankNode.value?.id) return
  router.push({ path: '/learn', query: { bank_id: String(selectedBankNode.value.id), source: 'question-bank' } })
}

async function createBank(nodeType) {
  const label = nodeType === 'directory' ? '目录名称' : '题库名称'
  try {
    const result = await ElMessageBox.prompt(`将在“${selectedBankNode.value?.name || '根目录'}”下创建`, label, {
      inputPlaceholder: nodeType === 'directory' ? '例如：第一章 基础语法' : '例如：函数专项练习',
      inputValidator: value => String(value || '').trim() ? true : '请输入名称'
    })
    const subject = selectedBankNode.value?.subject || filters.value.subject || subjects.value[0]
    if (!subject) return ElMessage.warning('请先选择科目')
    const created = await api.createQuestionBank({
      user_id: user.value.id,
      name: result.value.trim(),
      subject,
      node_type: nodeType,
      parent_id: selectedBankNode.value?.id || null,
      topic: filters.value.category || ''
    })
    await loadCustomBanks()
    selectedBankNode.value = findBankNode(bankTree.value, created.bank.id) || created.bank
    bankScope.value = 'custom'
    await loadQuestions()
    ElMessage.success(created.message || '题库已创建')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') console.error(error)
  }
}

async function deleteSelectedBank() {
  if (!selectedBankNode.value) return
  try {
    await ElMessageBox.confirm(`删除“${selectedBankNode.value.name}”会将其与题目移入回收站。`, '确认删除', { type: 'warning' })
    await api.deleteQuestionBank(selectedBankNode.value.id, user.value.id)
    selectedBankNode.value = null
    await loadCustomBanks()
    await loadQuestions()
    ElMessage.success('已移入题库回收站')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') console.error(error)
  }
}

async function renameSelectedBank() {
  if (!selectedBankNode.value) return
  try {
    const result = await ElMessageBox.prompt('请输入新名称', '重命名题库', {
      inputValue: selectedBankNode.value.name,
      inputValidator: value => String(value || '').trim() ? true : '请输入名称'
    })
    await api.updateQuestionBank(selectedBankNode.value.id, { user_id: user.value.id, name: result.value.trim() })
    await loadCustomBanks()
    selectedBankNode.value = findBankNode(bankTree.value, selectedBankNode.value.id) || null
    ElMessage.success('名称已更新')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.warning(error?.response?.data?.detail || '重命名失败')
  }
}

async function loadQuestionBankTrash() {
  if (!user.value.id) return
  const data = await api.getQuestionBankTrash(user.value.id)
  questionBankTrash.value = data.items || []
}

async function openQuestionBankTrash() {
  try {
    await loadQuestionBankTrash()
    questionBankTrashVisible.value = true
  } catch (error) {
    ElMessage.warning(error?.response?.data?.detail || '回收站读取失败')
  }
}

async function restoreQuestionBank(item) {
  try {
    await api.restoreQuestionBank(item.id, { user_id: user.value.id })
    await Promise.all([loadCustomBanks(), loadQuestionBankTrash(), loadQuestions()])
    ElMessage.success('已恢复到原目录')
  } catch (error) {
    ElMessage.warning(error?.response?.data?.detail || '恢复失败')
  }
}

function openMoveQuestion(question) {
  movingQuestion.value = question
  moveQuestionTarget.value = null
  moveQuestionVisible.value = true
}

async function moveQuestionToBank() {
  if (!movingQuestion.value || !moveQuestionTarget.value || moveQuestionTarget.value.node_type !== 'bank') return
  try {
    await api.moveQuestionToBank(movingQuestion.value.id, { user_id: user.value.id, target_id: moveQuestionTarget.value.id })
    moveQuestionVisible.value = false
    await Promise.all([loadCustomBanks(), loadQuestions()])
    ElMessage.success('题目已移动')
  } catch (error) {
    ElMessage.warning(error?.response?.data?.detail || '移动失败')
  }
}

function findBankNode(nodes, id) {
  for (const node of nodes || []) {
    if (node.id === id) return node
    const found = findBankNode(node.children, id)
    if (found) return found
  }
  return null
}

const onFilterChange = () => {
  loadQuestions()
}

const selectCategory = async (subject) => {
  if (!subject) {
    filters.value.subject = ''
    filters.value.category = ''
    await loadQuestions()
    return
  }
  const nextSubject = filters.value.subject === subject ? '' : subject
  filters.value.subject = nextSubject
  if (!nextSubject) {
    filters.value.category = ''
  } else if (filters.value.category && !specializationOptions.value.includes(filters.value.category)) {
    filters.value.category = ''
  }
  await loadQuestions()
}

const selectSpecialization = async (category) => {
  filters.value.category = filters.value.category === category ? '' : category
  await loadQuestions()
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
    fill_blank: '填空题',
    essay: '问答题'
  }
  return texts[type] || type
}

const parseOptions = (options) => {
  try {
    return JSON.parse(options)
  } catch {
    return []
  }
}

const startPractice = (id) => {
  const query = {
    return_to: route.query.tab === 'all' ? 'all' : 'bank'
  }
  if (filters.value.subject) query.subject = filters.value.subject
  if (filters.value.category) query.topic = filters.value.category
  if (bankScope.value === 'custom') {
    query.bank_scope = 'custom'
    if (selectedBankNode.value?.id) query.bank_id = String(selectedBankNode.value.id)
  }
  router.push({ path: `/practice/${id}`, query })
}

const viewDetail = async (id) => {
  try {
    currentQuestion.value = await api.getQuestionFull(id, user.value.id)
    aiExplanation.value = ''
    followupVisible.value = false
    detailVisible.value = true
  } catch (error) {
    console.error(error)
  }
}

const getAIExplanation = async () => {
  aiLoading.value = true
  try {
    const data = await api.explainQuestion(currentQuestion.value.id)
    aiExplanation.value = data.explanation
  } catch (error) {
    console.error(error)
    ElMessage.error('AI详细讲解获取失败')
  } finally {
    aiLoading.value = false
  }
}

async function generateAIQuestions() {
  if (!generatorForm.value.subject || !generatorForm.value.topic.trim()) {
    ElMessage.warning('请先选择科目并填写知识点')
    return
  }
  generatorLoading.value = true
  try {
    const result = await api.generateAIQuestions({
      ...generatorForm.value,
      topic: generatorForm.value.topic.trim(),
      user_id: user.value.id,
      question_bank_id: bankScope.value === 'custom' && selectedBankNode.value?.node_type === 'bank'
        ? selectedBankNode.value.id
        : undefined
    })
    ElMessage.success(result.message || 'AI习题已生成')
    generatorVisible.value = false
    filters.value.subject = generatorForm.value.subject
    if (!filters.value.category) {
      filters.value.category = ''
    }
    await Promise.all([loadCategories(), loadQuestions()])
    if (bankScope.value === 'custom') await loadCustomBanks()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || 'AI习题生成失败')
  } finally {
    generatorLoading.value = false
  }
}

function renderMarkdown(text) {
  return marked.parse(text || '')
}

function splitExplanationSegments(text) {
  const raw = String(text || '').trim()
  if (!raw) return []
  const sections = raw
    .split(/\n{2,}/)
    .map(item => item.replace(/^#{1,6}\s*/gm, '').trim())
    .filter(item => item.length >= 12)
    .slice(0, 8)
  return sections.map(item => ({
    label: item.length > 48 ? `${item.slice(0, 48)}...` : item,
    value: item
  }))
}
</script>

<style scoped>
.question-bank-page.embedded {
  gap: 0;
}

.specialization-panel {
  margin-top: 16px;
}

.specialization-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 10px;
}

.category-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
}

.category-scroll {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
  overflow-x: auto;
  padding-bottom: 4px;
  scrollbar-width: thin;
}

.category-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  min-height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--line-default);
  background: var(--surface-base);
  color: var(--ink-soft);
  font-size: 0.84rem;
  font-weight: 600;
}

.category-chip em {
  font-style: normal;
  color: var(--ink-faint);
  font-size: 0.76rem;
}

.category-chip.active {
  color: var(--brand-700);
  background: var(--brand-soft);
  border-color: rgba(79, 70, 229, 0.22);
}

.category-item,
.specialization-item {
  display: grid;
  gap: 6px;
  padding: 14px;
  text-align: left;
  color: var(--ink-default);
  background: var(--surface-base);
  border: 1px solid var(--line-default);
  border-radius: 18px;
  cursor: pointer;
  box-shadow: 0 8px 18px rgba(34, 37, 41, 0.04);
  transition:
    border-color var(--motion-fast) var(--ease-standard),
    box-shadow var(--motion-fast) var(--ease-standard);
}

.category-item:hover,
.category-item.active,
.specialization-item:hover,
.specialization-item.active {
  border-color: rgba(111, 133, 168, 0.24);
  box-shadow: 0 12px 22px rgba(34, 37, 41, 0.06);
}

.category-item span,
.specialization-item span {
  color: var(--ink-soft);
  font-size: 13px;
}

.category-item strong,
.specialization-item strong {
  font-size: 22px;
  line-height: 1;
  letter-spacing: -0.03em;
}

.category-item small,
.specialization-item small {
  color: var(--ink-soft);
  line-height: 1.5;
  font-size: 0.75rem;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}

.bank-scope-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding-right: 4px; border-right: 1px solid var(--line-soft); }
.custom-bank-layout { display: grid; grid-template-columns: minmax(200px, 280px) minmax(0, 1fr); gap: 12px; margin: -2px 0 14px; }
.bank-tree-panel, .custom-bank-hint { padding: 12px; border: 1px solid var(--line-soft); border-radius: 14px; background: var(--surface-muted); }
.tree-actions { display: flex; align-items: center; justify-content: space-between; padding-bottom: 8px; margin-bottom: 8px; border-bottom: 1px solid var(--line-soft); color: var(--ink-soft); font-size: .8rem; font-weight: 700; }
.tree-node-label { display: flex; justify-content: space-between; width: 100%; gap: 8px; }.tree-node-label em { color: var(--ink-faint); font-style: normal; font-size: .74rem; }.custom-bank-hint { display: grid; align-content: center; gap: 6px; color: var(--ink-soft); font-size: .84rem; line-height: 1.6; }.custom-bank-hint strong { color: var(--ink-strong); }
.bank-breadcrumb { display:flex; flex-wrap:wrap; align-items:center; gap:5px; min-width:0; color:var(--ink-faint); font-size:.78rem; }.bank-breadcrumb button { max-width:190px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; padding:0; border:0; background:transparent; color:var(--brand-700); font:inherit; cursor:pointer; }.bank-breadcrumb button:last-child { color:var(--ink-strong); font-weight:700; }.bank-breadcrumb span { color:var(--ink-faint); }

.toolbar .el-select {
  width: 160px;
}

.table-actions {
  display: flex;
  gap: 6px;
}

.title-cell {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.pager-row {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.detail-dialog {
  display: grid;
  gap: 18px;
}

.detail-head {
  display: grid;
  gap: 14px;
}

.detail-head h3 {
  margin: 0 0 10px;
  font-size: 20px;
}

.detail-head p {
  margin: 0;
  color: var(--ink-default);
  line-height: 1.8;
}

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.option-preview {
  display: grid;
  gap: 8px;
}

.option-preview div,
.ai-note,
.answer-panel {
  padding: 16px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
}

.answer-panel {
  display: grid;
  gap: 14px;
}

.answer-panel span {
  display: block;
  margin-bottom: 6px;
  color: var(--ink-soft);
  font-size: 13px;
}

.answer-panel p {
  margin: 0;
  line-height: 1.8;
}

.full-button {
  width: 100%;
}

.followup-entry {
  display: grid;
  gap: 10px;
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

.generator-form {
  display: grid;
  gap: 6px;
}

.generator-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.catalog-hero-card {
  background: var(--surface-base);
}

.catalog-filter-card :deep(.el-card__body) {
  padding-top: 20px;
}
.move-hint { margin:0 0 10px; color:var(--ink-faint); font-size:.82rem; }.trash-item { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:11px 0; border-bottom:1px solid var(--line-soft); }.trash-item span { display:grid; gap:3px; }.trash-item small { color:var(--ink-faint); font-size:.75rem; }

.question-table :deep(.el-table__header-wrapper th.el-table__cell) {
  backdrop-filter: none;
}

@media (max-width: 760px) {
  .generator-grid {
    grid-template-columns: 1fr;
  }

  .custom-bank-layout { grid-template-columns: 1fr; }
  .bank-scope-bar { width: 100%; padding: 0 0 8px; border-right: 0; border-bottom: 1px solid var(--line-soft); }
}
</style>
