<template>
  <el-dialog
    :model-value="modelValue"
    :title="resource?.title || '资源详情'"
    :width="dialogWidth"
    top="4vh"
    destroy-on-close
    @update:model-value="$emit('update:modelValue', $event)"
    @closed="onClosed"
  >
    <div v-if="resource" class="detail-body" v-loading="loadingDetail">
      <div class="detail-meta">
        <el-tag :type="typeMeta(resource.resource_type).tag" size="small" effect="plain">
          {{ typeMeta(resource.resource_type).label }}
        </el-tag>
        <el-tag :type="DIFF_MAP[resource.difficulty]" size="small" effect="plain">
          {{ DIFF_TEXT[resource.difficulty] || resource.difficulty }}
        </el-tag>
        <span>{{ resource.subject || '综合' }}</span>
        <span v-if="resource.topic">{{ resource.topic }}</span>
        <span>{{ resource.estimated_minutes || 5 }} 分钟</span>
      </div>

      <div class="detail-actions">
        <button
          type="button"
          class="btn-secondary"
          @click="copyContent"
        >{{ resource.resource_type === 'code_example' ? '复制代码' : '复制内容' }}</button>
        <button type="button" class="btn-secondary" @click="downloadContent">下载 Markdown</button>
        <button
          v-if="resource.resource_type === 'code_example'"
          type="button"
          class="btn-text"
          @click="codeGuideVisible = !codeGuideVisible"
        >查看运行说明</button>
        <template v-if="resource.resource_type === 'mind_map'">
          <button type="button" class="btn-text" @click="toggleMindMap">{{ mindMapExpanded ? '收起结构' : '展开结构' }}</button>
          <button type="button" class="btn-text" @click="relatedKnowledgeVisible = !relatedKnowledgeVisible">查看关联知识</button>
          <button type="button" class="btn-text" @click="openKnowledgeDetail">查看知识详解</button>
          <button type="button" class="btn-text" @click="openKnowledgeExploration">查看知识探索树</button>
          <button type="button" class="btn-text" @click="openKnowledgeGraph">查看知识图谱</button>
        </template>
        <button type="button" class="btn-text" @click="detailTab = 'citations'">查看引用来源</button>
        <button type="button" class="btn-text" @click="toggleFavorite">{{ resource.is_favorited ? '取消收藏' : '收藏' }}</button>
        <button type="button" class="btn-text" @click="addResourceToReview">加入复盘</button>
        <template v-if="resource.resource_type === 'presentation_deck'">
          <button type="button" class="btn-secondary" @click="presentationFullscreen = true">放大预览</button>
          <button type="button" class="btn-primary" @click="downloadPresentation">下载 PPT</button>
        </template>
        <button type="button" class="btn-text danger" @click="removeResource">删除</button>
      </div>

      <section v-if="relatedKnowledgeVisible" class="related-knowledge-panel">
        <div>
          <span>关联知识点</span>
          <strong>{{ relatedKnowledgePoints.join('、') || resource.topic || '当前主题' }}</strong>
        </div>
        <p>可继续查看知识详解、探索树或课程知识图谱。</p>
      </section>

      <div v-if="needsSourceReview" class="source-review-notice" role="status">
        <strong>这份内容没有可核对的课程原文</strong>
        <p>Lite 适合整理与讲解，但不能作为数学定义、公式和结论的最终事实来源。涉及关键结论时请结合教材核对；导入课程资料后重新生成可获得带引用版本。</p>
      </div>

      <el-tabs v-model="detailTab" class="detail-tabs">
        <el-tab-pane label="内容视图" name="content">
          <div class="detail-pane">
            <div v-if="resource.resource_type === 'mind_map' && fullContent" class="mermaid-render">
              <div class="mindmap-toolbar">
                <div>
                  <strong>导图视图</strong>
                  <p>默认适配当前窗口；需要时可缩放查看细节。</p>
                </div>
                <div class="mindmap-actions">
                  <button type="button" class="btn-text" @click="changeMindMapZoom(-0.15)">缩小</button>
                  <button type="button" class="btn-secondary" @click="resetMindMapZoom">默认</button>
                  <button type="button" class="btn-text" @click="changeMindMapZoom(0.15)">放大</button>
                  <span>{{ Math.round(mindMapZoom * 100) }}%</span>
                </div>
              </div>
              <div v-if="mindMapExpanded && mermaidSvg" class="mermaid-shell mindmap-canvas">
                <div class="mermaid-svg" :style="{ zoom: mindMapZoom }" v-html="DOMPurify.sanitize(mermaidSvg)"></div>
              </div>
              <div v-else-if="mindMapExpanded && mindMapOutline.length" class="mindmap-outline" aria-label="知识结构大纲">
                <div v-for="(node, index) in mindMapOutline" :key="`${node.label}-${index}`" :style="{ paddingLeft: `${node.level * 22}px` }">
                  <span></span>{{ node.label }}
                </div>
              </div>
              <p v-else-if="mindMapExpanded" class="mindmap-collapsed-note">导图内容暂时无法解析，可重新生成资源后再查看。</p>
              <p v-else class="mindmap-collapsed-note">导图结构已收起，可点击“展开结构”继续查看。</p>
            </div>

            <div v-else-if="resource.resource_type === 'code_example' && fullContent" class="code-render">
              <div class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(fullContent))"></div>
              <aside v-if="codeGuideVisible" class="code-guide">
                <strong>运行说明</strong>
                <p>将示例保存为对应语言的源文件后，在本地运行。请先阅读代码中的输入、输出和异常处理说明，再替换示例数据进行练习。</p>
              </aside>
            </div>

            <div
              v-else-if="resource.resource_type === 'practice_questions' && fullContent"
              class="question-pack-render"
            >
              <div v-if="practiceQuestionItems.length" class="question-pack-list">
                <article
                  v-for="(question, index) in practiceQuestionItems"
                  :key="index"
                  class="question-pack-card"
                >
                  <div class="question-pack-top">
                    <strong>第 {{ index + 1 }} 题</strong>
                    <el-tag size="small" type="warning" effect="plain">
                      {{ question.question_type || question.type || '练习题' }}
                    </el-tag>
                  </div>
                  <p class="question-pack-title">
                    {{ question.content || question.question || question.title || '题干未提供' }}
                  </p>
                  <ul v-if="(question.options || question.choices)?.length" class="question-choice-list">
                    <li v-for="(choice, choiceIndex) in (question.options || question.choices)" :key="choiceIndex">
                      {{ choice }}
                    </li>
                  </ul>
                  <div class="question-pack-answer">
                    <span>参考答案</span>
                    <strong>{{ question.answer || question.correct_answer || '未提供' }}</strong>
                  </div>
                  <p v-if="question.explanation" class="question-pack-explanation">
                    {{ question.explanation }}
                  </p>
                </article>
              </div>
              <div v-else class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(fullContent))"></div>
            </div>

            <div v-else-if="resource.resource_type === 'animation_script' && fullContent" class="animation-render">
              <div class="animation-notice">
                <el-icon :size="24"><VideoCamera /></el-icon>
                <div>
                  <strong>动画演示方案</strong>
                  <p>这是可逐步查看的图文分镜，不是已经生成的视频或动画文件。</p>
                </div>
              </div>
              <article v-if="animationSteps.length" class="animation-step">
                <span>步骤 {{ animationIndex + 1 }} / {{ animationSteps.length }}</span>
                <h3>{{ animationSteps[animationIndex].title }}</h3>
                <div class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(animationSteps[animationIndex].content))"></div>
              </article>
              <div v-else class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(normalizeAnimationContent(fullContent)))"></div>
              <div v-if="animationSteps.length" class="animation-controls">
                <button type="button" class="btn-primary" @click="startAnimationDemo">开始演示</button>
                <button type="button" class="btn-secondary" :disabled="animationIndex === 0" @click="previousAnimationStep">上一步</button>
                <button type="button" class="btn-secondary" :disabled="animationIndex >= animationSteps.length - 1" @click="nextAnimationStep">下一步</button>
                <button type="button" class="btn-text" @click="replayAnimation">重新播放</button>
              </div>
            </div>

            <div v-else-if="resource.resource_type === 'presentation_deck'" class="presentation-render">
              <div v-if="presentationSlides.length" class="presentation-slide">
                <span class="presentation-page">{{ presentationIndex + 1 }} / {{ presentationSlides.length }}</span>
                <h2>{{ presentationSlides[presentationIndex].title }}</h2>
                <p v-if="presentationSlides[presentationIndex].subtitle">{{ presentationSlides[presentationIndex].subtitle }}</p>
                <ul><li v-for="point in presentationSlides[presentationIndex].bullets || []" :key="point">{{ point }}</li></ul>
                <aside v-if="presentationSlides[presentationIndex].note"><strong>学习提示</strong><span>{{ presentationSlides[presentationIndex].note }}</span></aside>
              </div>
              <el-empty v-else description="课件内容正在整理" :image-size="56" />
              <div class="presentation-controls"><button type="button" class="btn-secondary" :disabled="presentationIndex === 0" @click="presentationIndex--">上一页</button><button type="button" class="btn-secondary" :disabled="presentationIndex >= presentationSlides.length - 1" @click="presentationIndex++">下一页</button></div>
            </div>

            <div v-else-if="fullContent" class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(fullContent))"></div>
            <el-empty v-else description="暂无内容" :image-size="56" />
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`参考资料 ${citationCount(resource)}`" name="citations">
          <div class="detail-pane">
            <div v-if="resource.citations?.length" class="citation-panel">
              <div class="panel-header">
                <h4>引用课程资料</h4>
                <p>生成本资源时参考过的课程资料片段，方便核对来源。</p>
              </div>
              <div v-for="cite in resource.citations" :key="cite.chunk_id" class="citation-item">
                <strong>{{ cite.title }}</strong>
                <span>{{ cite.chapter || '未分章' }} · {{ cite.subject || '综合' }}</span>
                <p>{{ cite.snippet }}</p>
              </div>
            </div>
            <el-empty v-else description="当前资源未引用课程资料" :image-size="56" />
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`生成记录 ${workflowLogs.length}`" name="workflow">
          <div class="detail-pane">
            <div v-if="workflowLogs.length" class="workflow-panel">
              <WorkflowVisualizer
                headline="资源生成记录"
                caption="资源整理时的步骤摘要、输出结果和参考依据。"
                :logs="workflowLogs"
              />
            </div>
            <el-empty v-else description="当前资源暂无协同日志" :image-size="56" />
          </div>
        </el-tab-pane>
      </el-tabs>

      <section v-if="isLectureResource" class="lecture-completion">
        <div>
          <span>讲义学习完成后</span>
          <strong>用 3 道知识点小题验证理解</strong>
          <p :class="{ error: exitTicketError }">{{ exitTicketStateLabel }}</p>
        </div>
        <button
          type="button"
          class="btn-primary"
          :disabled="!canTakeExitTicket || markingRead"
          @click="finishAndOpenExitTicket"
        >
          已学完，开始测试
        </button>
      </section>
    </div>
  </el-dialog>

  <el-dialog v-model="presentationFullscreen" :title="resource?.title || 'PPT 预览'" fullscreen destroy-on-close>
    <div v-if="presentationSlides.length" class="presentation-slide presentation-slide-full"><span class="presentation-page">{{ presentationIndex + 1 }} / {{ presentationSlides.length }}</span><h1>{{ presentationSlides[presentationIndex].title }}</h1><p v-if="presentationSlides[presentationIndex].subtitle">{{ presentationSlides[presentationIndex].subtitle }}</p><ul><li v-for="point in presentationSlides[presentationIndex].bullets || []" :key="point">{{ point }}</li></ul><aside v-if="presentationSlides[presentationIndex].note"><strong>学习提示</strong><span>{{ presentationSlides[presentationIndex].note }}</span></aside></div>
    <template #footer><button type="button" class="btn-secondary" :disabled="presentationIndex === 0" @click="presentationIndex--">上一页</button><button type="button" class="btn-primary" :disabled="presentationIndex >= presentationSlides.length - 1" @click="presentationIndex++">下一页</button></template>
  </el-dialog>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { VideoCamera } from '@element-plus/icons-vue'
