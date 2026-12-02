<template>
  <div class="page-stack knowledge-graph-page">
    <!-- A. Hero -->
    <section class="section-card graph-hero">
      <div class="hero-main">
        <div class="hero-copy">
          <div class="hero-title-row">
            <h2>图谱</h2>
            <span v-if="selectedCourse" class="status-pill info">{{ selectedCourse.subject || '综合' }}</span>
            <span
              v-if="selectedCourse"
              class="status-pill"
              :class="selectedProgressMeta.status === 'strong' ? 'success' : selectedProgressMeta.status === 'weak' ? 'warning' : 'info'"
            >
              {{ selectedProgressMeta.masteryLabel }}
            </span>
            <span v-else class="status-pill warning">待选择课程</span>
          </div>
          <p class="hero-summary">{{ heroSummary }}</p>
        </div>
        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="!selectedCourse" @click="goToResources(true)">
            生成资源
          </button>
          <button type="button" class="btn-secondary" :disabled="!selectedCourse" @click="goToPath(true)">
            查看阶段
          </button>
          <button type="button" class="btn-text" :disabled="!selectedCourse" @click="goToQuestions">题库</button>
          <button type="button" class="btn-text" :disabled="!selectedCourse" @click="goToTutor">辅导</button>
        </div>
      </div>
      <MetricStrip :items="summaryMetrics" />
    </section>

    <!-- B. Course strip -->
    <section v-if="courseCards.length" class="section-card course-section">
      <header class="block-head">
        <div>
          <h3>选择课程</h3>
          <p class="sub">导入资料或系统专题都会映射成可点击的知识结构</p>
        </div>
      </header>
      <div class="course-strip">
        <button
          v-for="course in courseCards"
          :key="course.id"
          type="button"
          class="course-chip"
          :class="{ active: selectedCourse?.id === course.id }"
          @click="selectCourse(course)"
        >
          <strong>{{ course.title }}</strong>
          <span>{{ course.subject }}</span>
          <small>{{ course.summary }}</small>
        </button>
      </div>
    </section>

    <!-- C. Graph + insight -->
    <section v-if="selectedCourse || loading" class="graph-layout">
      <div class="graph-stage section-card">
        <div class="graph-view-switch" role="tablist" aria-label="图谱视图">
          <span>课程知识图谱</span>
          <div><button type="button" :class="{ active: graphViewMode === '3d' }" @click="graphViewMode = '3d'">3D 星系</button><button type="button" :class="{ active: graphViewMode === '2d' }" @click="graphViewMode = '2d'">2D 结构</button></div>
        </div>
        <KnowledgeSphere
          v-if="graphViewMode === '3d'"
          :nodes="graphNodes"
          :links="graphLinks"
          :active-node-id="activeNode?.id || ''"
          :title="selectedCourse?.title || '课程知识图谱'"
          :subtitle="graphSubtitle"
          @select="handleNodeSelect"
        />
        <KnowledgeGraph2D
          v-else
          :nodes="graphNodes"
          :links="graphLinks"
          :active-node-id="activeNode?.id || ''"
          @select="handleNodeSelect"
        />
      </div>

      <aside class="insight-panel section-card">
        <div class="panel-block">
          <h3>当前课程</h3>
          <strong class="course-title">{{ selectedCourse?.title || '请选择课程' }}</strong>
          <p class="insight-copy">{{ selectedCourseDescription }}</p>
          <div class="tag-wrap">
            <el-tag effect="plain">{{ selectedCourse?.subject || '综合' }}</el-tag>
            <el-tag v-if="selectedCourse?.kind === 'material'" type="success" effect="plain">导入资料</el-tag>
            <el-tag v-else-if="selectedCourse" type="warning" effect="plain">系统专题</el-tag>
          </div>
        </div>

        <div class="panel-block">
          <h3>图谱结构</h3>
          <div class="structure-grid">
            <div class="structure-item">
              <span>章节</span>
              <strong>{{ nodeCountByType('chapter') }}</strong>
            </div>
            <div class="structure-item">
              <span>知识点</span>
              <strong>{{ nodeCountByType('topic') }}</strong>
            </div>
            <div class="structure-item">
              <span>练习</span>
              <strong>{{ nodeCountByType('practice') }}</strong>
            </div>
            <div class="structure-item">
              <span>阶段</span>
              <strong>{{ nodeCountByType('path') }}</strong>
            </div>
          </div>
        </div>

        <div class="panel-block">
          <h3>掌握状态</h3>
          <div class="mastery-head">
            <strong>{{ selectedProgressMeta.masteryLabel }}</strong>
            <span>{{ selectedProgressMeta.summary }}</span>
          </div>
          <div class="progress-legend">
            <span v-for="item in progressLegend" :key="item.key" class="progress-pill">
              <i :style="{ background: item.color }"></i>{{ item.label }}
            </span>
          </div>
        </div>

        <div class="panel-block">
          <h3>优先关注</h3>
          <div class="tag-wrap">
            <button
              v-for="node in hotNodes"
              :key="node.id"
              type="button"
              class="hot-chip"
              @click="handleNodeSelect(node)"
            >
              {{ node.label }}
            </button>
            <span v-if="!hotNodes.length" class="empty-note">选择课程后会列出需优先关注的知识点。</span>
          </div>
        </div>

        <div class="panel-block">
          <h3>下一步</h3>
          <div class="soft-links">
            <button type="button" class="soft-link" :disabled="!selectedCourse" @click="goToResources(true)">
              <strong>生成这部分的学习资源</strong>
              <span>围绕当前主题生成讲解</span>
            </button>
            <button type="button" class="soft-link" :disabled="!selectedCourse" @click="goToPath(true)">
              <strong>查看对应学习阶段</strong>
              <span>回到路线页看阶段详情</span>
            </button>
            <button type="button" class="soft-link" :disabled="!selectedCourse" @click="goToQuestions">
              <strong>去题库做同专题题目</strong>
              <span>用练习检验掌握情况</span>
            </button>
            <button type="button" class="soft-link" :disabled="!selectedCourse" @click="goToTutor">
              <strong>去 AI 辅导继续追问</strong>
              <span>带着节点上下文讲解</span>
            </button>
          </div>
        </div>
      </aside>
    </section>

    <section v-if="!courseCards.length && !loading" class="section-card empty-card">
      <el-empty description="还没有课程资料或专题数据，先导入资料或生成学习路径吧">
        <div class="empty-actions">
          <button type="button" class="btn-primary" @click="$router.push('/resources/manage')">导入资料</button>
          <button type="button" class="btn-secondary" @click="$router.push('/home')">生成学习计划</button>
        </div>
      </el-empty>
    </section>

    <el-drawer
      v-model="drawerVisible"
      :title="activeNode?.label || '知识点详情'"
      size="460px"
      destroy-on-close
      class="graph-drawer"
    >
      <template v-if="activeNode">
        <div class="drawer-header">
          <div class="tag-wrap">
            <el-tag :type="nodeTagType(activeNode.type)" effect="plain">{{ nodeTypeText(activeNode.type) }}</el-tag>
            <el-tag effect="plain" :type="progressTagType(activeNode.status)">
              {{ progressText(activeNode.status) }}
            </el-tag>
          </div>
          <h3>{{ activeNode.label }}</h3>
          <p>{{ activeNode.description }}</p>
        </div>

        <div class="drawer-section">
          <span class="section-label">关联主题</span>
          <div class="tag-wrap">
            <el-tag
              v-for="item in (activeNode.related || []).slice(0, 8)"
              :key="item"
              effect="plain"
              size="small"
            >
              {{ item }}
            </el-tag>
            <span v-if="!(activeNode.related || []).length" class="empty-note">暂无关联主题</span>
          </div>
        </div>

        <div class="drawer-section">
          <span class="section-label">动作建议</span>
          <div class="insight-card">
            <strong>{{ activeNode.recommendation || '—' }}</strong>
            <p>{{ activeNode.goal || '把这个节点和相邻章节、专题练习连起来理解，会更容易形成完整结构。' }}</p>
            <div v-if="activeNode.progress_note" class="progress-note">
              <el-tag size="small" effect="plain" :type="progressTagType(activeNode.status)">
                {{ activeNode.progress_note }}
              </el-tag>
            </div>
          </div>
        </div>

        <div class="drawer-section">
          <span class="section-label">图谱依据</span>
          <div class="annotation-card">
            <div class="annotation-row"><span>来源</span><strong>{{ annotationMeta.source }}</strong></div>
            <div class="annotation-row"><span>可信度</span><strong>{{ Math.round(annotationMeta.confidence * 100) }}%</strong></div>
            <div class="annotation-row"><span>审核状态</span><el-tag size="small" effect="plain" :type="annotationReviewTagType(annotationMeta.review_status)">{{ annotationReviewText(annotationMeta.review_status) }}</el-tag></div>
            <p v-if="annotationMeta.review_status !== 'approved'">该节点仍可通过课程资料、题目解析或学习记录继续校准。</p>
            <el-button size="small" plain :disabled="annotationSaving" @click="saveActiveNodeAnnotation">
              {{ annotationMeta.review_status === 'approved' ? '已确认节点信息' : '确认节点信息' }}
            </el-button>
          </div>
        </div>

        <div class="drawer-section">
          <span class="section-label">知识片段</span>
          <div v-if="nodeInsights.length" class="insight-list">
            <article v-for="item in nodeInsights" :key="item.chunk_id" class="insight-card">
              <strong>{{ item.chapter || item.title || item.citation?.file_name || '相关资料片段' }}</strong>
              <p>{{ item.content }}</p>
              <div class="tag-wrap">
                <el-tag
                  v-for="keyword in (item.keywords || []).slice(0, 4)"
                  :key="keyword"
                  effect="plain"
                  size="small"
                  type="info"
                >
                  {{ keyword }}
                </el-tag>
              </div>
            </article>
          </div>
          <p v-else class="empty-note">当前节点暂无更多知识片段</p>
        </div>

        <div class="drawer-actions">
          <button type="button" class="btn-secondary" @click="goToResources(false)">查看已有资源</button>
          <button type="button" class="btn-secondary" @click="goToPath(false)">查看相关阶段</button>
          <button type="button" class="btn-primary" @click="goToResources(true)">生成讲解资源</button>
          <button type="button" class="btn-secondary" @click="goToPath(true)">进入路线详情</button>
          <button type="button" class="btn-text" @click="goToQuestions">去题库练习</button>
          <button type="button" class="btn-text" @click="goToTutor">去 AI 辅导</button>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import KnowledgeSphere from '../components/KnowledgeSphere.vue'
