<template>
  <div class="page-stack resource-hub-page bits-ready">
    <!-- A. Single focus stage: the lecture IS the page headline (like Home “今日”) -->
    <section class="section-card focus-stage">
      <div v-if="sourceMeta.label" class="source-row">
        <span class="status-pill info">{{ sourceMeta.label }}</span>
      </div>

      <template v-if="primaryResource">
        <div class="focus-meta">
          <span class="status-pill warning">现在该学</span>
          <span class="meta">{{ typeMeta(primaryResource.resource_type).label }}</span>
          <span v-if="focusSubject" class="meta">{{ focusSubject }}</span>
          <span v-if="focusStageLabel" class="meta">{{ focusStageLabel }}</span>
          <span class="meta">{{ primaryResource.estimated_minutes || 5 }} 分钟</span>
          <span class="meta">{{ statusMeta(primaryResource.learning_status).label }}</span>
        </div>

        <h2 class="focus-title">{{ primaryResource.title }}</h2>
        <p class="focus-status-line">{{ focusEvidenceLabel }}</p>

        <div class="focus-actions">
          <StarBorder tag="button" type="button" class="focus-cta" @click="startPrimaryLearning">
            {{ primaryCtaLabel }}
          </StarBorder>
          <button type="button" class="btn-secondary" @click="goStagePractice">去做练习</button>
          <button
            v-if="showManualGenerator"
            type="button"
            class="btn-text"
            @click="openGenerate"
          >
            生成相关资源
          </button>
          <button type="button" class="btn-text" @click="router.push('/resources/manage')">
            导入资料
          </button>
        </div>
      </template>

      <template v-else>
        <div class="focus-meta">
          <span class="status-pill warning">现在该学</span>
          <span v-if="focusSubject" class="meta">{{ focusSubject }}</span>
          <span v-if="focusStageLabel" class="meta">{{ focusStageLabel }}</span>
        </div>
        <h2 class="focus-title quiet">
          {{ hasCanonicalStageContext ? `系统正在自动准备 ${plannedStageLectureCount} 份讲义` : '还没有本阶段讲义' }}
        </h2>
        <p class="focus-empty-hint">
          <template v-if="hasCanonicalStageContext">
            {{ stagePreparationError || '系统会围绕本阶段知识目标自动生成，完成后直接出现在这里。' }}
          </template>
          <template v-else>
            围绕「{{ focusTopic || focusStageLabel || '当前主题' }}」生成一份，阅读并通过小测后再练习。
          </template>
        </p>
        <div class="focus-actions">
          <button
            v-if="showManualGenerator"
            type="button"
            class="btn-primary focus-cta"
            :disabled="!canGenerate"
            @click="openGenerate"
          >
            生成相关资源
          </button>
          <button
            v-else-if="stagePreparationError"
            type="button"
            class="btn-primary focus-cta"
            :disabled="stagePreparing"
            @click="autoPrepareStageResources({ force: true })"
          >
            重试自动准备
          </button>
          <button type="button" class="btn-secondary" @click="goStagePractice">去做练习</button>
          <button type="button" class="btn-text" @click="router.push('/resources/manage')">
            导入资料
          </button>
        </div>
      </template>
    </section>

    <!-- B. Quiet context (secondary) — metrics only, no long prose -->
    <section class="context-strip" aria-label="资料库概览">
      <MetricStrip :items="summaryMetrics" />
    </section>

    <!-- C. Toolbar -->
    <section class="section-card resource-toolbar">
      <div class="toolbar-tabs" role="tablist" aria-label="资源类型">
        <button
          v-for="item in toolbarTabs"
          :key="item.value || 'all'"
          type="button"
          role="tab"
          class="toolbar-tab"
          :class="{ active: activeTabValue === item.value }"
          :aria-selected="activeTabValue === item.value"
          @click="setToolbarTab(item.value)"
        >
          <span>{{ item.label }}</span>
          <strong>{{ item.count }}</strong>
        </button>
      </div>

      <div class="toolbar-controls">
        <el-select
          v-model="filterStatus"
          placeholder="状态"
          clearable
          @change="onStatusFilter"
        >
          <el-option label="全部" value="" />
          <el-option label="待学习" value="active" />
          <el-option label="学习中" value="in_progress" />
          <el-option label="已阅读" value="completed" />
        </el-select>
        <el-select v-model="filterSubject" placeholder="科目" clearable @change="loadResources">
          <el-option v-for="subject in subjects" :key="subject" :label="subject" :value="subject" />
        </el-select>
        <el-select
          v-model="filterDifficulty"
          placeholder="难度"
          clearable
          @change="loadResources"
        >
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>
        <el-input
          v-model="keyword"
          placeholder="搜索资源标题或主题…"
          clearable
          @keyup.enter="loadResources"
          @clear="loadResources"
        />
        <button type="button" class="btn-secondary recycle-trigger" @click="openRecycleBin">
          回收站<span v-if="recycleItems.length"> {{ recycleItems.length }}</span>
        </button>
      </div>
    </section>

    <!-- D. Grouped browse -->
    <template v-if="useGroupedView">
      <ResourceGroupSection
        v-for="group in resourceGroups"
        :key="group.key"
        :group="group"
        :collapsed="isGroupCollapsed(group.key)"
        :loading="loading"
        :primary-id="primaryResource?.id"
        @toggle="toggleGroup"
        @detail="openDetail"
        @relearn="openDetail"
      />
    </template>

    <!-- E. Flat filtered list -->
    <section v-else class="section-card flat-list">
      <div class="group-head done">
        <div class="group-copy">
          <h3>{{ !filterType && !filterStatus && !filterDifficulty && !keyword.trim() ? '全部资源' : (filterStatus === 'completed' ? '已阅读' : '筛选结果') }}</h3>
          <p v-if="filterStatus === 'completed'">可以回看内容；阶段推进请走讲义小测与阶段测验</p>
        </div>
        <span class="count-pill">{{ resources.length }}</span>
      </div>
      <div class="resource-grid" v-loading="loading">
        <ResourceCard
          v-for="res in resources"
          :key="res.id"
          :resource="res"
          @detail="openDetail"
          @relearn="openDetail"
        />
        <el-empty
          v-if="resources.length === 0 && !loading"
          description="暂无资源，试试生成一些吧"
          :image-size="72"
        />
      </div>
    </section>

    <!-- F. Generate drawer -->
    <ResourceGenerateDrawer
      v-model="generateOpen"
      :loading="generating"
      :subjects="subjects"
      :topic="genTopic"
      :subject="genSubject"
      :resource-type="genType"
      :difficulty="genDifficulty"
      :expected-minutes="genMinutes"
      :document-id="documentIdFromQuery"
      :resource-context="resourceContext"
      :bank-key="resourceBankKey"
      @submit="onGenerateSubmit"
      @bank-change="changeResourceBank"
    />

    <!-- G. Detail dialog -->
    <ResourceDetailDialog
      v-model="detailVisible"
      :resource-seed="selectedResource"
      :user-id="user.id"
      :path-id="detailPathId"
      :stage-index="detailStageIndex"
      @updated="loadResources"
      @deleted="onResourceDeleted"
    />

    <el-drawer v-model="recycleVisible" title="资源回收站" size="min(420px, 92vw)">
      <p class="recycle-hint">已删除资源会保留在这里，可恢复；永久删除后无法找回。</p>
      <div v-loading="recycleLoading" class="recycle-list">
        <article v-for="item in recycleItems" :key="item.id" class="recycle-item">
          <div>
            <strong>{{ item.title }}</strong>
            <p>{{ typeMeta(item.resource_type).label }} · {{ item.subject || '未分类科目' }} · 删除于 {{ formatRecycleTime(item.deleted_at) }}</p>
          </div>
          <div class="recycle-actions">
            <button type="button" class="btn-secondary" @click="restoreRecycleItem(item)">恢复</button>
            <button type="button" class="btn-text danger" @click="purgeRecycleItem(item)">永久删除</button>
          </div>
        </article>
        <el-empty v-if="!recycleLoading && recycleItems.length === 0" description="回收站为空" :image-size="56" />
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'
import MetricStrip from '../components/ui/MetricStrip.vue'
import { StarBorder } from '../components/bits'
import ResourceCard from '../components/resources/ResourceCard.vue'
import ResourceGroupSection from '../components/resources/ResourceGroupSection.vue'
import ResourceGenerateDrawer from '../components/resources/ResourceGenerateDrawer.vue'
import ResourceDetailDialog from '../components/resources/ResourceDetailDialog.vue'
import { getResourceSourceMeta, buildPracticeRoute } from '../utils/learningContext'
import { partitionStageResources } from '../utils/stageResourceContext.mjs'
import {
  shouldAutoPrepareStage
} from '../utils/stageAccess.mjs'
import {
  RESOURCE_TYPES,
  scoreResourcePriority,
  sortStageRequired,
  statusMeta,
  typeMeta
} from '../utils/resourceHelpers.mjs'
import {
  buildMasteryAssessmentRoute,
  isLectureRead,
  isLectureUnderstood,
  pickNextLecture,
  resourceEvidenceLabel
} from '../utils/mastery.mjs'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))

