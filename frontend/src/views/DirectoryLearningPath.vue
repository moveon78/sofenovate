<template>
  <div class="directory-path page-stack" v-loading="loading">
    <section class="section-card path-toolbar">
      <div>
        <span class="eyebrow">我的题库 · 学习路径</span>
        <h1>{{ selectedNode?.name || '选择题库目录' }}</h1>
        <p>路线只依据当前目录的练习、错题、复盘与学习诊断生成。</p>
      </div>
      <div class="toolbar-actions">
        <el-tree-select
          v-model="selectedDirectoryId"
          :data="bankTree"
          node-key="id"
          :props="treeProps"
          check-strictly
          placeholder="选择自建题库目录"
          @change="selectDirectory"
        />
        <el-button v-if="currentPath && !isParentOutline" plain @click="managerOpen = true">管理路线</el-button>
      </div>
    </section>

    <section v-if="!selectedDirectoryId" class="section-card empty-state">
      <strong>请选择一个自建题库目录</strong>
      <span>父目录显示汇总，具体题库可生成可执行的阶段路线。</span>
    </section>

    <section v-else-if="!currentPath && !loading" class="section-card setup-card">
      <div>
        <span class="eyebrow">尚未生成</span>
        <h2>为当前目录生成学习路径</h2>
        <p>系统会保留题库边界，并用当前目录内的练习记录、错题和复盘作为依据。</p>
      </div>
      <div class="goal-form">
        <el-date-picker v-model="targetSettings.exam_date" type="date" value-format="YYYY-MM-DD" placeholder="考试日期（可选）" />
        <el-input-number v-model="targetSettings.daily_minutes" :min="10" :max="480" :step="10" controls-position="right" />
        <el-button type="primary" :loading="generating" @click="generatePath()">生成学习路径</el-button>
      </div>
    </section>

    <section v-else-if="isParentOutline" class="section-card outline-card">
      <div class="section-heading">
        <div><span class="eyebrow">目录总览</span><h2>{{ currentPath.directory?.name || currentPath.title }}</h2></div>
        <span>{{ currentPath.summary?.practiced_count || 0 }}/{{ currentPath.summary?.question_count || 0 }} 已练</span>
      </div>
      <p class="muted">正确率 {{ accuracy }}% · 累计练习 {{ currentPath.summary?.attempt_count || 0 }} 次</p>
      <button v-for="child in currentPath.children || []" :key="child.id" type="button" class="child-row" @click="selectDirectory(child.id)">
        <strong>{{ child.name }}</strong>
        <span>{{ child.summary?.practiced_count || 0 }}/{{ child.summary?.question_count || 0 }} 已练 · {{ Number(child.summary?.accuracy || 0).toFixed(1) }}%</span>
      </button>
    </section>

    <section v-else-if="currentPath" class="route-grid">
      <article class="section-card route-card">
        <div class="section-heading">
          <div><span class="eyebrow">当前目录路线</span><h2>{{ currentPath.title }}</h2></div>
          <el-button plain :loading="generating" @click="generatePath(true)">重新评估未完成阶段</el-button>
        </div>
        <p class="muted">{{ currentPath.description }}</p>
        <ol class="stage-list">
          <li v-for="(stage, index) in currentPath.stages || []" :key="stage.id" :class="['stage-row', stage.status]">
            <span class="stage-index">{{ index + 1 }}</span>
            <div class="stage-main">
              <div class="stage-title"><h3>{{ stage.name }}</h3><span>{{ statusLabel(stage.status) }}</span></div>
              <p>{{ stageGoal(stage) }}</p>
              <div class="stage-facts"><span>{{ taskProgress(stage) }}</span><span>建议 {{ stage.recommended_question_count || 0 }} 题</span></div>
              <el-progress :percentage="stageProgress(stage)" :show-text="false" :stroke-width="6" />
              <div v-if="stage.status === 'active'" class="stage-actions">
                <el-button type="primary" @click="continuePractice(stage)">开始当前练习</el-button>
                <el-button plain @click="openResources(stage)">查看学习资源</el-button>
              </div>
            </div>
          </li>
        </ol>
      </article>
      <aside class="section-card summary-card">
        <span class="eyebrow">下一步</span>
        <h2>{{ activeStage?.name || '路线已完成' }}</h2>
        <p>{{ stageGoal(activeStage) }}</p>
        <p><strong>待办</strong>{{ nextTask?.title || '完成当前阶段建议练习' }}</p>
        <el-button v-if="activeStage" type="primary" @click="continuePractice(activeStage)">继续当前阶段</el-button>
      </aside>
    </section>

    <el-drawer v-model="managerOpen" title="管理当前路线" size="min(520px, 92vw)">
      <div v-if="currentPath" class="manager-panel">
        <p class="muted">已完成阶段将被锁定，不能调整顺序或修改任务。</p>
        <article v-for="(stage, index) in currentPath.stages || []" :key="stage.id" class="manager-stage">
          <div class="manage-head"><strong>{{ stage.name }}</strong><span>{{ statusLabel(stage.status) }}</span></div>
          <div class="reorder-actions">
            <el-button text :disabled="index === 0 || stage.status === 'completed'" @click="moveStage(index, -1)">上移</el-button>
            <el-button text :disabled="index === currentPath.stages.length - 1 || stage.status === 'completed'" @click="moveStage(index, 1)">下移</el-button>
          </div>
          <div v-for="task in stage.tasks || []" :key="task.id" class="task-row">
            <el-checkbox :model-value="task.completed" :disabled="stage.status === 'completed'" @change="updateTask(stage, task, { completed: $event })">{{ task.title }}</el-checkbox>
            <el-button text type="danger" :disabled="stage.status === 'completed'" @click="removeTask(task)">删除</el-button>
          </div>
          <el-button plain size="small" :disabled="stage.status === 'completed'" @click="addTask(stage)">新增任务</el-button>
        </article>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import { buildPracticeRoute, buildResourceRoute } from '../utils/learningContext'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const bankTree = ref([])