import { marked } from 'marked'
import api from '../../api'
import WorkflowVisualizer from '../WorkflowVisualizer.vue'
import {
  buildMasteryAssessmentRoute,
  formatAssessmentErrorDetail,
  getOrCreateMasteryAttemptKey,
  isLectureRead,
  isLectureUnderstood
} from '../../utils/mastery.mjs'
import {
  DIFF_MAP,
  DIFF_TEXT,
  citationCount,
  normalizeResourcePayload,
  parsePracticeQuestions,
  typeMeta
} from '../../utils/resourceHelpers.mjs'

const props = defineProps({
  modelValue: Boolean,
  resourceSeed: { type: Object, default: null },
  userId: { type: [Number, String], default: null },
  pathId: { type: [Number, String], default: null },
  stageIndex: { type: [Number, String], default: null }
})

const emit = defineEmits(['update:modelValue', 'updated', 'deleted'])
const router = useRouter()

const resource = ref(null)
const fullContent = ref('')
const mermaidSvg = ref('')
const workflowLogs = ref([])
const mindMapZoom = ref(0.9)
const mindMapExpanded = ref(true)
const presentationIndex = ref(0)
const presentationFullscreen = ref(false)
const animationIndex = ref(0)
const codeGuideVisible = ref(false)
const relatedKnowledgeVisible = ref(false)
const detailTab = ref('content')
const loadingDetail = ref(false)
const markingRead = ref(false)
const exitTicketPreparing = ref(false)
const exitTicketReady = ref(false)
const exitTicketError = ref('')
let mermaidLib = null
let animationTimer = null