const resources = ref([])
const overviewResources = ref([])
const subjects = ref([])
const loading = ref(false)
const generating = ref(false)
const filterType = ref('')
const filterStatus = ref('')
const filterSubject = ref('')
const filterDifficulty = ref('')
const keyword = ref('')
const genType = ref('lecture_doc')
const genSubject = ref('')
const genDifficulty = ref('medium')
const genMinutes = ref(15)
const genTopic = ref('')
const detailVisible = ref(false)
const selectedResource = ref(null)
const generateOpen = ref(false)
const statusCounts = ref({ active: 0, in_progress: 0, completed: 0 })
const pathContext = ref(null)
const collapsedGroups = ref(new Set(['done']))
const requestedResourceOpened = ref(false)
const stagePreparing = ref(false)
const stagePreparationError = ref('')
const recycleVisible = ref(false)
const recycleLoading = ref(false)
const recycleItems = ref([])
const resourceContext = ref(null)
const resourceBankScope = ref('all')
const resourceBankId = ref(null)

const resourceBankKey = computed(() => `${resourceBankScope.value}:${resourceBankId.value || 'all'}`)

const ongoingResources = computed(() =>
  resources.value.filter((item) => item.learning_status !== 'completed')
)

/** Prefer route deep-link, then selected resource binding, then focused path context. */
const detailPathId = computed(() => {
  if (route.query.path_id) return route.query.path_id
  if (selectedResource.value?.path_id != null) return selectedResource.value.path_id
  return pathContext.value?.path?.id ?? null
})