const selectedDirectoryId = ref(Number(route.query.bank_id || route.query.directory_id || 0) || null)
const currentPath = ref(null)
const loading = ref(false)
const generating = ref(false)
const managerOpen = ref(false)
const targetSettings = ref({ exam_date: '', daily_minutes: 40 })
const treeProps = { value: 'id', label: 'name', children: 'children' }

const selectedNode = computed(() => findNode(bankTree.value, selectedDirectoryId.value))
const isParentOutline = computed(() => Boolean(currentPath.value?.is_parent_outline))
const activeStage = computed(() => (currentPath.value?.stages || []).find(stage => stage.status === 'active') || null)
const nextTask = computed(() => activeStage.value?.tasks?.find(task => !task.completed) || null)
const accuracy = computed(() => Number(currentPath.value?.summary?.accuracy || 0).toFixed(1))

onMounted(async () => {
  await loadBankTree()
  if (selectedDirectoryId.value) await loadDirectoryPath()
})

watch(() => route.query.bank_id, async value => {
  const nextId = Number(value || 0) || null
  if (nextId && nextId !== selectedDirectoryId.value) {
    selectedDirectoryId.value = nextId
    await loadDirectoryPath()
  }
})

async function loadBankTree() {
  if (!user.value.id) return
  const data = await api.getQuestionBankTree(user.value.id)
  bankTree.value = data.nodes || []
}

async function selectDirectory(directoryId) {
  if (!directoryId) return
  selectedDirectoryId.value = Number(directoryId)
  await router.replace({ path: '/learn', query: { ...route.query, bank_id: String(directoryId) } })
  await loadDirectoryPath()
}

async function loadDirectoryPath() {
  if (!selectedDirectoryId.value || !user.value.id) return
  loading.value = true
  currentPath.value = null
  try {
    currentPath.value = await api.getDirectoryLearningPath(user.value.id, selectedDirectoryId.value)
  } catch (error) {
    if (error.response?.status !== 404) ElMessage.error('读取目录学习路径失败')
  } finally {
    loading.value = false
  }
}

async function generatePath(reevaluate = false) {
  if (!selectedDirectoryId.value) return
  generating.value = true
  try {
    const profile = await api.getProfile(user.value.id).catch(() => null)
    currentPath.value = await api.planPath({
      user_id: user.value.id,
      directory_id: selectedDirectoryId.value,
      profile: profile?.exists ? profile.profile : {},
      target_settings: targetSettings.value,
      reevaluate
    })
    ElMessage.success(reevaluate ? '未完成阶段已重新评估' : '已生成当前题库学习路径')
  } catch (error) {
    console.error(error)
    ElMessage.error(error.response?.data?.detail || '生成学习路径失败')
  } finally {
    generating.value = false
  }
}

function continuePractice(stage) {
  const task = stage?.tasks?.find(item => !item.completed)
  router.push(buildPracticeRoute({
    source: 'learning-plan',
    subject: currentPath.value?.subject || selectedNode.value?.subject || '',
    topic: task?.topic || stage?.topics?.[0] || '',
    bankScope: 'custom',
    bankId: String(selectedDirectoryId.value),
    mode: 'stage'
  }))
}

function openResources(stage) {
  router.push(buildResourceRoute({
    source: 'learning-plan',
    subject: currentPath.value?.subject || selectedNode.value?.subject || '',
    topic: stage?.topics?.[0] || stage?.name || '',
    pathId: currentPath.value?.id || '',
    pathTitle: currentPath.value?.title || '',
    bankScope: 'custom',
    bankId: String(selectedDirectoryId.value)
  }))
}

async function moveStage(index, direction) {
  const stages = [...(currentPath.value?.stages || [])]
  const target = index + direction
  if (target < 0 || target >= stages.length || stages[index].status === 'completed' || stages[target].status === 'completed') return
  ;[stages[index], stages[target]] = [stages[target], stages[index]]
  currentPath.value = await api.reorderLearningPathStages(currentPath.value.id, {
    user_id: user.value.id,
    stage_ids: stages.map(stage => stage.id)
  })
}