const dialogWidth = computed(() =>
  resource.value?.resource_type === 'mind_map' ? '92vw' : '860px'
)

const practiceQuestionItems = computed(() => parsePracticeQuestions(fullContent.value))

const presentationSlides = computed(() => {
  try {
    const payload = JSON.parse(fullContent.value || '{}')
    return Array.isArray(payload?.slides) ? payload.slides : []
  } catch {
    return []
  }
})

const animationSteps = computed(() => buildAnimationSteps(fullContent.value))
const mindMapOutline = computed(() => buildMindMapOutline(fullContent.value))
const relatedKnowledgePoints = computed(() => {
  const points = resource.value?.related_knowledge_points
  if (Array.isArray(points) && points.length) return points.filter(Boolean).slice(0, 6)
  return [resource.value?.topic].filter(Boolean)
})

const isRead = computed(() => isLectureRead(resource.value))
const isUnderstood = computed(() => isLectureUnderstood(resource.value))

const isLectureResource = computed(() =>
  ['lecture_doc', 'reading_material', 'mind_map', 'code_example'].includes(
    resource.value?.resource_type
  )
)

const needsSourceReview = computed(() => {
  if (!resource.value) return false
  const status = String(resource.value.safety_status || '')
  return ['review_required', 'warning'].includes(status) || (
    isLectureResource.value && citationCount(resource.value) === 0
  )
})

/** Prefer explicit props (learning-stage entry), else bindings returned by resource detail. */
const resolvedPathId = computed(() => {
  const fromProp = props.pathId
  if (fromProp != null && String(fromProp).trim() !== '') return fromProp
  return resource.value?.path_id ?? null
})

const resolvedStageIndex = computed(() => {
  const fromProp = props.stageIndex
  if (fromProp != null && String(fromProp).trim() !== '') return fromProp
  return resource.value?.stage_index ?? null
})

const resolvedObjectiveIds = computed(() => {
  const ids = resource.value?.objective_ids
  return Array.isArray(ids) ? ids.filter((id) => id != null && id !== '') : []
})

const canTakeExitTicket = computed(() =>
  Boolean(
    resolvedPathId.value &&
    resolvedStageIndex.value &&
    resource.value?.id &&
    isLectureResource.value &&
    resolvedObjectiveIds.value.length
  )
)

const exitTicketStateLabel = computed(() => {
  if (!isLectureResource.value) return ''
  if (!resolvedPathId.value || !resolvedStageIndex.value) {
    return '这份讲义还没有关联到学习路径阶段，暂时无法出门测。可到「学习」页对应阶段打开，或重新生成阶段讲义。'
  }
  if (!resolvedObjectiveIds.value.length) {
    return '这份讲义尚未绑定知识目标，系统不知道该测哪些知识点。可到「学习」页对应阶段打开或重新生成。'
  }
  if (!canTakeExitTicket.value) {
    return '暂时无法开始小测，请稍后重试。'
  }
  if (exitTicketPreparing.value) return '正在提前准备小测题目…'
  if (exitTicketReady.value) return '小测题目已准备好，资源库与学习页均可开始。'
  if (exitTicketError.value) return `${exitTicketError.value} 点击后可在测验页重试。`
  return '小测将在后台提前准备，学完即可开始。'
})