const detailStageIndex = computed(() => {
  if (route.query.stage_index) return route.query.stage_index
  if (selectedResource.value?.stage_index != null) return selectedResource.value.stage_index
  return pathContext.value?.stageIndex ?? null
})
const completedResources = computed(() =>
  resources.value.filter((item) => item.learning_status === 'completed')
)

const typeOverview = computed(() =>
  RESOURCE_TYPES.map((item) => ({
    ...item,
    count: overviewResources.value.filter((resource) => resource.resource_type === item.value).length
  }))
)

const toolbarTabs = computed(() => [
  { value: '', label: '全部', count: overviewResources.value.length },
  ...typeOverview.value.map((item) => ({
    value: item.value,
    label: item.short,
    count: item.count
  })),
  {
    value: 'completed',
    label: '已阅读',
    count: overviewResources.value.filter((resource) => resource.learning_status === 'completed').length
  }
])

const activeTabValue = computed(() =>
  filterType.value || (filterStatus.value === 'completed' ? 'completed' : '')
)

// The resource centre's tabs must always expose every matching card directly.
const useGroupedView = computed(() => false)

const sourceMeta = computed(() => getResourceSourceMeta(route.query))

const documentIdFromQuery = computed(() => {
  const raw = route.query.document_id
  if (raw == null || raw === '') return null
  const n = Number(raw)
  return Number.isFinite(n) ? n : null
})

const focusSubject = computed(() =>
  (filterSubject.value || genSubject.value || pathContext.value?.path?.subject || '').trim()
)
const focusStageLabel = computed(() => {
  if (typeof route.query.stage_name === 'string' && route.query.stage_name) {
    return route.query.stage_name
  }
  return pathContext.value?.stage?.name || ''
})
const focusTopic = computed(() =>
  (genTopic.value || pathContext.value?.stage?.topics?.[0] || focusStageLabel.value || '').trim()
)

const stageTopics = computed(() => {
  const topics = pathContext.value?.stage?.topics
  return Array.isArray(topics) ? topics.filter(Boolean) : []
})
const stageResourceHints = computed(() => {
  const list = pathContext.value?.stage?.resources
  return Array.isArray(list) ? list.filter(Boolean) : []
})

const canGenerate = computed(() => Boolean(genTopic.value.trim() || focusTopic.value))