import KnowledgeGraph2D from '../components/KnowledgeGraph2D.vue'
import MetricStrip from '../components/ui/MetricStrip.vue'
import { buildResourceRoute } from '../utils/learningContext'

const router = useRouter()
const route = useRoute()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const loading = ref(false)
const materials = ref([])
const knowledgeDocuments = ref([])
const questionCategories = ref([])
const resources = ref([])
const paths = ref([])
const stats = ref({ total_questions: 0, accuracy: 0, subject_stats: {} })
const progresses = ref([])
const selectedCourse = ref(null)
const activeMaterialDetail = ref(null)
const graphNodes = ref([])
const graphLinks = ref([])
const activeNode = ref(null)
const drawerVisible = ref(false)
const graphViewMode = ref('3d')
const nodeInsights = ref([])
const graphAnnotations = ref([])
const annotationSaving = ref(false)
const progressLegend = [
  { key: 'unstarted', label: '未开始', color: '#8a8680' },
  { key: 'weak', label: '需回补', color: '#b39268' },
  { key: 'building', label: '练习中', color: '#6b8fad' },
  { key: 'strong', label: '掌握较好', color: '#6a9a78' }
]

const courseCards = computed(() => {
  const knowledgeCards = knowledgeDocuments.value
    .filter(item => item.status === 'ready')
    .map((item) => ({
      id: `knowledge-${item.id}`,
      kind: 'knowledge',
      documentId: item.id,
      title: item.file_name,
      subject: item.subject,
      summary: `${item.graph_counts?.nodes || 0} 个 AI 图谱节点 / 讯飞知识库`
    }))
  const materialCards = materials.value.map((item) => ({
    id: `material-${item.id}`,
    kind: 'material',
    materialId: item.id,
    title: item.title,
    subject: item.subject,
    summary: `${item.chunk_count || 0} 个知识片段 / ${(item.chapters || []).length} 个章节`
  }))

  const subjectCards = questionCategories.value.map((item) => ({
    id: `subject-${item.subject}`,
    kind: 'subject',
    subject: item.subject,
    title: `${item.subject} 专题图谱`,
    summary: `${item.specializations?.length || 0} 个专题 / ${item.total || 0} 道题`
  }))

  return [...knowledgeCards, ...materialCards, ...subjectCards]
})

const graphSubtitle = computed(() => {
  if (!selectedCourse.value) return '选择课程后会在这里生成立体知识图谱'
  if (selectedCourse.value.kind === 'knowledge') return '来自讯飞文档分析的概念、先修与方法关系，可直接追溯到上传资料'
  if (selectedCourse.value.kind === 'material') {
    return '章节、知识点、练习专题和学习阶段会被映射到同一个知识球体中'
  }
  return '基于题库专题和学习路径生成的系统知识球体'
})

const selectedCourseDescription = computed(() => {
  if (!selectedCourse.value) return '选择课程后会在这里生成对应图谱。'
  if (selectedCourse.value.kind === 'knowledge') return '优先展示 AI 从上传文档中抽取并校验的真实节点与关系。'
  if (selectedCourse.value.kind === 'material') {
    return '优先使用你导入的课程资料来构建章节和知识点，再叠加题库专题与学习路径。'
  }
  return '题库专题 + 路径阶段，可作为尚未导入资料时的起步结构。'
})