watch(
  () => [props.modelValue, props.resourceSeed?.id],
  async ([open]) => {
    if (open && props.resourceSeed) {
      await openDetail(props.resourceSeed)
    }
  }
)

async function openDetail(res) {
  resource.value = res
  detailTab.value = 'content'
  fullContent.value = ''
  mermaidSvg.value = ''
  workflowLogs.value = []
  mindMapZoom.value = 0.9
  mindMapExpanded.value = res.interaction_state?.mind_map_expanded !== false
  presentationIndex.value = 0
  presentationFullscreen.value = false
  stopAnimationDemo()
  animationIndex.value = Math.max(0, Number(res.interaction_state?.animation_step || 0))
  codeGuideVisible.value = false
  relatedKnowledgeVisible.value = false
  exitTicketPreparing.value = false
  exitTicketReady.value = false
  exitTicketError.value = ''
  loadingDetail.value = true

  try {
    const detail = await api.getResourceDetail(res.id, props.userId)
    const normalizedDetail = normalizeResourcePayload({ ...res, ...detail })
    resource.value = normalizedDetail
    fullContent.value = normalizedDetail.content || '(暂无内容)'
    mindMapExpanded.value = normalizedDetail.interaction_state?.mind_map_expanded !== false
    animationIndex.value = Math.min(
      Math.max(0, Number(normalizedDetail.interaction_state?.animation_step || 0)),
      Math.max(animationSteps.value.length - 1, 0)
    )
    if (normalizedDetail.workflow_id) await loadWorkflow(normalizedDetail.workflow_id)
    if (normalizedDetail.resource_type === 'mind_map' && mindMapExpanded.value) await renderMermaid(fullContent.value)
  } catch {
    const normalizedFallback = normalizeResourcePayload(res)
    resource.value = normalizedFallback
    fullContent.value = normalizedFallback.content || normalizedFallback.content_preview || '(暂无内容)'
    mindMapExpanded.value = normalizedFallback.interaction_state?.mind_map_expanded !== false
    animationIndex.value = Math.min(
      Math.max(0, Number(normalizedFallback.interaction_state?.animation_step || 0)),
      Math.max(animationSteps.value.length - 1, 0)
    )
  } finally {
    loadingDetail.value = false
    void prepareExitTicket()
  }
}

function exitTicketContext() {
  return {
    userId: props.userId,
    pathId: resolvedPathId.value,
    stageIndex: resolvedStageIndex.value,
    assessmentType: 'exit_ticket',
    resourceId: resource.value?.id || ''
  }
}

async function prepareExitTicket() {
  if (!canTakeExitTicket.value || exitTicketPreparing.value || exitTicketReady.value) return
  exitTicketPreparing.value = true
  exitTicketError.value = ''
  try {
    const idempotencyKey = getOrCreateMasteryAttemptKey(exitTicketContext())
    await api.startStageAssessment(resolvedPathId.value, resolvedStageIndex.value, {
      user_id: props.userId,
      assessment_type: 'exit_ticket',
      resource_id: resource.value.id,
      idempotency_key: idempotencyKey
    })
    exitTicketReady.value = true
  } catch (error) {
    exitTicketError.value = formatAssessmentErrorDetail(error.response?.data?.detail)
  } finally {
    exitTicketPreparing.value = false
  }
}

async function loadWorkflow(workflowId) {
  try {
    const data = await api.getWorkflowLogs(workflowId, props.userId)
    workflowLogs.value = data.logs || []
  } catch {
    workflowLogs.value = []
  }
}

async function renderMermaid(text) {
  await nextTick()
  try {
    const mermaid = await getMermaid()
    const code = normalizeMindMapContent(text)
    if (!/^(mindmap|graph\s+(?:TD|LR|BT|RL)|flowchart\s+)/i.test(code)) {
      mermaidSvg.value = ''
      return
    }
    await mermaid.parse(code, { suppressErrors: true })
    const { svg } = await mermaid.render(`resource-map-${Date.now()}`, code)
    mermaidSvg.value = svg
  } catch {
    mermaidSvg.value = ''
  }
}

async function getMermaid() {
  if (mermaidLib) return mermaidLib
  const module = await import('mermaid')
  mermaidLib = module.default
  mermaidLib.initialize({ startOnLoad: false, theme: 'default', securityLevel: 'loose' })
  return mermaidLib
}

function changeMindMapZoom(delta) {
  mindMapZoom.value = Math.max(0.65, Math.min(1.5, Number((mindMapZoom.value + delta).toFixed(2))))
}

function resetMindMapZoom() {
  mindMapZoom.value = 0.9
}

async function toggleMindMap() {
  mindMapExpanded.value = !mindMapExpanded.value
  await saveInteraction({ mind_map_expanded: mindMapExpanded.value })
  if (mindMapExpanded.value && !mermaidSvg.value) await renderMermaid(fullContent.value)
}

function previousAnimationStep() {
  stopAnimationDemo()
  animationIndex.value = Math.max(0, animationIndex.value - 1)
  void saveInteraction({ animation_step: animationIndex.value })
}

function nextAnimationStep() {
  stopAnimationDemo()
  animationIndex.value = Math.min(animationSteps.value.length - 1, animationIndex.value + 1)
  void saveInteraction({ animation_step: animationIndex.value })
}

function replayAnimation() {
  stopAnimationDemo()
  animationIndex.value = 0
  void saveInteraction({ animation_step: 0 })
}