const summaryMetrics = computed(() => {
  const active = statusCounts.value.active ?? 0
  const inProgress = statusCounts.value.in_progress ?? 0
  const completed = statusCounts.value.completed ?? completedResources.value.length
  const items = [
    { label: '待学', value: active, unit: '份' },
    { label: '学习中', value: inProgress, unit: '份' },
    { label: '已阅读', value: completed, unit: '份' }
  ]
  if (hasCanonicalStageContext.value) {
    items.push({
      label: '本阶段必学',
      value: stageRequiredResources.value.length,
      unit: '份'
    })
  } else {
    items.push({ label: '全部', value: resources.value.length, unit: '份' })
  }
  return items
})

const priorityContext = computed(() => ({
  focusTopic: focusTopic.value.toLowerCase(),
  focusStage: focusStageLabel.value.toLowerCase(),
  focusSubject: focusSubject.value,
  stageResourceHints: stageResourceHints.value,
  stageTopics: stageTopics.value
}))

const stageMatchedOngoing = computed(() =>
  ongoingResources.value
    .map((item) => ({
      item,
      score: scoreResourcePriority(item, priorityContext.value)
    }))
    .filter(({ score }) => score >= 50)
    .sort((a, b) => b.score - a.score)
    .map(({ item }) => item)
)

const canonicalStageResourceIds = computed(() => {
  const list = pathContext.value?.stageProgress?.resources
  return Array.isArray(list) ? list.map((item) => item.id).filter((id) => id != null) : []
})

const hasCanonicalStageContext = computed(() => Boolean(pathContext.value?.stageProgress))
// Automatic lecture preparation solves the required-stage checklist, while
// manual generation remains available for optional PPT、导图、代码等相关资料.
const showManualGenerator = computed(() => true)
const plannedStageLectureCount = computed(() => Math.max(
  3,
  Number(
    pathContext.value?.stageProgress?.lecture_plan?.planned_count ||
      pathContext.value?.stageProgress?.completion?.required_lectures ||
      3
  )
))

const stageResourcePartitions = computed(() =>
  partitionStageResources(resources.value, canonicalStageResourceIds.value)
)
const stageEvidenceById = computed(() => new Map(
  (pathContext.value?.stageProgress?.resources || []).map((item) => [String(item.id), item])
))

const stageRequiredResources = computed(() =>
  sortStageRequired(stageResourcePartitions.value.required.map((item) => ({
    ...item,
    ...(stageEvidenceById.value.get(String(item.id)) || {})
  })))
)

const otherOngoing = computed(() => {
  if (hasCanonicalStageContext.value) return stageResourcePartitions.value.otherOngoing
  const stageIds = new Set(stageMatchedOngoing.value.map((item) => item.id))
  return ongoingResources.value.filter((item) => !stageIds.has(item.id))
})

const otherCompleted = computed(() => {
  if (hasCanonicalStageContext.value) return stageResourcePartitions.value.otherCompleted
  return completedResources.value
})

const primaryResource = computed(() => {
  if (hasCanonicalStageContext.value) {
    return (
      pickNextLecture(stageRequiredResources.value) ||
      stageRequiredResources.value.find((item) => !isLectureRead(item)) ||
      stageRequiredResources.value[0] ||
      null
    )
  }
  if (stageMatchedOngoing.value.length) return stageMatchedOngoing.value[0]
  if (ongoingResources.value.length) {
    return [...ongoingResources.value].sort(
      (a, b) =>
        scoreResourcePriority(b, priorityContext.value) -
        scoreResourcePriority(a, priorityContext.value)
    )[0]
  }
  return null
})

const focusEvidenceLabel = computed(() =>
  primaryResource.value ? resourceEvidenceLabel(primaryResource.value) : ''
)

const primaryCtaLabel = computed(() => {
  const item = primaryResource.value
  if (!item) return '开始学习'
  if (isLectureUnderstood(item)) return '查看本讲'
  if (isLectureRead(item)) return '去做讲义小测'
  return '开始学习'
})