async function addTask(stage) {
  try {
    const { value } = await ElMessageBox.prompt('任务名称', '新增任务', { inputPlaceholder: '例如：完成 5 道专项练习题' })
    if (!value?.trim()) return
    await api.createLearningPathTask(currentPath.value.id, {
      user_id: user.value.id, stage_id: stage.id, title: value.trim()
    })
    await loadDirectoryPath()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') console.error(error)
  }
}

async function updateTask(stage, task, changes) {
  await api.updateLearningPathTask(currentPath.value.id, task.id, {
    user_id: user.value.id, stage_id: stage.id, ...changes
  })
  await loadDirectoryPath()
}

async function removeTask(task) {
  await api.deleteLearningPathTask(currentPath.value.id, task.id, user.value.id)
  await loadDirectoryPath()
}

function stageGoal(stage) { return stage?.goal || stage?.goals?.[0] || stage?.topics?.join('、') || '完成当前目录练习' }
function stageProgress(stage) {
  if (stage?.status === 'completed') return 100
  const tasks = stage?.tasks || []
  return tasks.length ? Math.round(tasks.filter(task => task.completed).length / tasks.length * 100) : 0
}
function taskProgress(stage) {
  const tasks = stage?.tasks || []
  return tasks.length ? `${tasks.filter(task => task.completed).length}/${tasks.length} 项任务` : '待开始'
}
function statusLabel(status) { return ({ completed: '已完成', active: '进行中', pending: '待开始' })[status] || '待开始' }
function findNode(nodes, id) {
  for (const node of nodes || []) {
    if (Number(node.id) === Number(id)) return node
    const found = findNode(node.children, id)
    if (found) return found
  }
  return null
}
</script>

<style scoped>
.directory-path { display: grid; gap: 18px; }
.path-toolbar, .setup-card, .outline-card, .route-card, .summary-card, .empty-state { padding: 22px; }
.path-toolbar, .section-heading, .stage-title, .manage-head { display: flex; align-items: center; justify-content: space-between; gap: 14px; }
.path-toolbar h1, .setup-card h2, .outline-card h2, .route-card h2, .summary-card h2 { margin: 5px 0; color: var(--ink-strong); }
.path-toolbar p, .muted, .stage-main p, .summary-card p { color: var(--ink-soft); line-height: 1.65; margin: 0; }
.eyebrow { color: var(--ink-faint); font-size: .75rem; font-weight: 700; letter-spacing: .11em; }
.toolbar-actions, .goal-form, .stage-actions, .reorder-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.toolbar-actions :deep(.el-tree-select) { min-width: min(320px, 72vw); }
.empty-state, .setup-card { display: grid; gap: 14px; justify-items: start; }
.outline-card { display: grid; gap: 12px; }.child-row { display: flex; justify-content: space-between; gap: 14px; text-align: left; border: 0; border-top: 1px solid rgba(33,36,42,.08); padding: 14px 0; background: transparent; color: var(--ink-strong); cursor: pointer; }.child-row span { color: var(--ink-soft); }
.route-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(260px, .32fr); align-items: start; gap: 18px; }.summary-card { position: sticky; top: 24px; display: grid; align-content: start; gap: 13px; }
.stage-list { display: grid; list-style: none; padding: 0; margin: 18px 0 0; gap: 4px; }.stage-row { display: grid; grid-template-columns: 34px minmax(0,1fr); gap: 12px; position: relative; }.stage-row:not(:last-child)::before { content: ''; position: absolute; left: 16px; top: 34px; bottom: -5px; width: 2px; background: rgba(111,133,168,.2); }.stage-index { z-index: 1; display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%; background: rgba(245,240,234,.98); color: var(--ink-soft); font-weight: 700; }.stage-row.active .stage-index { background: #6f85a8; color: #fff; }.stage-row.completed .stage-index { background: #607d67; color: #fff; }.stage-main { display: grid; gap: 10px; padding: 0 0 22px; }.stage-title h3 { margin: 0; color: var(--ink-strong); }.stage-title span, .stage-facts, .manage-head span { color: var(--ink-soft); font-size: .82rem; }.stage-facts { display: flex; gap: 12px; flex-wrap: wrap; }
.manager-panel { display: grid; gap: 14px; }.manager-stage { display: grid; gap: 10px; padding: 14px; border: 1px solid rgba(33,36,42,.09); border-radius: 14px; }.task-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
@media (max-width: 880px) { .path-toolbar, .route-grid { grid-template-columns: 1fr; }.path-toolbar { align-items: stretch; flex-direction: column; }.toolbar-actions :deep(.el-tree-select) { min-width: 0; width: 100%; }.summary-card { position: static; }.child-row { flex-direction: column; } }
</style>