function startAnimationDemo() {
  stopAnimationDemo()
  animationIndex.value = 0
  void saveInteraction({ animation_step: 0 })
  if (animationSteps.value.length <= 1) return
  animationTimer = window.setInterval(() => {
    if (animationIndex.value >= animationSteps.value.length - 1) {
      stopAnimationDemo()
      return
    }
    animationIndex.value += 1
  }, 2200)
}

function stopAnimationDemo() {
  if (animationTimer == null) return
  window.clearInterval(animationTimer)
  animationTimer = null
}

async function saveInteraction(interactionState) {
  if (!resource.value?.id || !props.userId) return
  try {
    const result = await api.updateResourceProgress(resource.value.id, {
      user_id: props.userId,
      interaction_state: interactionState
    })
    resource.value = { ...resource.value, ...result }
    emit('updated', result)
  } catch {
    // 交互记录不会阻断当前阅读，下一次操作仍会继续尝试保存。
  }
}

async function toggleFavorite() {
  if (!resource.value?.id || !props.userId) return
  try {
    const result = await api.updateResourceProgress(resource.value.id, {
      user_id: props.userId,
      is_favorited: !resource.value.is_favorited
    })
    resource.value = { ...resource.value, ...result }
    emit('updated', result)
    ElMessage.success(resource.value.is_favorited ? '已收藏' : '已取消收藏')
  } catch (error) {
    ElMessage.warning(error.response?.data?.detail || '收藏状态保存失败')
  }
}

async function addResourceToReview() {
  if (!resource.value?.id || !props.userId) return
  try {
    await api.createReviewTask({
      user_id: props.userId,
      source_type: 'resource',
      source_id: String(resource.value.id)
    })
    ElMessage.success('已加入复盘')
  } catch (error) {
    ElMessage.warning(error.response?.data?.detail || '加入复盘失败，请稍后再试')
  }
}

function openKnowledgeDetail() {
  const topic = relatedKnowledgePoints.value[0] || resource.value?.topic || resource.value?.title || ''
  emit('update:modelValue', false)
  router.push({
    path: '/tutor',
    query: {
      subject: resource.value?.subject || '',
      prompt: `请针对「${topic}」给出结构化知识详解，并说明关键概念和易错点。`
    }
  })
}

function openKnowledgeExploration() {
  const questionId = resource.value?.generation_params?.question_id
  emit('update:modelValue', false)
  if (questionId) {
    router.push(`/knowledge-exploration/${questionId}`)
    return
  }
  const topic = relatedKnowledgePoints.value[0] || resource.value?.topic || resource.value?.title || ''
  router.push({
    path: '/tutor',
    query: {
      subject: resource.value?.subject || '',
      prompt: `请用知识探索树的方式讲解「${topic}」。`
    }
  })
}

function openKnowledgeGraph() {
  emit('update:modelValue', false)
  router.push({
    path: '/knowledge-graph',
    query: {
      subject: resource.value?.subject || '',
      topic: relatedKnowledgePoints.value[0] || resource.value?.topic || ''
    }
  })
}

function normalizeMindMapContent(content) {
  let value = String(content || '').trim()
  if (!value) return ''
  for (let index = 0; index < 3; index += 1) {
    try {
      const parsed = JSON.parse(value)
      const next = typeof parsed === 'string'
        ? parsed
        : parsed?.content || parsed?.markdown || parsed?.mermaid || parsed?.data?.content
      if (!next || String(next).trim() === value) break
      value = String(next).trim()
    } catch {
      break
    }
  }
  return value
    .replace(/^```mermaid\s*/i, '')
    .replace(/^```(?:json|markdown)?\s*/i, '')
    .replace(/```\s*$/i, '')
    .replace(/\\n/g, '\n')
    .replace(/\\"/g, '"')
    .trim()
}

function buildMindMapOutline(content) {
  const source = normalizeMindMapContent(content)
  const lines = source
    .split('\n')
    .filter(line => line.trim() && !/^(mindmap|graph\s+\w+|flowchart\s+)/i.test(line.trim()))
  const indents = lines.map(line => line.match(/^\s*/)?.[0].replace(/\t/g, '  ').length || 0)
  const baseIndent = indents.length ? Math.min(...indents) : 0
  return lines.map((line, index) => {
    const label = line.trim()
      .replace(/^[-*]\s*/, '')
      .replace(/^\w+\(\((.*?)\)\)$/, '$1')
      .replace(/^\w+\[(.*?)\]$/, '$1')
      .replace(/^\w+\{(.*?)\}$/, '$1')
      .replace(/[()\[\]{}]/g, '')
      .trim()
    return {
      label: label || `知识点 ${index + 1}`,
      level: Math.max(0, Math.floor((indents[index] - baseIndent) / 2))
    }
  }).slice(0, 80)
}

function buildAnimationSteps(content) {
  const text = normalizeAnimationContent(content)
  if (!text) return []
  const blocks = text
    .split(/(?=^##\s*(?:步骤|场景|第\s*\d+\s*步))/m)
    .map((block) => block.trim())
    .filter(Boolean)

  if (blocks.length <= 1) return [{ title: '演示说明', content: text }]
  return blocks.map((block, index) => {
    const lines = block.split('\n')
    const heading = (lines.shift() || '').replace(/^#+\s*/, '').trim()
    return {
      title: heading || `步骤 ${index + 1}`,
      content: lines.join('\n').trim()
    }
  })
}

function normalizeAnimationContent(content) {
  let value = String(content || '').trim()
  if (!value) return ''
  const unwrap = (candidate) => {
    try {
      const parsed = JSON.parse(candidate)
      if (typeof parsed === 'string') return parsed
      if (Array.isArray(parsed)) return parsed
      if (parsed && typeof parsed === 'object') {
        return parsed.steps || parsed.scenes || parsed.frames || parsed.content || parsed.markdown || parsed.text || parsed.data?.content || candidate
      }
    } catch {
      // 非 JSON 文本按普通分镜脚本处理。
    }
    return candidate
  }

  for (let index = 0; index < 3; index += 1) {
    const unwrapped = unwrap(value)
    if (Array.isArray(unwrapped)) {
      return unwrapped.map((step, stepIndex) => {
        const title = step?.title || step?.name || step?.scene || `步骤 ${stepIndex + 1}`
        const body = step?.content || step?.description || step?.action || step?.text || ''
        return `## 步骤 ${stepIndex + 1}：${title}\n${typeof body === 'string' ? body : JSON.stringify(body)}`
      }).join('\n\n')
    }
    const next = String(unwrapped || '').trim()
    if (next === value) break
    value = next
  }

  return value
    .replace(/^```(?:json|markdown)?\s*/i, '')
    .replace(/```\s*$/i, '')
    .replace(/\\n/g, '\n')
    .replace(/\\"/g, '"')
    .replace(/\\u([0-9a-fA-F]{4})/g, (_, hex) => String.fromCharCode(Number.parseInt(hex, 16)))
    .replace(/\u0000/g, '')
    .trim()
}