const resourceGroups = computed(() => {
  const groups = []
  const hasStageFocus = Boolean(focusStageLabel.value || focusTopic.value)

  if (hasCanonicalStageContext.value) {
    groups.push({
      key: 'stage',
      title: '本阶段必学',
      subtitle: focusStageLabel.value
        ? `与学习路径「${focusStageLabel.value}」中的讲义清单完全一致`
        : '与学习路径中的讲义清单完全一致',
      items: stageRequiredResources.value,
      priority: true,
      emptyText: '本阶段讲义尚未准备完成'
    })
    if (otherOngoing.value.length) {
      groups.push({
        key: 'related',
        title: '更多相关资料',
        subtitle: '扩展与历史生成内容，不计入本阶段完成条件',
        items: otherOngoing.value,
        priority: false,
        collapsible: true,
        emptyText: '没有其他相关资料'
      })
    }
  } else if (hasStageFocus && stageMatchedOngoing.value.length) {
    groups.push({
      key: 'stage',
      title: '本阶段该学',
      subtitle: focusStageLabel.value
        ? `优先完成与「${focusStageLabel.value}」相关的资源`
        : `优先完成与「${focusTopic.value}」相关的资源`,
      items: stageMatchedOngoing.value,
      priority: true,
      emptyText: '本阶段还没有匹配资源'
    })
    if (otherOngoing.value.length) {
      groups.push({
        key: 'other',
        title: '其他进行中',
        subtitle: '不挡主线，有空再补',
        items: otherOngoing.value,
        priority: false,
        collapsible: true,
        emptyText: '没有其他进行中的资源'
      })
    }
  } else {
    groups.push({
      key: 'ongoing',
      title: '继续学习',
      subtitle: '按最近进度与主题相关度排序',
      items: ongoingResources.value,
      priority: true,
      emptyText: '暂无进行中的资源，先生成本阶段讲解'
    })
  }

  if (!filterStatus.value && otherCompleted.value.length) {
    groups.push({
      key: 'done',
      title: '已阅读',
      subtitle: '可回看或重学巩固',
      items: otherCompleted.value,
      done: true,
      collapsible: true,
      emptyText: '还没有完成的资源'
    })
  }

  return groups
})

function isGroupCollapsed(key) {
  return collapsedGroups.value.has(key)
}

function toggleGroup(key) {
  const next = new Set(collapsedGroups.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  collapsedGroups.value = next
}

function setToolbarTab(value) {
  if (value === 'completed') {
    filterType.value = ''
    filterStatus.value = 'completed'
  } else {
    filterType.value = value
    filterStatus.value = ''
  }
  loadResources()
}

function onStatusFilter() {
  if (filterStatus.value === 'completed') {
    filterType.value = ''
  }
  loadResources()
}

function openGenerate() {
  if (!showManualGenerator.value) return
  if (!genTopic.value.trim() && focusTopic.value) {
    genTopic.value = focusTopic.value
  }
  if (!genSubject.value && focusSubject.value) {
    genSubject.value = focusSubject.value
  }
  generateOpen.value = true
}

function openDetail(res) {
  const stageEvidence = stageEvidenceById.value.get(String(res?.id)) || {}
  selectedResource.value = { ...res, ...stageEvidence }
  detailVisible.value = true
}

function canExitTicketFor(res) {
  const item = {
    ...(res || {}),
    ...(stageEvidenceById.value.get(String(res?.id)) || {})
  }
  const pathId =
    item.path_id ??
    pathContext.value?.path?.id ??
    route.query.path_id
  const stageIndex =
    item.stage_index ??
    pathContext.value?.stageIndex ??
    route.query.stage_index
  return Boolean(
    pathId &&
      stageIndex &&
      item?.id &&
      ['lecture_doc', 'reading_material', 'mind_map', 'code_example'].includes(item.resource_type) &&
      (item.objective_ids || []).length
  )
}

function startPrimaryLearning() {
  const res = primaryResource.value
  if (!res) return
  const item = {
    ...res,
    ...(stageEvidenceById.value.get(String(res.id)) || {})
  }
  if (
    isLectureRead(item) &&
    !isLectureUnderstood(item) &&
    canExitTicketFor(item)
  ) {
    router.push(
      buildMasteryAssessmentRoute({
        pathId: item.path_id ?? pathContext.value?.path?.id ?? route.query.path_id,
        stageIndex: item.stage_index ?? pathContext.value?.stageIndex ?? route.query.stage_index,
        assessmentType: 'exit_ticket',
        resourceId: item.id,
        subject: item.subject || focusSubject.value || '',
        stageName: focusStageLabel.value || ''
      })
    )
    return
  }
  openDetail(item)
}

function onResourceDeleted() {
  selectedResource.value = null
  void Promise.all([loadResources(), loadRecycleBin()])
}

function formatRecycleTime(value) {
  if (!value) return '刚刚'
  const time = new Date(value)
  return Number.isNaN(time.getTime()) ? String(value) : time.toLocaleString('zh-CN', { hour12: false })
}

async function loadRecycleBin() {
  recycleLoading.value = true
  try {
    const data = await api.getResourceTrash(user.value.id)
    recycleItems.value = data.resources || []
  } catch (error) {
    if (recycleVisible.value) ElMessage.error(error?.response?.data?.detail || '回收站加载失败')
  } finally {
    recycleLoading.value = false
  }
}

async function openRecycleBin() {
  recycleVisible.value = true
  await loadRecycleBin()
}

async function restoreRecycleItem(item) {
  try {
    await api.restoreResource(item.id, user.value.id)
    ElMessage.success('资源已恢复')
    await Promise.all([loadRecycleBin(), loadResources()])
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '恢复失败')
  }
}