const selectedProgressMeta = computed(() => subjectProgressMeta(selectedCourse.value?.subject))
const hotNodes = computed(() => {
  const priority = { weak: 0, building: 1, unstarted: 2, strong: 3 }
  return [...graphNodes.value]
    .filter(item => item.type === 'topic')
    .sort((a, b) => {
      const statusDiff = (priority[a.status] ?? 9) - (priority[b.status] ?? 9)
      if (statusDiff !== 0) return statusDiff
      return Number(b.strength || 0) - Number(a.strength || 0)
    })
    .slice(0, 8)
})

const heroSummary = computed(() => {
  if (!selectedCourse.value) {
    return '点选课程查看知识结构；点开任一知识点，可继续看解释、相关片段，以及下一步去资源、练习或辅导。'
  }
  return graphSubtitle.value
})

const summaryMetrics = computed(() => [
  { label: '课程', value: courseCards.value.length, unit: '' },
  { label: '节点', value: graphNodes.value.length, unit: '' },
  {
    label: '片段',
    value: selectedCourse.value?.chunk_count || activeMaterialDetail.value?.chunk_count || 0,
    unit: ''
  },
  {
    label: '掌握',
    value: selectedCourse.value ? selectedProgressMeta.value.masteryLabel : '—',
    unit: ''
  }
])

const graphFeedbackMeta = computed(() => {
  if (activeNode.value) return activeNode.value
  const rootNode = graphNodes.value.find(item => item.type === 'root')
  if (rootNode) return rootNode
  return {
    resource_count: 0,
    completed_resource_count: 0,
    path_count: 0,
    stage_count: 0,
    stage_labels: [],
    summary: '选择课程后，这里会回写该主题已经沉淀的资源和路径情况。'
  }
})

const annotationMeta = computed(() => resolveNodeAnnotation(activeNode.value))