function renderMarkdown(text) {
  if (!text) return ''
  return marked(text)
}

async function copyContent() {
  try {
    await navigator.clipboard.writeText(fullContent.value || '')
    ElMessage.success('内容已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选择内容')
  }
}

function downloadContent() {
  const blob = new Blob([fullContent.value || ''], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${resource.value?.title || 'learning-resource'}.md`
  link.click()
  URL.revokeObjectURL(url)
}

async function downloadPresentation() {
  if (!resource.value?.id) return
  try {
    const data = await api.downloadPresentation(resource.value.id, props.userId)
    const blob = data instanceof Blob
      ? data
      : new Blob([data], { type: 'application/vnd.openxmlformats-officedocument.presentationml.presentation' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${resource.value.title || 'learning-resource'}.pptx`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 0)
    ElMessage.success('PPT 已开始下载')
  } catch (error) {
    console.error(error)
    ElMessage.error('PPT 下载失败，请稍后重试或重新生成课件')
  }
}

async function markAsRead() {
  if (!resource.value?.id) return null
  markingRead.value = true
  try {
    const result = await api.updateResourceProgress(resource.value.id, {
      user_id: props.userId,
      action: 'mark_read',
      progress_percent: 100
    })
    resource.value = {
      ...resource.value,
      ...result,
      reading_status: 'read',
      learning_status: result.learning_status || 'completed',
      progress_percent: 100
    }
    emit('updated', result)
    return result
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '标记失败')
    return null
  } finally {
    markingRead.value = false
  }
}

function openExitTicket() {
  if (!canTakeExitTicket.value) return
  emit('update:modelValue', false)
  router.push(buildMasteryAssessmentRoute({
    pathId: resolvedPathId.value,
    stageIndex: resolvedStageIndex.value,
    assessmentType: 'exit_ticket',
    resourceId: resource.value.id,
    subject: resource.value.subject || '',
    stageName: ''
  }))
}

async function finishAndOpenExitTicket() {
  if (!canTakeExitTicket.value) return
  if (!isRead.value) {
    const ok = await markAsRead()
    if (!ok) return
  }
  openExitTicket()
}

async function removeResource() {
  if (!resource.value?.id) return
  try {
    await ElMessageBox.confirm(`删除后可在回收站恢复资源「${resource.value.title}」。`, '移入回收站', {
      confirmButtonText: '移入回收站',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }

  try {
    await api.deleteResource(resource.value.id, props.userId)
    ElMessage.success('资源已移入回收站')
    emit('deleted', resource.value.id)
    emit('update:modelValue', false)
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '删除失败')
  }
}

function onClosed() {
  stopAnimationDemo()
  resource.value = null
  fullContent.value = ''
  mermaidSvg.value = ''
  workflowLogs.value = []
  presentationIndex.value = 0
  presentationFullscreen.value = false
  animationIndex.value = 0
  mindMapExpanded.value = true
  codeGuideVisible.value = false
  relatedKnowledgeVisible.value = false
  exitTicketPreparing.value = false
  exitTicketReady.value = false
  exitTicketError.value = ''
}
</script>

<style scoped>
.detail-meta {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 14px;
  flex-wrap: wrap;
  color: var(--ink-soft);
  font-size: 0.78rem;
}

.detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}

.detail-actions .btn-primary,
.detail-actions .btn-secondary {
  min-height: 34px;
  padding: 0 12px;
  font-size: 0.76rem;
}

.related-knowledge-panel,
.code-guide {
  margin: 0 0 14px;
  padding: 13px 15px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
  background: var(--surface-muted);
}

.related-knowledge-panel div {
  display: flex;
  gap: 10px;
  align-items: baseline;
  flex-wrap: wrap;
}

.related-knowledge-panel span,
.code-guide strong {
  color: var(--ink-faint);
  font-size: 0.76rem;
}

.related-knowledge-panel strong {
  color: var(--ink-strong);
  font-size: 0.84rem;
}

.related-knowledge-panel p,
.code-guide p {
  margin: 7px 0 0;
  color: var(--ink-soft);
  font-size: 0.78rem;
  line-height: 1.65;
}

.btn-text.danger {
  color: var(--danger-500);
}