async function purgeRecycleItem(item) {
  try {
    await ElMessageBox.confirm(`永久删除「${item.title}」后将无法恢复，是否继续？`, '永久删除确认', {
      confirmButtonText: '永久删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await api.purgeResource(item.id, user.value.id)
    ElMessage.success('资源已永久删除')
    await loadRecycleBin()
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '永久删除失败')
  }
}

function goStagePractice() {
  router.push(
    buildPracticeRoute({
      source: 'resources',
      subject: focusSubject.value || '',
      topic: focusTopic.value || '',
      stageName: focusStageLabel.value || '',
      tab: 'bank',
      mode: 'stage'
    })
  )
}

onMounted(async () => {
  if (typeof route.query.subject === 'string' && route.query.subject) {
    genSubject.value = route.query.subject
    filterSubject.value = route.query.subject
  }
  if (typeof route.query.topic === 'string' && route.query.topic) {
    genTopic.value = route.query.topic
  }
  if (typeof route.query.type === 'string' && route.query.type) {
    genType.value = route.query.type
    filterType.value = route.query.type
  }
  await Promise.all([loadSubjects(), loadLearningContext()])
  if (route.query.bank_id) {
    resourceBankScope.value = 'custom'
    resourceBankId.value = String(route.query.bank_id)
  }
  await loadResourceContext()
  await autoPrepareStageResources()
  await loadResources()
  await openRequestedResource()
  if (route.query.open_generator === '1') {
    openGenerate()
  }
  if (showManualGenerator.value && route.query.auto_generate === '1' && (genTopic.value.trim() || focusTopic.value)) {
    openGenerate()
    await onGenerateSubmit({
      resource_type: genType.value,
      subject: genSubject.value || focusSubject.value,
      difficulty: genDifficulty.value,
      topic: genTopic.value.trim()
    })
  }
})

async function loadSubjects() {
  try {
    const data = await api.getSubjects()
    subjects.value = data.subjects || []
    if (!genSubject.value && subjects.value.length) genSubject.value = subjects.value[0]
  } catch {
    /* ignore */
  }
}

async function loadResourceContext() {
  if (!user.value.id) return
  try {
    const data = await api.getResourceContext(user.value.id, {
      subject: genSubject.value || filterSubject.value || undefined,
      question_bank_scope: resourceBankScope.value,
      question_bank_id: resourceBankScope.value === 'custom' ? resourceBankId.value : undefined
    })
    resourceContext.value = data
    if (data.subject && resourceBankScope.value === 'custom') {
      genSubject.value = data.subject
      if (!filterSubject.value) filterSubject.value = data.subject
    }
    if (!genTopic.value && data.topic_options?.length) genTopic.value = data.topic_options[0]
  } catch (error) {
    console.error(error)
    resourceContext.value = null
  }
}

async function changeResourceBank(selection) {
  resourceBankScope.value = selection?.scope || 'all'
  resourceBankId.value = selection?.scope === 'custom' ? selection.id : null
  await loadResourceContext()
}

async function loadLearningContext() {
  try {
    const pathId = typeof route.query.path_id === 'string' ? route.query.path_id : ''
    const data = await api.getPaths(user.value.id)
    const paths = data.paths || []
    let path = null
    if (pathId) {
      path = paths.find((item) => String(item.id) === String(pathId)) || null
    }
    if (!path) path = paths[0] || null
    if (!path) {
      pathContext.value = null
      return
    }

    const currentStageIndex = Math.max(Number(path.current_stage || 1), 1)
    const requestedStageIndex = Number(route.query.stage_index)
    const stageCount = path.stages?.length || 1
    const stageIndex =
      Number.isInteger(requestedStageIndex) &&
      requestedStageIndex >= 1 &&
      requestedStageIndex <= Math.min(currentStageIndex, stageCount)
        ? requestedStageIndex
        : Math.min(currentStageIndex, stageCount)
    const stage = path.stages?.[stageIndex - 1] || path.stages?.[0] || null
    let stageProgress = null
    try {
      stageProgress = await api.getStageProgress(path.id, stageIndex, user.value.id)
    } catch (error) {
      console.error(error)
    }
    pathContext.value = { path, stage, stageIndex, stageProgress }

    if (!genSubject.value && path.subject) genSubject.value = path.subject
    if (!filterSubject.value && path.subject) filterSubject.value = path.subject
    if (!genTopic.value && stage) {
      genTopic.value = stage.topics?.[0] || stage.name || ''
    }
  } catch (error) {
    console.error(error)
    pathContext.value = null
  }
}

async function autoPrepareStageResources({ force = false } = {}) {
  const context = pathContext.value
  if (!context?.path?.id || !context?.stageProgress) return false
  const currentStageIndex = Math.max(Number(context.path.current_stage || 1), 1)
  const needsPreparation = shouldAutoPrepareStage(
    context.stageProgress,
    context.stageIndex,
    currentStageIndex
  )
  if (!needsPreparation && !force) return true

  stagePreparing.value = true
  stagePreparationError.value = ''
  try {
    const progress = await api.prepareStagePack(context.path.id, context.stageIndex, {
      user_id: user.value.id
    })
    pathContext.value = { ...context, stageProgress: progress }
    return !shouldAutoPrepareStage(progress, context.stageIndex, currentStageIndex)
  } catch (error) {
    console.error(error)
    stagePreparationError.value = error?.response?.data?.detail || '自动准备讲义失败，请稍后重试'
    return false
  } finally {
    stagePreparing.value = false
    if (force) await loadResources()
  }
}

async function loadResources() {
  loading.value = true
  try {
    const params = { limit: 200 }
    if (filterType.value) params.resource_type = filterType.value
    if (filterStatus.value) params.learning_status = filterStatus.value
    if (filterSubject.value) params.subject = filterSubject.value
    if (filterDifficulty.value) params.difficulty = filterDifficulty.value
    if (keyword.value.trim()) params.keyword = keyword.value.trim()
    const overviewParams = { ...params }
    delete overviewParams.resource_type
    const [data, overview] = await Promise.all([
      api.getUserResources(user.value.id, params),
      filterType.value ? api.getUserResources(user.value.id, overviewParams) : Promise.resolve(null)
    ])
    let list = data.resources || []
    const ctx = priorityContext.value
    if (ctx.focusTopic || ctx.focusStage || stageResourceHints.value.length) {
      list = [...list].sort(
        (a, b) => scoreResourcePriority(b, ctx) - scoreResourcePriority(a, ctx)
      )
    }
    resources.value = list
    overviewResources.value = overview?.resources || list
    statusCounts.value = data.status_counts || { active: 0, in_progress: 0, completed: 0 }
  } catch {
    /* ignore */
  } finally {
    loading.value = false
  }
}

async function openRequestedResource() {
  if (requestedResourceOpened.value) return
  const requestedId =
    typeof route.query.resource_id === 'string' ? route.query.resource_id : ''
  if (!requestedId) return
  const requested = resources.value.find((item) => String(item.id) === requestedId)
  if (!requested) return
  requestedResourceOpened.value = true
  openDetail(requested)
}

async function onGenerateSubmit(payload) {
  genType.value = payload.resource_type
  genSubject.value = payload.subject
  genDifficulty.value = payload.difficulty
  genMinutes.value = Number(payload.expected_minutes) || 15
  genTopic.value = payload.topic

  let profileData = null
  try {
    const p = await api.getProfile(user.value.id)
    if (p.exists) profileData = p.profile
  } catch {
    /* ignore */
  }

  generating.value = true
  try {
    const generated = await api.generateResource({
      resource_type: payload.resource_type,
      topic: payload.topic,
      user_id: user.value.id,
      profile: profileData,
      difficulty: payload.difficulty,
      expected_minutes: payload.expected_minutes,
      subject: payload.subject,
      presentation_template: payload.presentation_template,
      question_bank_scope: payload.question_bank_scope || resourceBankScope.value,
      question_bank_id: payload.question_bank_scope === 'custom' ? payload.question_bank_id : undefined,
      document_ids: documentIdFromQuery.value ? [documentIdFromQuery.value] : []
    })
    filterType.value = payload.resource_type
    filterStatus.value = ''
    ElMessage.success(`${generated?.title || typeMeta(payload.resource_type).label}已生成！`)
    generateOpen.value = false
    await Promise.all([loadResources(), loadResourceContext()])
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '生成失败，请稍后重试')
  } finally {
    generating.value = false
  }
}