onMounted(async () => {
  loading.value = true
  try {
    const [materialRes, knowledgeRes, categoryRes, resourceRes, pathRes, statsRes, progressRes] = await Promise.all([
      api.getMaterials(user.value.id, {}),
      api.getKnowledgeDocuments(user.value.id),
      api.getQuestionCategories(),
      api.getUserResources(user.value.id, { limit: 200 }),
      api.getPaths(user.value.id),
      api.getPracticeStatistics(user.value.id),
      api.getLearningProgress(user.value.id)
    ])
    materials.value = materialRes.materials || []
    knowledgeDocuments.value = knowledgeRes.documents || []
    questionCategories.value = categoryRes.categories || []
    resources.value = resourceRes.resources || []
    paths.value = pathRes.paths || []
    stats.value = statsRes || { total_questions: 0, accuracy: 0, subject_stats: {} }
    progresses.value = progressRes || []

    if (courseCards.value.length) {
      const requestedDocumentId = Number(route.query.document_id)
      const requestedSubject = typeof route.query.subject === 'string' ? route.query.subject : ''
      const documentCourse = route.query.document_id
        ? courseCards.value.find(item => item.documentId === requestedDocumentId)
        : null
      const subjectCourse = requestedSubject
        ? courseCards.value.find(item => item.subject === requestedSubject)
        : null
      await selectCourse(documentCourse || subjectCourse || courseCards.value[0])
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('知识图谱加载失败')
  } finally {
    loading.value = false
  }
})

async function selectCourse(course) {
  selectedCourse.value = course
  activeNode.value = null
  drawerVisible.value = false
  nodeInsights.value = []
  await loadGraphAnnotations(course)

  if (course.kind === 'knowledge') {
    try {
      const [detail, graph] = await Promise.all([
        api.getKnowledgeDocument(course.documentId, user.value.id),
        api.getKnowledgeGraph(course.documentId, user.value.id)
      ])
      activeMaterialDetail.value = detail
      buildKnowledgeDocumentGraph(detail, graph)
    } catch (error) {
      console.error(error)
      ElMessage.error('AI 知识图谱加载失败')
    }
    return
  }

  if (course.kind === 'material') {
    try {
      const detail = await api.getMaterialDetail(course.materialId, user.value.id)
      activeMaterialDetail.value = detail
      buildMaterialGraph(detail)
    } catch (error) {
      console.error(error)
      ElMessage.error('课程资料详情加载失败')
    }
    return
  }

  activeMaterialDetail.value = null
  buildSubjectGraph(course.subject)
}

function buildKnowledgeDocumentGraph(detail, graph) {
  const progressMeta = subjectProgressMeta(detail.subject)
  const rootId = `knowledge-root-${detail.id}`
  const nodes = [attachNodeFeedback({
    id: rootId,
    label: detail.analysis?.title || detail.file_name,
    type: 'root',
    description: detail.summary || '由讯飞知识库分析生成的文档知识结构。',
    related: detail.analysis?.concepts || [],
    recommendation: '从核心概念出发，沿关系逐层学习并回到原文分段核对。',
    goal: detail.analysis?.learning_objectives?.join('；') || '掌握文档中的核心知识结构。',
    status: progressMeta.status,
    strength: progressMeta.strength,
    progress_note: progressMeta.summary
  }, detail.subject)]
  const links = []
  const incoming = new Set((graph.edges || []).map(edge => edge.target))
  ;(graph.nodes || []).forEach((item, index) => {
    const node = attachNodeFeedback({
      id: `knowledge-${detail.id}-${item.key}`,
      sourceKey: item.key,
      label: item.label,
      type: index < 5 ? 'topic' : 'chapter',
      description: item.description || `${item.type || 'concept'} · 来自上传资料`,
      related: [detail.subject, item.type || 'concept'],
      recommendation: '查看关联概念，再到 AI 辅导中追问原文依据。',
      goal: item.description || '理解该概念与上下游节点的关系。',
      status: nodeStatusByIndex(progressMeta, index),
      strength: Math.max(.35, Number(item.importance || .5)),
      progress_note: `讯飞知识图谱节点 · ${item.type || 'concept'}`
    }, detail.subject)
    nodes.push(node)
    if (!incoming.has(item.key)) links.push({ source: rootId, target: node.id, color: '#9c7c58' })
  })
  const byKey = new Map(nodes.filter(node => node.sourceKey).map(node => [node.sourceKey, node.id]))
  ;(graph.edges || []).forEach(edge => {
    if (byKey.has(edge.source) && byKey.has(edge.target)) {
      links.push({ source: byKey.get(edge.source), target: byKey.get(edge.target), color: '#3d6b4f', label: edge.label || edge.relation })
    }
  })
  graphNodes.value = applyPersistedNodeAnnotations(nodes)
  graphLinks.value = applyPersistedLinkAnnotations(links)
}

function buildMaterialGraph(detail) {
  const categoryMeta = questionCategories.value.find(item => item.subject === detail.subject)
  const matchedPath = paths.value.find(item => item.subject === detail.subject)
  const progressMeta = subjectProgressMeta(detail.subject)
  const nodes = []
  const links = []
  const rootId = `root-${detail.id}`

  nodes.push(attachNodeFeedback({
    id: rootId,
    label: detail.title,
    type: 'root',
    description: `${detail.subject} 的核心课程节点，汇聚章节、知识点、题库专题和学习阶段。`,
    related: detail.knowledge_points || [],
    recommendation: '先看课程核心结构，再顺着章节节点逐层展开。',
    goal: '把导入资料与练习专题连接起来，形成完整的知识地图。',
    status: progressMeta.status,
    strength: progressMeta.strength,
    progress_note: progressMeta.summary
  }, detail.subject))

  const chapterNodes = (detail.chapters || []).slice(0, 6).map((chapter, index) => attachNodeFeedback({
    id: `chapter-${detail.id}-${index}`,
    label: chapter.title || `章节 ${index + 1}`,
    type: 'chapter',
    description: chapter.summary || chapter.title || '—',
    related: (detail.knowledge_points || []).slice(index * 3, index * 3 + 4),
    recommendation: '先读章节，再用右侧知识点和资源入口补充。',
    goal: '完成一个章节后，再进入对应练习专题检验理解。',
    status: nodeStatusByIndex(progressMeta, index),
    strength: nodeStrengthByIndex(progressMeta, index),
    progress_note: progressMeta.summary
  }, detail.subject))

  chapterNodes.forEach((node) => {
    nodes.push(node)
    links.push({ source: rootId, target: node.id, color: '#6b8fad' })
  })

  ;(detail.knowledge_points || []).slice(0, 16).forEach((point, index) => {
    const ownerChapter = chapterNodes[index % Math.max(chapterNodes.length, 1)]
    const chunk = (detail.chunks || [])[index % Math.max((detail.chunks || []).length, 1)]
    const node = attachNodeFeedback({
      id: `topic-${detail.id}-${index}`,
      label: point,
      type: 'topic',
      description: chunk?.chapter_title ? `来自 ${chunk.chapter_title} 的重点知识点。` : '当前课程中的重点知识点。',
      related: chunk?.keywords || detail.knowledge_points || [],
      recommendation: '查看片段或去练习',
      goal: chunk?.content ? chunk.content.slice(0, 120) : '打开知识片段后继续阅读上下文。',
      status: nodeStatusByIndex(progressMeta, index + 1),
      strength: nodeStrengthByIndex(progressMeta, index + 1),
      progress_note: topicProgressNote(progressMeta, point)
    }, detail.subject)
    nodes.push(node)
    if (ownerChapter) links.push({ source: ownerChapter.id, target: node.id, color: '#6a9a78' })
  })

  ;(categoryMeta?.specializations || []).slice(0, 5).forEach((spec, index) => {
    const specMeta = specializationProgressMeta(detail.subject, spec, index)
    const node = attachNodeFeedback({
      id: `practice-${detail.subject}-${index}`,
      label: spec.name,
      type: 'practice',
      description: `${detail.subject} 题库中的专题练习方向，目前共有 ${spec.total} 道相关题。`,
      related: [detail.subject, spec.name, '题库练习'],
      recommendation: specMeta.recommendation,
      goal: '做题后回到图谱，检查哪些知识点仍然薄弱。',
      status: specMeta.status,
      strength: specMeta.strength,
      progress_note: specMeta.note
    }, detail.subject)
    nodes.push(node)
    links.push({ source: rootId, target: node.id, color: '#b39268' })
  })

  ;(matchedPath?.stages || []).slice(0, 4).forEach((stage, index) => {
    const node = attachNodeFeedback({
      id: `path-${detail.subject}-${index}`,
      label: stage.name || `阶段 ${index + 1}`,
      type: 'path',
      description: stage.goals?.[0] || '当前学习路径中的一个推进阶段。',
      related: stage.topics || [],
      recommendation: '按照路径阶段去安排学习节奏，会比零散刷题更稳。',
      goal: `预计 ${stage.estimated_hours || 0} 小时，可结合右侧入口生成资源。`,
      status: index === 0 ? progressMeta.status : 'building',
      strength: index === 0 ? progressMeta.strength : Math.max(0.45, progressMeta.strength - index * 0.08),
      progress_note: progressMeta.hasPractice ? '结合当前做题进度安排阶段推进' : '暂无做题记录，按推荐阶段起步'
    }, detail.subject)
    nodes.push(node)
    links.push({ source: rootId, target: node.id, color: '#8a8fb0' })
  })

  graphNodes.value = applyPersistedNodeAnnotations(nodes)
  graphLinks.value = applyPersistedLinkAnnotations(links)
}

function buildSubjectGraph(subject) {
  const categoryMeta = questionCategories.value.find(item => item.subject === subject)
  const matchedPath = paths.value.find(item => item.subject === subject)
  const progressMeta = subjectProgressMeta(subject)
  const nodes = []
  const links = []
  const rootId = `root-${subject}`

  nodes.push(attachNodeFeedback({
    id: rootId,
    label: `${subject} 核心知识`,
    type: 'root',
    description: subject,
    related: (categoryMeta?.specializations || []).map(item => item.name),
    recommendation: '先按专题了解知识分布，再到题库或资源中心深挖。',
    goal: '如果你还没有导入课程资料，这个图谱可以作为起步结构。',
    status: progressMeta.status,
    strength: progressMeta.strength,
    progress_note: progressMeta.summary
  }, subject))

  ;(categoryMeta?.specializations || []).slice(0, 8).forEach((spec, index) => {
    const specMeta = specializationProgressMeta(subject, spec, index)
    const chapterNode = attachNodeFeedback({
      id: `chapter-${subject}-${index}`,
      label: spec.name,
      type: 'chapter',
      description: `${subject} 的重点专题之一，包含 ${spec.total} 道相关题目。`,
      related: [subject, `${spec.easy} 简单`, `${spec.medium} 中等`, `${spec.hard} 困难`],
      recommendation: specMeta.recommendation,
      goal: '建立专题到题目的映射关系。',
      status: specMeta.status,
      strength: specMeta.strength,
      progress_note: specMeta.note
    }, subject)
    nodes.push(chapterNode)
    links.push({ source: rootId, target: chapterNode.id, color: '#6b8fad' })

    const topicNode = attachNodeFeedback({
      id: `topic-${subject}-${index}`,
      label: `${spec.name} 高频知识点`,
      type: 'topic',
      description: `这是从 ${spec.name} 专题中提炼出的高频知识簇。`,
      related: [spec.name, `${spec.total} 道题`, '题库专项'],
      recommendation: specMeta.recommendation,
      goal: '掌握这个知识簇后，再完成一次专题刷题。',
      status: specMeta.status,
      strength: specMeta.strength,
      progress_note: specMeta.note
    }, subject)
    nodes.push(topicNode)
    links.push({ source: chapterNode.id, target: topicNode.id, color: '#6a9a78' })
  })

  ;(categoryMeta?.specializations || []).slice(0, 4).forEach((spec, index) => {
    const specMeta = specializationProgressMeta(subject, spec, index)
    const node = attachNodeFeedback({
      id: `practice-${subject}-${index}`,
      label: `${spec.name} 专题练习`,
      type: 'practice',
      description: spec.name,
      related: [spec.name, `${spec.total} 道题`, '专项训练'],
      recommendation: specMeta.recommendation,
      goal: '把知识点理解和做题反馈真正串起来。',
      status: specMeta.status,
      strength: specMeta.strength,
      progress_note: specMeta.note
    }, subject)
    nodes.push(node)
    links.push({ source: rootId, target: node.id, color: '#b39268' })
  })

  ;(matchedPath?.stages || []).slice(0, 4).forEach((stage, index) => {
    const node = attachNodeFeedback({
      id: `path-${subject}-${index}`,
      label: stage.name || `阶段 ${index + 1}`,
      type: 'path',
      description: stage.goals?.[0] || '当前学习路径中的一个推进阶段。',
      related: stage.topics || [],
      recommendation: '把专题图谱和路径阶段一起看，会更容易安排学习顺序。',
      goal: `预计 ${stage.estimated_hours || 0} 小时完成这一阶段。`,
      status: index === 0 ? progressMeta.status : 'building',
      strength: index === 0 ? progressMeta.strength : Math.max(0.45, progressMeta.strength - index * 0.08),
      progress_note: progressMeta.hasPractice ? '路径根据当前练习数据继续推进' : '暂无练习记录，先按推荐路径起步'
    }, subject)
    nodes.push(node)
    links.push({ source: rootId, target: node.id, color: '#8a8fb0' })
  })

  graphNodes.value = applyPersistedNodeAnnotations(nodes)
  graphLinks.value = applyPersistedLinkAnnotations(links)
}

async function loadGraphAnnotations(course) {
  graphAnnotations.value = []
  if (!user.value.id || !course?.id) return
  try {
    const data = await api.getKnowledgeGraphAnnotations(user.value.id, String(course.id))
    graphAnnotations.value = data.items || []
  } catch {
    graphAnnotations.value = []
  }
}

function nodeAnnotationKey(node) {
  return String(node?.annotation_key || node?.sourceKey || node?.id || '')
}

function linkAnnotationKey(link) {
  return String(link?.annotation_key || `${link?.source || ''}->${link?.target || ''}`)
}

function defaultNodeAnnotation(node) {
  const course = selectedCourse.value
  if (course?.kind === 'knowledge') {
    return { source: `讯飞知识库 · ${course.title}`, confidence: 0.86, review_status: 'pending_review' }
  }
  if (course?.kind === 'material') {
    return { source: `课程资料 · ${course.title}`, confidence: 0.8, review_status: 'pending_review' }
  }
  if (node?.type === 'path') {
    return { source: '学习路径与完成记录', confidence: 0.78, review_status: 'approved' }
  }
  if (node?.type === 'practice') {
    return { source: '题库专题与练习记录', confidence: 0.8, review_status: 'approved' }
  }
  return { source: '系统题库知识结构', confidence: 0.72, review_status: 'pending_review' }
}

function persistedAnnotation(entryKey, entryType = 'node') {
  return graphAnnotations.value.find(item => item.entry_type === entryType && String(item.entry_key) === String(entryKey)) || null
}

function resolveNodeAnnotation(node) {
  const defaults = defaultNodeAnnotation(node)
  const annotation = persistedAnnotation(nodeAnnotationKey(node))
  return {
    source: annotation?.source || node?.source || defaults.source,
    confidence: Number(annotation?.confidence ?? node?.confidence ?? defaults.confidence),
    review_status: annotation?.review_status || node?.review_status || defaults.review_status,
    payload: annotation?.payload || {}
  }
}

function applyPersistedNodeAnnotations(nodes) {
  return nodes.map((node) => {
    const annotation = persistedAnnotation(nodeAnnotationKey(node))
    const payload = annotation?.payload || {}
    const defaults = defaultNodeAnnotation(node)
    return {
      ...node,
      annotation_key: nodeAnnotationKey(node),
      description: typeof payload.description === 'string' && payload.description.trim() ? payload.description.trim() : node.description,
      related: Array.isArray(payload.related) && payload.related.length ? payload.related : node.related,
      source: annotation?.source || node.source || defaults.source,
      confidence: Number(annotation?.confidence ?? node.confidence ?? defaults.confidence),
      review_status: annotation?.review_status || node.review_status || defaults.review_status
    }
  })
}

function applyPersistedLinkAnnotations(links) {
  return links.map((link) => {
    const annotation = persistedAnnotation(linkAnnotationKey(link), 'relation')
    return annotation
      ? { ...link, label: annotation.payload?.label || link.label, source: annotation.source, confidence: annotation.confidence, review_status: annotation.review_status }
      : { ...link, annotation_key: linkAnnotationKey(link) }
  })
}

function annotationReviewText(status) {
  return ({ approved: '已确认', pending_review: '待确认', rejected: '已忽略' })[status] || '待确认'
}

function annotationReviewTagType(status) {
  return ({ approved: 'success', pending_review: 'warning', rejected: 'info' })[status] || 'warning'
}

async function saveActiveNodeAnnotation() {
  if (!activeNode.value || !selectedCourse.value || annotationSaving.value) return
  annotationSaving.value = true
  try {
    const meta = annotationMeta.value
    const saved = await api.saveKnowledgeGraphAnnotation(user.value.id, {
      course_key: String(selectedCourse.value.id),
      entry_key: nodeAnnotationKey(activeNode.value),
      entry_type: 'node',
      source: meta.source,
      confidence: meta.confidence,
      review_status: 'approved',
      payload: {
        description: activeNode.value.description || '',
        related: activeNode.value.related || [],
        label: activeNode.value.label || ''
      }
    })
    graphAnnotations.value = [
      saved,
      ...graphAnnotations.value.filter(item => !(item.entry_type === 'node' && String(item.entry_key) === String(saved.entry_key)))
    ]
    graphNodes.value = applyPersistedNodeAnnotations(graphNodes.value)
    activeNode.value = graphNodes.value.find(item => item.id === activeNode.value?.id) || activeNode.value
    ElMessage.success('已确认该节点的图谱依据')
  } catch (error) {
    console.error(error)
  } finally {
    annotationSaving.value = false
  }
}

async function handleNodeSelect(node) {
  activeNode.value = node
  drawerVisible.value = true
  nodeInsights.value = []
  try {
    const result = await api.searchKnowledge({
      user_id: user.value.id,
      query: node.label,
      subject: selectedCourse.value?.subject,
      top_n: 3
    })
    nodeInsights.value = (result.results || []).map((item, index) => ({
      ...item,
      chunk_id: item.chunk_id || item.citation?.source_key || `${item.citation?.document_id || node.id}-${item.citation?.chunk_index ?? index}`
    }))
  } catch (error) {
    nodeInsights.value = []
  }
}

function nodeCountByType(type) {
  return graphNodes.value.filter(item => item.type === type).length
}

function nodeTypeText(type) {
  const map = {
    root: '课程核心',
    chapter: '章节结构',
    topic: '知识点',
    practice: '练习专题',
    path: '学习阶段'
  }
  return map[type] || '节点'
}

function progressText(status) {
  const map = {
    unstarted: '未开始',
    weak: '需回补',
    building: '练习中',
    strong: '掌握较好'
  }
  return map[status] || '待学习'
}

function progressTagType(status) {
  const map = {
    unstarted: 'info',
    weak: 'warning',
    building: 'primary',
    strong: 'success'
  }
  return map[status] || 'info'
}

function nodeTagType(type) {
  const map = {
    root: 'primary',
    chapter: 'success',
    topic: 'info',
    practice: 'warning',
    path: 'info'
  }
  return map[type] || 'info'
}

function activeTopicLabel() {
  return activeNode.value?.label || selectedCourse.value?.subject || '当前主题'
}

function activeCategoryLabel() {
  const label = activeNode.value?.label || ''
  return label.replace(/高频知识点|专题练习|专题图谱|核心知识/g, '').trim()
}

function normalizeText(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/[()（）【】\[\]《》"'`]/g, ' ')
    .replace(/高频知识点|专题练习|专题图谱|核心知识|学习阶段|阶段|课程/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function uniqueTexts(list) {
  return [...new Set(list.filter(Boolean))]
}

function resourceMatchTargets(resource, subject, targets) {
  if (subject && resource.subject && resource.subject !== subject) return false
  if (!targets.length) return subject ? resource.subject === subject : true
  const bucket = normalizeText([
    resource.title,
    resource.topic,
    resource.subject,
    ...(Array.isArray(resource.tags) ? resource.tags : [])
  ].join(' '))
  return targets.some(target => target && bucket.includes(target))
}

function stageMatchTargets(stage, targets) {
  const bucket = normalizeText([
    stage.name,
    ...(Array.isArray(stage.topics) ? stage.topics : []),
    ...(Array.isArray(stage.goals) ? stage.goals : []),
    ...(Array.isArray(stage.resources) ? stage.resources : [])
  ].join(' '))
  return targets.some(target => target && bucket.includes(target))
}

function parseTimestamp(value) {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

function pickLatestEvent(resourceCandidates, pathCandidates) {
  const normalized = [
    ...resourceCandidates
      .map((item) => {
        const timestamp = parseTimestamp(item.completed_at || item.created_at)
        if (!timestamp) return null
        return {
          kind: 'resource',
          timestamp,
          title: item.title || item.topic || '学习资源',
          description: `${item.subject || '综合'} · ${item.topic || typeText(item.resource_type)}`
        }
      })
      .filter(Boolean),
    ...pathCandidates
      .map((item) => {
        const timestamp = parseTimestamp(item.updated_at || item.created_at)
        if (!timestamp) return null
        return {
          kind: 'path',
          timestamp,
          title: item.title || `${item.subject || '综合'} 学习路径`,
          description: item.highlight_stage || `当前共 ${item.stage_total || 0} 个阶段`
        }
      })
      .filter(Boolean)
  ]

  return normalized.sort((a, b) => b.timestamp.getTime() - a.timestamp.getTime())[0] || null
}

function buildFeedbackMeta(node, subject) {
  const relatedTargets = Array.isArray(node.related) ? node.related : []
  const targets = uniqueTexts([
    normalizeText(node.label),
    ...relatedTargets.map(normalizeText)
  ]).filter(item => item.length >= 2)
  const subjectResources = resources.value.filter(item => !subject || !item.subject || item.subject === subject)
  const matchedResources = node.type === 'root'
    ? subjectResources
    : subjectResources.filter(item => resourceMatchTargets(item, subject, targets))
  const completedResources = matchedResources.filter(item => item.learning_status === 'completed')
  const subjectPaths = paths.value.filter(item => !subject || item.subject === subject)
  const matchedStages = []
  const matchedPathIds = new Set()
  const matchedPaths = []

  subjectPaths.forEach((path, pathIndex) => {
    const stages = Array.isArray(path.stages) ? path.stages : []
    const pathMatched = node.type === 'root'
      ? stages.length > 0
      : stages.some(stage => stageMatchTargets(stage, targets))
    if (pathMatched) {
      matchedPathIds.add(path.id || `${subject || 'path'}-${pathIndex}`)
      matchedPaths.push({
        ...path,
        stage_total: stages.length,
        highlight_stage: stages.find(stage => node.type === 'root' || stageMatchTargets(stage, targets))?.name || ''
      })
    }
    stages.forEach((stage, stageIndex) => {
      if (node.type === 'root' || stageMatchTargets(stage, targets)) {
        matchedStages.push({
          label: `${path.title || subject || '学习路径'} · ${stage.name || `阶段 ${stageIndex + 1}`}`,
          path_id: path.id || '',
          stage_index: stageIndex + 1,
          stage_name: stage.name || `阶段 ${stageIndex + 1}`
        })
      }
    })
  })

  const stageRefs = matchedStages.filter((item, index, list) => {
    return list.findIndex(ref => ref.path_id === item.path_id && ref.stage_index === item.stage_index) === index
  })
  const stageLabels = stageRefs.map(item => item.label)
  const resourceCount = matchedResources.length
  const completedCount = completedResources.length
  const pathCount = matchedPathIds.size
  const stageCount = stageLabels.length
  const latestEvent = pickLatestEvent(matchedResources, matchedPaths)

  let summary = '当前节点尚未沉淀专属资源，可直接生成第一份讲解或专项路径。'
  if (resourceCount || pathCount) {
    summary = `该节点已沉淀 ${resourceCount} 份资源`
    if (completedCount) summary += `，其中 ${completedCount} 份已学完`
    summary += `；已纳入 ${pathCount} 条学习路径`
    if (stageCount) summary += `，命中 ${stageCount} 个阶段`
  }

  return {
    resource_count: resourceCount,
    completed_resource_count: completedCount,
    path_count: pathCount,
    stage_count: stageCount,
    stage_labels: stageLabels,
    stage_refs: stageRefs,
    latest_event: latestEvent,
    feedback_summary: summary,
    summary
  }
}

function attachNodeFeedback(node, subject) {
  const feedback = buildFeedbackMeta(node, subject)
  const next = {
    ...node,
    ...feedback
  }
  if (next.status === 'unstarted' && (feedback.resource_count > 0 || feedback.path_count > 0)) {
    next.status = 'building'
  }
  if (next.status === 'building' && feedback.completed_resource_count >= 2) {
    next.status = 'strong'
  }
  next.strength = Math.min(
    0.99,
    Math.max(
      0.24,
      Number(next.strength || 0.3) +
      Math.min(0.08, feedback.resource_count * 0.02) +
      Math.min(0.1, feedback.completed_resource_count * 0.04) +
      Math.min(0.06, feedback.path_count * 0.03)
    )
  )
  const annotation = defaultNodeAnnotation(next)
  next.annotation_key = nodeAnnotationKey(next)
  next.source = next.source || annotation.source
  next.confidence = Number(next.confidence ?? annotation.confidence)
  next.review_status = next.review_status || annotation.review_status
  return next
}

function goToResources(autoGenerate = false) {
  router.push(buildResourceRoute({
    source: 'knowledge-graph',
    subject: selectedCourse.value?.subject || '',
    topic: activeTopicLabel(),
    stageName: activeNode.value?.type === 'path' ? activeNode.value?.label || '' : '',
    type: activeNode.value?.type === 'practice' ? 'practice_questions' : activeNode.value?.type === 'path' ? 'mind_map' : 'lecture_doc',
    autoGenerate
  }))
}

function goToPath(autoGenerate = false) {
  router.push({
    path: '/learn',
    query: {
      source: 'knowledge-graph',
      subject: selectedCourse.value?.subject || '',
      topic: activeTopicLabel(),
      auto_generate: autoGenerate ? '1' : '0'
    }
  })
}

function goToPathStage(stageRef) {
  if (!stageRef) return
  router.push({
    path: '/learn',
    query: {
      source: 'knowledge-graph',
      subject: selectedCourse.value?.subject || '',
      topic: activeTopicLabel(),
      path_id: stageRef.path_id || '',
      stage_index: String(stageRef.stage_index || 1),
      stage_name: stageRef.stage_name || '',
      auto_generate: '0'
    }
  })
}

function goToQuestions() {
  router.push({
    path: '/practice-center',
    query: {
      tab: 'bank',
      subject: selectedCourse.value?.subject || '',
      category: activeCategoryLabel()
    }
  })
}

function goToTutor() {
  router.push({
    path: '/tutor',
    query: {
      subject: selectedCourse.value?.subject || '',
      context: activeNode.value?.progress_note || activeNode.value?.description || '',
      prompt: `请围绕“${activeTopicLabel()}”帮我做一次分步骤讲解，并告诉我应该先补哪一块。`
    }
  })
}

function typeText(type) {
  const map = {
    lecture_doc: '讲解文档',
    practice_questions: '专项练习',
    code_example: '代码示例',
    mind_map: '思维导图',
    animation_script: '动画分镜'
  }
  return map[type] || '学习资源'
}

function formatRelativeTime(value) {
  const date = value instanceof Date ? value : parseTimestamp(value)
  if (!date) return '时间未知'
  const diff = Date.now() - date.getTime()
  const minute = 60 * 1000
  const hour = 60 * minute
  const day = 24 * hour
  if (diff < minute) return '刚刚'
  if (diff < hour) return `${Math.floor(diff / minute)} 分钟前`
  if (diff < day) return `${Math.floor(diff / hour)} 小时前`
  if (diff < day * 7) return `${Math.floor(diff / day)} 天前`
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function parseWeakPoints(raw) {
  if (Array.isArray(raw)) return raw
  if (!raw) return []
  try {
    return JSON.parse(raw)
  } catch {
    return String(raw)
      .split(/[，,；;\n]/)
      .map(item => item.trim())
      .filter(Boolean)
  }
}

function subjectProgressMeta(subject) {
  const progress = progresses.value.find(item => item.subject === subject)
  const subjectStats = stats.value.subject_stats?.[subject] || {}
  const total = Number(progress?.total_questions ?? subjectStats.total ?? 0) || 0
  const accuracy = Number(
    progress?.accuracy_rate != null
      ? progress.accuracy_rate * 100
      : subjectStats.accuracy ?? 0
  ) || 0
  const weakPoints = parseWeakPoints(progress?.weak_points)
  let status = 'unstarted'
  let masteryLabel = '推荐起步'
  let strength = 0.22
  if (total > 0) {
    if (accuracy >= 80) {
      status = 'strong'
      masteryLabel = '掌握较好'
      strength = 0.95
    } else if (accuracy >= 60) {
      status = 'building'
      masteryLabel = '持续巩固'
      strength = 0.72
    } else {
      status = 'weak'
      masteryLabel = '需补'
      strength = 0.46
    }
  }
  const summary = total > 0
    ? `已练 ${total} 题，当前正确率 ${accuracy.toFixed(1)}%`
    : '暂无做题记录，将使用系统推荐路线作为默认起点'
  return {
    subject,
    hasPractice: total > 0,
    total,
    accuracy,
    weakPoints,
    status,
    strength,
    masteryLabel,
    summary
  }
}

function specializationProgressMeta(subject, spec, index) {
  const meta = subjectProgressMeta(subject)
  const weakPool = meta.weakPoints.join(' ')
  const matchedWeak = spec?.name && weakPool.includes(spec.name)
  let status = meta.status
  let strength = Math.max(0.24, meta.strength - index * 0.05)
  let recommendation = '练此专题'
  let note = meta.summary
  if (!meta.hasPractice) {
    status = index < 2 ? 'building' : 'unstarted'
    strength = index < 2 ? 0.58 : 0.28
    recommendation = '尚未练习，可先练此专题'
    note = `未练习 · ${spec.name}`
  } else if (matchedWeak || meta.accuracy < 60) {
    status = 'weak'
    strength = Math.min(strength, 0.48)
    recommendation = `优先练：${spec.name}`
    note = `正确率 ${meta.accuracy.toFixed(0)}% · 需补`
  } else if (meta.accuracy >= 80 && index < 2) {
    status = 'strong'
    strength = Math.max(strength, 0.88)
    recommendation = `提高难度 · ${spec.name}`
    note = `已具备较好基础，可继续进阶训练`
  } else {
    status = 'building'
    recommendation = `继续练：${spec.name}`
    note = `正确率稳定`
  }
  return { status, strength, recommendation, note }
}

function nodeStatusByIndex(meta, index) {
  if (!meta.hasPractice) return index < 2 ? 'building' : 'unstarted'
  if (meta.accuracy < 60) return index % 3 === 0 ? 'weak' : 'building'
  if (meta.accuracy >= 80) return index % 4 === 0 ? 'strong' : 'building'
  return 'building'
}

function nodeStrengthByIndex(meta, index) {
  const base = meta.hasPractice ? meta.strength : 0.34
  return Math.max(0.25, Math.min(0.98, base - (index % 4) * 0.06 + (meta.hasPractice ? 0.06 : 0)))
}

function topicProgressNote(meta, point) {
  if (!meta.hasPractice) return `未练习 · ${point}`
  if (meta.accuracy < 60) return `正确率偏低 · ${point}`
  if (meta.accuracy >= 80) return `你在该科目已有较好基础，可以把 ${point} 往综合应用延伸`
  return `继续练 · ${point}`
}
</script>

<style scoped>
.graph-hero {
  display: grid;
  gap: 16px;
}

.hero-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: start;
}

.hero-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.hero-copy h2 {
  margin: 0;
  font-size: 1.35rem;
  letter-spacing: -0.02em;
  color: var(--ink-strong);
}

.hero-summary {
  margin: 8px 0 0;
  color: var(--color-muted);
  line-height: 1.7;
  max-width: 64ch;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
  align-items: center;
}

.block-head {
  margin-bottom: 14px;
}

.block-head h3,
.panel-block h3 {
  margin: 0;
  font-size: 1rem;
  color: var(--ink-strong);
}

.sub {
  margin: 4px 0 0;
  color: var(--color-muted);
  font-size: 13px;
}

.course-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 10px;
}

.course-chip {
  padding: 14px 14px 16px;
  text-align: left;
  cursor: pointer;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  font: inherit;
  transition: border-color 0.16s ease, background 0.16s ease, transform 0.16s ease;
}

.course-chip:hover,
.course-chip.active {
  border-color: var(--line-strong);
  background: var(--brand-tint);
  transform: translateY(-1px);
}

.course-chip.active {
  box-shadow: inset 0 0 0 1px var(--line-strong);
}

.course-chip strong {
  display: block;
  font-size: 14px;
  color: var(--ink-strong);
  line-height: 1.4;
}

.course-chip span {
  display: block;
  margin-top: 6px;
  color: var(--accent-600);
  font-size: 12px;
}

.course-chip small {
  display: block;
  margin-top: 6px;
  color: var(--color-muted);
  line-height: 1.55;
  font-size: 12px;
}

.graph-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 300px);
  gap: 16px;
  align-items: start;
}

.graph-stage {
  min-height: 620px;
  padding: 0 !important;
  overflow: hidden;
}

.graph-view-switch {
  position: relative;
  z-index: 3;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--line-default);
  background: var(--surface-strong);
  color: var(--ink-strong);
  font-size: 0.84rem;
  font-weight: 700;
}

.graph-view-switch > div { display: inline-flex; padding: 3px; border: 1px solid var(--line-default); border-radius: var(--radius-pill); background: var(--surface-muted); }
.graph-view-switch button { min-height: 29px; padding: 0 10px; border: 0; border-radius: var(--radius-pill); background: transparent; color: var(--ink-soft); cursor: pointer; font-size: 0.75rem; }
.graph-view-switch button.active { background: var(--surface-strong); color: var(--brand-700); box-shadow: var(--glass-highlight-soft); }

.insight-panel {
  display: grid;
  gap: 18px;
  align-content: start;
}

.panel-block .course-title {
  display: block;
  margin: 8px 0 6px;
  font-size: 15px;
  color: var(--ink-strong);
  line-height: 1.45;
}

.insight-copy {
  margin: 0 0 10px;
  color: var(--color-muted);
  line-height: 1.7;
  font-size: 13px;
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.structure-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.structure-item {
  display: grid;
  gap: 4px;
  padding: 12px;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.structure-item span {
  color: var(--color-muted);
  font-size: 12px;
}

.structure-item strong {
  font-size: 1.15rem;
  color: var(--ink-strong);
  font-variant-numeric: tabular-nums;
}

.mastery-head {
  display: grid;
  gap: 4px;
  margin-bottom: 10px;
}

.mastery-head strong {
  font-size: 15px;
  color: var(--ink-strong);
}

.mastery-head span {
  color: var(--color-muted);
  line-height: 1.6;
  font-size: 13px;
}

.progress-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.progress-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border-radius: var(--radius-pill);
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  font-size: 12px;
  color: var(--color-muted);
}

.progress-pill i {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.hot-chip {
  display: inline-flex;
  align-items: center;
  min-height: 28px;
  padding: 0 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--surface-muted);
  color: var(--ink-default);
  font: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.hot-chip:hover {
  border-color: var(--line-strong);
  background: var(--brand-tint);
}

.empty-note {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.6;
}

.soft-links {
  display: grid;
  gap: 8px;
}

.soft-link {
  display: grid;
  gap: 2px;
  width: 100%;
  padding: 10px 12px;
  text-align: left;
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  background: var(--surface-muted);
  cursor: pointer;
  font: inherit;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.soft-link:hover:not(:disabled) {
  border-color: var(--line-strong);
  background: var(--brand-tint);
}

.soft-link:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.soft-link strong {
  color: var(--ink-strong);
  font-size: 13px;
}

.soft-link span {
  color: var(--color-muted);
  font-size: 12px;
}

.empty-card {
  padding: 28px 20px;
}

.empty-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  margin-top: 8px;
}

.drawer-header {
  padding: 16px;
  margin-bottom: 16px;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.drawer-header h3 {
  margin: 12px 0 8px;
  font-size: 1.15rem;
  color: var(--ink-strong);
}

.drawer-header p {
  margin: 0;
  color: var(--ink-default);
  line-height: 1.7;
  font-size: 13px;
}

.section-label {
  display: block;
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 12px;
}

.drawer-section {
  display: grid;
  gap: 8px;
  margin-bottom: 16px;
}

.insight-list {
  display: grid;
  gap: 10px;
}

.insight-card {
  padding: 14px;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.insight-card strong {
  display: block;
  font-size: 14px;
  color: var(--ink-strong);
}

.insight-card p {
  margin: 8px 0 0;
  color: var(--ink-default);
  line-height: 1.7;
  font-size: 13px;
}

.annotation-card {
  display: grid;
  gap: 9px;
  padding: 13px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.annotation-row {
  display: grid;
  grid-template-columns: 54px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
}

.annotation-row span {
  color: var(--color-muted);
  font-size: 12px;
}

.annotation-row strong {
  min-width: 0;
  overflow: hidden;
  color: var(--ink-strong);
  font-size: 12px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.annotation-card p {
  margin: 0;
  color: var(--color-muted);
  font-size: 12px;
  line-height: 1.6;
}

.annotation-card :deep(.el-button) {
  justify-self: start;
}

.progress-note {
  margin-top: 10px;
}

.drawer-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

@media (max-width: 1100px) {
  .hero-main {
    grid-template-columns: 1fr;
  }

  .hero-actions {
    justify-content: flex-start;
  }

  .graph-layout {
    grid-template-columns: 1fr;
  }

  .graph-stage {
    min-height: 480px;
    order: -1;
  }
}

@media (max-width: 760px) {
  .course-strip {
    grid-template-columns: 1fr;
  }

  .structure-grid {
    grid-template-columns: 1fr 1fr;
  }

  .drawer-actions {
    flex-direction: column;
  }

  .drawer-actions .btn-primary,
  .drawer-actions .btn-secondary,
  .drawer-actions .btn-text {
    width: 100%;
  }
}
</style>