.source-review-notice {
  margin: 0 0 14px;
  padding: 13px 15px;
  border: 1px solid rgba(154, 107, 26, 0.28);
  border-left: 4px solid var(--warning-500, #9a6b1a);
  border-radius: var(--radius-sm);
  background: var(--warning-soft);
}

.source-review-notice strong {
  display: block;
  color: var(--ink-strong);
  font-size: 0.84rem;
}

.source-review-notice p {
  margin: 5px 0 0;
  color: var(--ink-soft);
  line-height: 1.65;
  font-size: 0.76rem;
}

.detail-pane {
  padding-top: 8px;
}

.lecture-completion {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin-top: 22px;
  padding: 18px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.lecture-completion > div {
  display: grid;
  gap: 4px;
}

.lecture-completion span,
.lecture-completion p {
  margin: 0;
  color: var(--ink-faint);
  font-size: 0.75rem;
}

.lecture-completion strong {
  color: var(--ink-strong);
  font-size: 0.92rem;
}

.lecture-completion p.error {
  color: var(--danger-500);
}

.lecture-completion .btn-primary {
  min-width: 190px;
  min-height: 44px;
  flex-shrink: 0;
}

.panel-header {
  margin-bottom: 12px;
}

.panel-header h4 {
  margin: 0;
}

.panel-header p {
  margin: 6px 0 0;
  color: var(--ink-soft);
  line-height: 1.6;
  font-size: 0.8rem;
}

.mermaid-render,
.code-render,
.animation-render {
  margin-top: 8px;
}

.mindmap-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  margin-bottom: 12px;
  padding: 12px 14px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
}

.mindmap-toolbar strong {
  display: block;
  font-size: 0.86rem;
}

.mindmap-toolbar p {
  margin: 4px 0 0;
  color: var(--ink-soft);
  font-size: 0.76rem;
}

.mindmap-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.mindmap-actions span {
  min-width: 48px;
  text-align: right;
  font-weight: 700;
  font-size: 0.76rem;
  font-variant-numeric: tabular-nums;
}

.mermaid-shell {
  max-height: 72vh;
  overflow: auto;
  padding: 24px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
}

.mindmap-canvas {
  display: grid;
  min-height: 360px;
  place-items: start center;
  background:
    radial-gradient(circle at 50% 0%, rgba(var(--brand-rgb), 0.09), transparent 48%),
    var(--surface-muted);
}

.mermaid-code {
  background: var(--surface-muted);
  padding: 16px;
  border-radius: var(--radius-sm);
  font-family: var(--font-mono);
  font-size: 0.8rem;
  white-space: pre-wrap;
  line-height: 1.6;
}

.mindmap-collapsed-note {
  margin: 0;
  padding: 18px;
  color: var(--ink-soft);
  text-align: center;
  background: var(--surface-muted);
  border: 1px dashed var(--line-default);
  border-radius: var(--radius-sm);
}

.mindmap-outline {
  display: grid;
  gap: 6px;
  padding: 16px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
}

.mindmap-outline div {
  position: relative;
  min-height: 24px;
  color: var(--ink-default);
  font-size: 0.8rem;
  line-height: 1.55;
}

.mindmap-outline span {
  display: inline-block;
  width: 7px;
  height: 7px;
  margin-right: 8px;
  border-radius: 50%;
  background: var(--brand-500);
}

.mermaid-svg {
  display: grid;
  width: max-content;
  min-width: 100%;
  place-items: start center;
  transform-origin: top left;
}

.mermaid-svg :deep(svg) {
  display: block;
  width: clamp(720px, 78vw, 1080px);
  max-width: none;
  height: auto;
  filter: drop-shadow(0 12px 20px rgba(32, 48, 38, 0.08));
}

.mermaid-svg :deep(svg text) {
  font-family: var(--font-sans, sans-serif) !important;
  font-size: 13px !important;
}

.mermaid-svg :deep(svg .node rect),
.mermaid-svg :deep(svg .mindmap-node rect) {
  rx: 10px;
  ry: 10px;
  stroke-width: 1px;
}

.mermaid-svg :deep(svg .edge path),
.mermaid-svg :deep(svg .edgePath path) {
  stroke-width: 1.35px;
}

@media (max-width: 760px) {
  .mermaid-shell {
    padding: 16px;
    min-height: 280px;
  }
  .mermaid-svg :deep(svg) {
    width: 720px;
  }
}

.code-render pre {
  background: #1e1e2e;
  color: #cdd6f4;
  padding: 16px;
  border-radius: var(--radius-sm);
  overflow-x: auto;
  font-family: var(--font-mono);
  font-size: 0.8rem;
  line-height: 1.7;
}

.question-pack-list {
  display: grid;
  gap: 12px;
}

.question-pack-card {
  padding: 14px;
  background: var(--warning-soft);
  border: 1px solid rgba(154, 107, 26, 0.2);
  border-radius: var(--radius-md);
}

.question-pack-top {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: center;
  margin-bottom: 8px;
}

.question-pack-title {
  margin: 0;
  color: var(--ink-strong);
  line-height: 1.7;
  font-weight: 600;
  font-size: 0.86rem;
}

.question-choice-list {
  margin: 10px 0;
  padding-left: 18px;
  color: var(--ink-default);
  line-height: 1.75;
  font-size: 0.82rem;
}

.question-pack-answer {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed rgba(154, 107, 26, 0.35);
}

.question-pack-answer span {
  color: var(--ink-faint);
  font-size: 0.76rem;
}

.question-pack-explanation {
  margin: 8px 0 0;
  color: var(--ink-soft);
  line-height: 1.65;
  font-size: 0.8rem;
}

.animation-notice {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 14px;
  padding: 14px;
  background: var(--success-soft);
  border: 1px solid rgba(61, 107, 79, 0.2);
  border-radius: var(--radius-sm);
  color: var(--success-500);
}

.animation-notice strong {
  display: block;
  color: var(--ink-strong);
  font-size: 0.88rem;
}

.animation-notice p {
  margin: 4px 0 0;
  color: var(--ink-soft);
  font-size: 0.78rem;
}

.animation-step {
  min-height: 260px;
  padding: 18px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
}

.animation-step > span {
  display: inline-flex;
  margin-bottom: 8px;
  color: var(--primary-600);
  font-size: 0.76rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.animation-step h3 {
  margin: 0 0 14px;
  color: var(--ink-strong);
  font-size: 1rem;
}

.animation-controls {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 14px;
}

.presentation-render {
  display: grid;
  gap: 14px;
  margin-top: 8px;
}

.presentation-slide {
  position: relative;
  min-height: 360px;
  overflow: hidden;
  padding: 48px clamp(28px, 7vw, 80px) 40px;
  border: 1px solid rgba(95, 110, 146, 0.24);
  border-radius: 18px;
  background:
    radial-gradient(circle at 84% 16%, rgba(135, 168, 255, 0.42), transparent 28%),
    linear-gradient(135deg, #f7f9ff 0%, #e9efff 100%);
  box-shadow: 0 18px 36px rgba(41, 56, 93, 0.1);
  color: #243452;
}

.presentation-slide::after {
  position: absolute;
  right: -58px;
  bottom: -78px;
  width: 210px;
  height: 210px;
  border-radius: 50%;
  background: rgba(78, 112, 204, 0.1);
  content: '';
}

.presentation-page {
  position: absolute;
  top: 18px;
  right: 24px;
  z-index: 1;
  color: #61729a;
  font-size: 0.78rem;
  font-variant-numeric: tabular-nums;
}

.presentation-slide h1,
.presentation-slide h2 {
  position: relative;
  z-index: 1;
  max-width: 840px;
  margin: 0;
  color: #1f3155;
  line-height: 1.28;
  font-size: clamp(1.45rem, 2.6vw, 2.35rem);
}

.presentation-slide p {
  position: relative;
  z-index: 1;
  max-width: 760px;
  margin: 16px 0 0;
  color: #596b90;
  line-height: 1.75;
}

.presentation-slide ul {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 11px;
  max-width: 820px;
  margin: 24px 0 0;
  padding: 0;
  list-style: none;
}

.presentation-slide li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  color: #34496f;
  line-height: 1.65;
}

.presentation-slide li::before {
  flex: 0 0 auto;
  width: 8px;
  height: 8px;
  margin-top: 0.55em;
  border-radius: 50%;
  background: #5c7dd6;
  content: '';
}

.presentation-slide aside {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 4px;
  max-width: 720px;
  margin-top: 26px;
  padding: 12px 14px;
  border-left: 3px solid #7598ee;
  border-radius: 0 10px 10px 0;
  background: rgba(255, 255, 255, 0.62);
  color: #52698f;
  font-size: 0.84rem;
  line-height: 1.6;
}

.presentation-slide aside strong {
  color: #304a80;
}

.presentation-controls {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.presentation-slide-full {
  width: min(1180px, 96vw);
  min-height: min(72vh, 720px);
  margin: 0 auto;
}

.citation-item {
  padding: 12px;
  margin-bottom: 10px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
}

.citation-item strong {
  display: block;
  font-size: 0.84rem;
}

.citation-item span {
  display: block;
  margin-top: 4px;
  color: var(--ink-faint);
  font-size: 0.72rem;
}

.citation-item p {
  margin: 8px 0 0;
  color: var(--ink-default);
  line-height: 1.65;
  font-size: 0.8rem;
}

.markdown-body {
  max-width: 780px;
  margin: 0 auto;
  padding: 10px 8px 28px;
  color: var(--ink-default);
  font-size: 0.92rem;
  line-height: 1.85;
}

.markdown-body :deep(h1) {
  margin: 0.25em 0 0.9em;
  color: var(--ink-strong);
  line-height: 1.35;
  font-size: 1.55rem;
}

.markdown-body :deep(h2) {
  margin: 1.9em 0 0.75em;
  padding-bottom: 0.42em;
  border-bottom: 1px solid var(--line-default);
  color: var(--ink-strong);
  line-height: 1.4;
  font-size: 1.14rem;
}

.markdown-body :deep(h3) {
  margin: 1.35em 0 0.55em;
  color: var(--ink-strong);
  line-height: 1.45;
  font-size: 0.98rem;
}

.markdown-body :deep(p) {
  margin: 0.72em 0;
}

.markdown-body :deep(blockquote) {
  margin: 1em 0 1.25em;
  padding: 0.85em 1em;
  border-left: 4px solid var(--brand-600);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  background: var(--surface-muted);
  color: var(--ink-soft);
}

.markdown-body :deep(blockquote p) {
  margin: 0;
}

.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  margin: 0.7em 0;
  padding-left: 1.45em;
}

.markdown-body :deep(li) {
  margin: 0.38em 0;
}

.markdown-body :deep(table) {
  display: block;
  width: 100%;
  margin: 1em 0 1.4em;
  overflow-x: auto;
  border-collapse: collapse;
  font-size: 0.84rem;
}

.markdown-body :deep(th),
.markdown-body :deep(td) {
  min-width: 150px;
  padding: 10px 12px;
  border: 1px solid var(--line-default);
  text-align: left;
  vertical-align: top;
}

.markdown-body :deep(th) {
  background: var(--surface-muted);
  color: var(--ink-strong);
}

.markdown-body :deep(pre) {
  padding: 12px;
  overflow-x: auto;
  background: #1e1e2e;
  color: #cdd6f4;
  border-radius: var(--radius-sm);
}

.markdown-body :deep(code) {
  font-family: var(--font-mono);
  font-size: 0.84em;
}

</style>