</script>

<style scoped>
.resource-hub-page {
  width: min(1200px, 100%);
  margin: 0 auto;
  gap: 16px;
}

/* —— Focus stage: lesson title dominates —— */
.focus-stage {
  display: grid;
  gap: 14px;
  padding: 22px 24px 20px;
}

.source-row {
  margin-bottom: -4px;
}

.focus-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}

.focus-meta .meta {
  color: var(--ink-faint);
  font-size: 0.78rem;
}

.focus-meta .meta::before {
  content: '·';
  margin-right: 12px;
  color: var(--line-strong);
}

.focus-meta .status-pill + .meta::before {
  content: none;
  margin: 0;
}

.focus-title {
  margin: 0;
  max-width: 18em;
  font-size: clamp(1.55rem, 1.25rem + 1.2vw, 2.1rem);
  font-weight: 650;
  line-height: 1.2;
  letter-spacing: -0.035em;
  color: var(--ink-strong);
  text-wrap: balance;
}

.focus-title.quiet {
  color: var(--ink-default);
  font-size: clamp(1.25rem, 1.1rem + 0.6vw, 1.55rem);
}

.focus-empty-hint {
  margin: 0;
  max-width: 36ch;
  color: var(--ink-soft);
  font-size: 0.88rem;
  line-height: 1.55;
}

.focus-status-line {
  margin: 0;
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--brand-700);
}

.focus-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}

.focus-cta {
  min-height: 44px;
  padding: 0 22px;
  font-size: 0.9rem;
}

.context-strip {
  padding: 0 2px;
}

.context-strip :deep(.metric-strip) {
  opacity: 0.92;
}

.context-strip :deep(.metric-item) {
  padding: 10px 12px;
}

.context-strip :deep(.metric-item strong) {
  font-size: 1.05rem;
}

/* Toolbar */
.resource-toolbar {
  display: grid;
  gap: 14px;
}

.toolbar-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.toolbar-tab {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 34px;
  padding: 0 12px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-pill);
  background: var(--surface-muted);
  color: var(--ink-soft);
  font-size: 0.78rem;
  cursor: pointer;
  transition: background var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast);
}

.toolbar-tab strong {
  font-variant-numeric: tabular-nums;
  color: var(--ink-strong);
  font-size: 0.78rem;
}

.toolbar-tab:hover {
  background: var(--brand-soft);
}

.toolbar-tab.active {
  border-color: var(--brand-600);
  background: var(--brand-soft);
  color: var(--brand-700);
}

.toolbar-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.toolbar-controls .el-select {
  width: 120px;
}

.toolbar-controls .el-input {
  width: min(240px, 100%);
  flex: 1 1 180px;
}

.recycle-trigger {
  white-space: nowrap;
}

.recycle-hint {
  margin: 0 0 14px;
  color: var(--ink-soft);
  font-size: 0.8rem;
  line-height: 1.6;
}

.recycle-list {
  display: grid;
  gap: 10px;
  min-height: 100px;
}

.recycle-item {
  display: grid;
  gap: 11px;
  padding: 14px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.recycle-item strong {
  display: block;
  color: var(--ink-strong);
  line-height: 1.5;
}

.recycle-item p {
  margin: 5px 0 0;
  color: var(--ink-faint);
  font-size: 0.74rem;
  line-height: 1.5;
}

.recycle-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.recycle-actions .danger {
  color: var(--danger-500);
}

/* Flat list */
.flat-list .group-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
}

.group-copy h3 {
  margin: 0;
  font-size: 1.05rem;
}

.group-copy p {
  margin: 4px 0 0;
  color: var(--ink-soft);
  font-size: 0.8rem;
}

.count-pill {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  color: var(--ink-soft);
  font-size: 0.72rem;
}

.resource-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
  min-height: 80px;
}

@media (max-width: 760px) {
  .hero-main {
    flex-direction: column;
  }

  .hero-actions {
    justify-content: flex-start;
  }

  .toolbar-controls .el-select,
  .toolbar-controls .el-input {
    width: 100%;
  }
}
</style>
