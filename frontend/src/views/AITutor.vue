<template>
  <div class="page-stack tutor-page bits-ready">
    <!-- A. Hero -->
    <section class="section-card tutor-hero">
      <div v-if="linkedHint" class="linked-banner">
        <span class="status-pill info">来源</span>
        <span>{{ linkedHint }}</span>
      </div>

      <div class="hero-main">
        <div class="hero-copy">
          <div class="hero-title-row">
            <h2>辅导</h2>
            <span class="status-pill" :class="streaming ? 'warning' : 'success'">
              {{ streaming ? '回答中' : '空闲' }}
            </span>
            <span class="status-pill info">{{ tutorModeLabel }}</span>
          </div>
          <p class="hero-summary">{{ heroSummary }}</p>
        </div>
        <div class="hero-actions">
          <label class="model-picker">
            <span>对话模型</span>
            <el-select
              v-model="selectedSparkModel"
              size="small"
              placeholder="选择模型"
              :disabled="streaming || modelStatusLoading"
              @change="saveModelPreference"
            >
              <el-option
                v-for="model in modelOptions"
                :key="model.id"
                :value="model.id"
                :label="`${model.label}${model.recommended ? ' · 推荐' : ''}${model.configured ? '' : ' · 未配置'}`"
                :disabled="!model.configured"
              />
            </el-select>
          </label>
          <button type="button" class="btn-secondary" @click="openLearningPlan">查看路径</button>
          <button type="button" class="btn-text" @click="openKnowledgeGraph">知识图谱</button>
          <button type="button" class="btn-text" :disabled="streaming" @click="openConversationHistory">历史对话</button>
          <button type="button" class="btn-text" @click="cardsDrawer = true">知识卡片 {{ cards.length ? `(${cards.length})` : '' }}</button>
          <button
            type="button"
            class="btn-text"
            :disabled="streaming || messages.length <= 1"
            @click="clearConversation"
          >
            清空对话
          </button>
        </div>
      </div>
      <MetricStrip :items="summaryMetrics" />
    </section>

    <!-- B. Context + Chat：对话为主，左侧压缩上下文与提示 -->
    <section class="tutor-layout">
      <aside class="context-panel section-card">
        <div class="panel-block">
          <div class="panel-head">
            <h3>学习上下文</h3>
            <button type="button" class="btn-text panel-link" @click="openLearningPlan">路径</button>
          </div>
          <el-select v-model="selectedSubject" placeholder="科目" clearable class="field-full" :disabled="streaming">
            <el-option v-for="subject in subjects" :key="subject" :label="subject" :value="subject" />
          </el-select>

          <div class="context-meta" aria-label="当前关联">
            <div class="meta-row">
              <span>阶段</span>
              <strong>{{ relatedStageLabel }}</strong>
            </div>
            <div class="meta-row">
              <span>路径</span>
              <strong>{{ relatedPathLabel }}</strong>
            </div>
            <div v-if="relatedTopics.length" class="meta-topics">
              <span
                v-for="topic in relatedTopics"
                :key="topic"
                class="topic-tag"
              >{{ topic }}</span>
            </div>
          </div>

          <div v-if="collaborationActions.length" class="collaboration-panel" aria-label="学习协同">
            <div class="panel-head"><h3>学习协同</h3><button type="button" class="btn-text panel-link" @click="loadLearningSnapshot">刷新</button></div>
            <button v-for="action in collaborationActions" :key="action.key" type="button" class="collaboration-action" @click="action.run">{{ action.label }}</button>
          </div>

          <el-input
            v-model="contextNote"
            type="textarea"
            :rows="2"
            resize="none"
            placeholder="可粘贴题干、写卡点（可选，不会自动填科目/阶段）"
            class="field-full context-note"
          />
        </div>

        <div class="panel-block prompts-block">
          <h3>快捷提问</h3>
          <div class="suggestion-list">
            <button
              v-for="(prompt, index) in suggestedPrompts"
              :key="'p' + index"
              type="button"
              class="prompt-chip"
              :disabled="streaming"
              :title="prompt"
              @click="applyPrompt(prompt)"
            >
              {{ prompt }}
            </button>
          </div>
          <div class="follow-row">
            <span class="follow-label">追问</span>
            <div class="tag-wrap">
              <button
                v-for="tag in followUpTags"
                :key="tag"
                type="button"
                class="follow-tag"
                :disabled="streaming"
                @click="applyPrompt(tag)"
              >
                {{ tag }}
              </button>
            </div>
          </div>
          <div class="attachment-block">
            <div class="panel-head"><h3>辅导附件</h3><button type="button" class="btn-text panel-link" :disabled="streaming || uploadingAttachment || attachedFiles.length >= 3" @click="attachmentInput?.click()">添加</button></div>
            <input ref="attachmentInput" class="attachment-input" type="file" accept=".png,.jpg,.jpeg,.webp,.pdf,.docx,.pptx,.md,.markdown,.txt" :disabled="streaming" @change="uploadAttachment">
            <p v-if="!attachedFiles.length" class="attachment-empty">支持图片、PDF、Word、PPT、Markdown、文本；最多 3 个、单个 8MB。</p>
            <div v-for="file in attachedFiles" :key="file.id" class="attachment-item"><span>{{ file.file_name }}</span><em :class="file.status">{{ attachmentStatusLabel(file.status) }}</em><button type="button" class="btn-text panel-link" :disabled="streaming" @click="removeAttachment(file)">移除</button></div>
          </div>
        </div>
      </aside>

      <section class="section-card chat-card">
        <div class="chat-topbar">
          <div>
            <strong>辅导对话</strong>
            <p>{{ chatSubtitle }}</p>
          </div>
          <div class="chat-topbar-actions">
            <button
              type="button"
              class="btn-text"
              :disabled="!latestAssistantMessage"
              @click="copyLatestAnswer"
            >
              复制回答
            </button>
            <button
              type="button"
              class="btn-text"
              :disabled="streaming || messages.length <= 1"
              @click="clearConversation"
            >
              清空
            </button>
          </div>
        </div>

        <div class="chat-messages" ref="msgContainer" @scroll="handleChatScroll">
          <div v-if="messages.length === 1" class="chat-empty">
            输入问题，或点左侧快捷提问开始
          </div>

          <div
            v-for="(msg, index) in messages"
            :key="index"
            class="chat-msg"
            :class="msg.role"
          >
            <div class="msg-avatar">
              <span v-if="msg.role === 'assistant'">AI</span>
              <span v-else>我</span>
            </div>

            <div v-if="msg.role === 'assistant'" class="assistant-message-content">
              <div class="msg-bubble" :class="{ streaming: msg.streaming }">
                <div v-html="DOMPurify.sanitize(renderContent(msg.content))"></div>
                <div v-if="msg.citations?.length" class="citation-strip">
                  <strong>引用资料</strong>
                  <span
                    v-for="cite in msg.citations"
                    :key="cite.chunk_id"
                    class="citation-chip"
                  >
                    {{ cite.title }} / {{ cite.chapter || '未分章' }}
                  </span>
                </div>
                <span v-if="msg.streaming" class="cursor-blink" aria-hidden="true">|</span>
              </div>
              <div v-if="msg.role === 'assistant' && !msg.streaming" class="assistant-message-actions" aria-label="回答操作">
                <button type="button" @click="copyAssistantMessage(msg)">复制</button>
                <button type="button" :disabled="streaming" @click="regenerateAssistantMessage(index)">重新生成</button>
                <button type="button" @click="focusAssistantFollowup(msg)">深入追问</button>
                <button type="button" @click="addAssistantMessageToReview(msg)">加入复盘</button>
                <button type="button" :disabled="streaming" @click="createKnowledgeCard">生成知识卡片</button>
              </div>
            </div>
            <div v-else class="msg-bubble" :class="{ streaming: msg.streaming }">
              <div v-html="DOMPurify.sanitize(renderContent(msg.content))"></div>
              <div v-if="msg.citations?.length" class="citation-strip">
                <strong>引用资料</strong>
                <span
                  v-for="cite in msg.citations"
                  :key="cite.chunk_id"
                  class="citation-chip"
                >
                  {{ cite.title }} / {{ cite.chapter || '未分章' }}
                </span>
              </div>
              <span v-if="msg.streaming" class="cursor-blink" aria-hidden="true">|</span>
            </div>
          </div>

          <div v-if="loading && !streaming" class="chat-msg assistant">
            <div class="msg-avatar"><span>AI</span></div>
            <div class="msg-bubble typing">
              <span class="dot"></span><span class="dot"></span><span class="dot"></span>
            </div>
          </div>
        </div>
        <button v-if="!followLatest" type="button" class="latest-message-button" @click="scrollToLatest">回到最新</button>

        <!-- 对话内快捷追问：有回复后更贴手 -->
        <div v-if="messages.length > 1" class="inline-followups">
          <button
            v-for="tag in followUpTags"
            :key="'in-' + tag"
            type="button"
            class="follow-tag"
            :disabled="streaming"
            @click="applyPrompt(tag)"
          >
            {{ tag }}
          </button>
          <button type="button" class="follow-tag card-action" :disabled="streaming" @click="createKnowledgeCard">生成本轮知识卡</button>
        </div>

        <div class="chat-input-row">
          <el-input
            v-model="inputMsg"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 5 }"
            placeholder="例如：递归为什么一定要有终止条件？能不能结合 Python 举一个例子？"
            :disabled="streaming"
            @keydown.enter.exact.prevent="sendMessage"
          />
          <el-button
            type="primary"
            size="large"
            :loading="loading || streaming"
            :disabled="!selectedSparkModel || modelStatusLoading"
            @click="sendMessage"
          >
            {{ streaming ? '生成中…' : '发送' }}
          </el-button>
        </div>
        <p class="helper-copy">Enter 发送 · Shift+Enter 换行</p>

        <div v-if="retryPrompt" class="retry-banner">
          <div>
            <strong>AI 服务暂时繁忙，请稍后重试。</strong>
            <p>你可以先补充上下文，服务恢复后再继续提问。</p>
          </div>
          <button type="button" class="btn-secondary" @click="retryLastPrompt">重新尝试</button>
        </div>
      </section>
    </section>

    <el-drawer v-model="cardsDrawer" title="本轮知识卡片" size="420px">
      <div class="card-drawer-actions"><el-button type="primary" :disabled="streaming || messages.length < 3" @click="createKnowledgeCard">生成知识卡</el-button><el-button :disabled="!cards.length" @click="exportKnowledgeCards">导出 Markdown</el-button></div>
      <el-empty v-if="!cards.length" description="完成一轮问答后，可把当前窗口的全部记录概括为知识卡片。" />
      <article v-for="card in cards" :key="card.id" class="knowledge-card-item"><div><strong>{{ card.title }}</strong><p>{{ card.summary }}</p><div class="keyword-row"><span v-for="keyword in card.keywords || []" :key="keyword">{{ keyword }}</span></div></div><el-button text type="danger" size="small" @click="deleteKnowledgeCard(card)">删除</el-button></article>
    </el-drawer>

    <el-drawer v-model="historyDrawer" title="辅导历史" size="360px" class="history-drawer">
      <div class="history-drawer-head">
        <p>每个会话独立保存问答、知识卡片和引用资料。</p>
        <el-button type="primary" :disabled="streaming" @click="newConversation">新建对话</el-button>
      </div>
      <el-skeleton v-if="historyLoading" :rows="5" animated />
      <el-empty v-else-if="!conversationList.length" description="还没有保存的辅导对话" />
      <div v-else class="conversation-list">
        <button
          v-for="conversation in conversationList"
          :key="conversation.id"
          type="button"
          class="conversation-item"
          :class="{ active: (conversation.conversation_key || '') === activeConversationKey }"
          @click="openConversation(conversation)"
        >
          <strong>{{ conversation.title || 'AI 辅导' }}</strong>
          <span>{{ conversation.subject || '未分类' }} · {{ formatConversationTime(conversation.updated_at) }}</span>
          <small>{{ conversation.preview || '尚未开始提问' }}</small>
        </button>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { marked } from 'marked'
import api from '../api'
import MetricStrip from '../components/ui/MetricStrip.vue'
import {
  knowledgeModelPreferenceKey,
  resolveKnowledgeModel
} from '../utils/knowledgeModels.mjs'
import { resolveTutorModel, withTutorModel } from '../utils/tutorModels.mjs'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const messages = ref([])
const inputMsg = ref('')
const loading = ref(false)
const streaming = ref(false)
const streamRequestId = ref(0)
const msgContainer = ref(null)
const selectedSubject = ref('')
const contextNote = ref('')
const stats = ref({ total_questions: 0, accuracy: 0 })
const subjects = ref([])
const profile = ref(null)
const currentWorkflowId = ref('')
const currentWorkflowLogs = ref([])
const retryPrompt = ref('')
const linkedDocument = ref(null)
const modelStatus = ref(null)
const modelStatusLoading = ref(true)
const selectedSparkModel = ref('')
const cardsDrawer = ref(false)
const cards = ref([])
const historyDrawer = ref(false)
const historyLoading = ref(false)
const conversationList = ref([])
const activeConversationKey = ref('')
const attachedFiles = ref([])
const attachmentInput = ref(null)
const uploadingAttachment = ref(false)
const followLatest = ref(true)
const learningSnapshot = ref({ analytics: null, diagnosis: null, reviews: [], wrongQuestions: [] })
const learningSnapshotRequestId = ref(0)

const latestAssistantMessage = computed(() => [...messages.value].reverse().find((msg) => msg.role === 'assistant' && msg.content))
const tutorModeLabel = computed(() => ((stats.value.total_questions || 0) > 0 ? '进度联动' : '推荐起步'))
const modelOptions = computed(() => {
  const models = modelStatus.value?.spark_models || []
  const configured = new Set(models.filter(item => item?.configured).map(item => item.id))
  if (configured.has('lite') && (configured.has('spark-x-flash') || configured.has('spark-x'))) {
    return [
      {
        id: 'hybrid',
        label: '智能混合',
        configured: true,
        recommended: true,
        description: '普通整理使用 Lite，事实密集问题自动升级 X2-Flash'
      },
      ...models
        .filter(item => item.id !== 'hybrid')
        .map(item => ({ ...item, recommended: false }))
    ]
  }
  return models
})
const linkedHint = computed(() => {
  if (!route.query.source) return ''
  if (route.query.source === 'knowledge-search') return '你是从知识库检索结果跳转过来的，当前上下文已自动带入相关课程片段。'
  if (route.query.source === 'material') return '你是从课程资料页跳转过来的，当前辅导会优先围绕该课程资料展开。'
  if (route.query.source === 'knowledge-document') return '当前辅导已绑定 AI 知识工坊中的资料，检索与引用会限定在这份文档。'
  return '当前辅导上下文已根据上一个模块自动带入。'
})
const followUpTags = computed(() => ['再讲慢一点', '举一个例子', '换一种说法', '给我练习题', '检查我的理解'])
const pathContext = ref({ title: '', stage: '', topic: '', topics: [] })

const relatedPathLabel = computed(() => pathContext.value.title || (selectedSubject.value ? `${selectedSubject.value} 学习路径` : '尚未绑定路径'))
const relatedStageLabel = computed(() => pathContext.value.stage || (selectedSubject.value ? `${selectedSubject.value} · 待选择阶段` : '从学习页进入可自动带入'))
const relatedTopics = computed(() => {
  if (pathContext.value.topics?.length) return pathContext.value.topics
  if (pathContext.value.topic) return [pathContext.value.topic]
  return []
})
const weakTopic = computed(() => {
  const analytics = learningSnapshot.value.analytics || {}
  const diagnosis = learningSnapshot.value.diagnosis?.diagnosis || {}
  const subject = selectedSubject.value.trim()
  const matchesSubject = (item) => !subject || !item?.subject || item.subject === subject
  const asTopic = (item) => typeof item === 'string' ? item.trim() : String(item?.topic || item?.knowledge_point || item?.name || item?.title || '').trim()
  return [...(analytics.weak_points || []), ...(diagnosis.weak_points || []), ...(learningSnapshot.value.wrongQuestions || [])]
    .filter(matchesSubject)
    .map(asTopic)
    .find(Boolean) || ''
})
const collaborationActions = computed(() => [
  { key: 'practice', label: '开始专项练习', show: Boolean(weakTopic.value), run: openPracticeCenter },
  { key: 'review', label: '查看今日复盘', show: learningSnapshot.value.reviews.length > 0, run: openReviewCenter },
  { key: 'analytics', label: '查看学情分析', show: Boolean(learningSnapshot.value.analytics || learningSnapshot.value.diagnosis), run: openLearningAnalytics },
  { key: 'graph', label: '查看关联知识点', show: Boolean(weakTopic.value || relatedTopics.value.length), run: openKnowledgeGraph }
].filter(action => action.show).slice(0, 3))

const heroSummary = computed(() => {
  const parts = []
  if (selectedSubject.value) parts.push(`科目 ${selectedSubject.value}`)
  if (pathContext.value.stage) parts.push(`阶段「${pathContext.value.stage}」`)
  if (pathContext.value.topic) parts.push(`主题 ${pathContext.value.topic}`)
  if (parts.length) return `当前围绕 ${parts.join(' · ')} 展开辅导，可直接提问或补充题干。`
  return '直接提问或粘贴题目。可先选择科目并填写上下文，回答会更贴合你的进度。'
})

const chatSubtitle = computed(() => {
  const bits = []
  if (selectedSubject.value) bits.push(selectedSubject.value)
  if (pathContext.value.stage) bits.push(pathContext.value.stage)
  if (pathContext.value.topic) bits.push(pathContext.value.topic)
  if (bits.length) return `上下文：${bits.join(' · ')} · 回答会结合练习与画像`
  return '围绕当前科目与阶段提问，回答会带上练习与画像上下文'
})

const summaryMetrics = computed(() => [
  { label: '练习', value: stats.value.total_questions || 0, unit: '题' },
  { label: '正确率', value: Number(stats.value.accuracy || 0).toFixed(0), unit: '%' },
  { label: '画像', value: Math.round((profile.value?.profile_completeness || 0) * 100), unit: '%' },
  { label: '消息', value: Math.max(0, messages.value.length - 1), unit: '条' },
])

const suggestedPrompts = computed(() => {
  const prompts = [
    '请把这个概念讲得更通俗一点',
    '帮我拆解成 3 个步骤来理解',
    '给我一个最小可运行的例子'
  ]
  const topic = pathContext.value.topic || relatedTopics.value[0] || weakTopic.value
  if (topic) {
    prompts.unshift(`请讲解「${topic}」的核心要点和常见误区`)
  } else if (selectedSubject.value === 'Python') {
    prompts.unshift('Python 里的列表推导式和 for 循环有什么区别？')
  } else if (selectedSubject.value === '数学' || selectedSubject.value === '高等数学') {
    prompts.unshift('这道题应该先看条件还是先套公式？')
  } else if (selectedSubject.value === '数据结构') {
    prompts.unshift('二叉树遍历怎么快速区分前中后序？')
  }
  if ((stats.value.total_questions || 0) === 0) {
    prompts.push('我还没开始做题，先帮我规划一个入门顺序')
  }
  return prompts.slice(0, 4)
})

watch(selectedSubject, () => {
  void loadLearningSnapshot()
})

onMounted(async () => {
  if (typeof route.query.subject === 'string' && route.query.subject) selectedSubject.value = route.query.subject
  if (typeof route.query.context === 'string' && route.query.context) contextNote.value = route.query.context
  if (typeof route.query.prompt === 'string' && route.query.prompt) inputMsg.value = route.query.prompt
  if (typeof route.query.stage_name === 'string' && route.query.stage_name) {
    pathContext.value.stage = route.query.stage_name
  }
  if (typeof route.query.topic === 'string' && route.query.topic) {
    pathContext.value.topic = route.query.topic
  }
  if (typeof route.query.path_title === 'string' && route.query.path_title) {
    pathContext.value.title = route.query.path_title
  }
  if (route.query.document_id && user.value.id) {
    try {
      linkedDocument.value = await api.getKnowledgeDocument(Number(route.query.document_id), user.value.id)
      if (!selectedSubject.value) selectedSubject.value = linkedDocument.value.subject || ''
      if (!contextNote.value) contextNote.value = `已绑定资料：${linkedDocument.value.file_name}\n资料概要：${linkedDocument.value.summary || '正在整理'}`
    } catch {}
  }
  await Promise.all([
    loadSubjects(),
    loadStats(),
    loadProfile(),
    loadConversation(),
    loadPathContext(),
    loadTutorModels(),
    loadTutorCards(),
    loadTutorAttachments()
  ])
  await loadConversationList()
  // 科目/阶段/主题已在侧栏结构化展示，勿再自动塞进「补充说明」
  // 清理历史会话里遗留的系统模板文案
  if (isSystemContextBoilerplate(contextNote.value)) {
    contextNote.value = ''
  }
  await loadLearningSnapshot()
})

/** 识别旧版自动写入的路径模板，避免继续出现在输入框里 */
function isSystemContextBoilerplate(text = '') {
  const t = String(text || '').trim()
  if (!t) return false
  // 旧自动填充：科目：…；阶段：…；主题：…
  if (/^科目[：:]/.test(t) && /阶段[：:]/.test(t)) return true
  // 误把 API context 整段存进了 summary
  if (/^当前科目[：:]/.test(t) && /补充上下文[：:]/.test(t)) return true
  // 仅复述科目且无用户实质内容
  if (/^(当前)?科目[：:]\s*\S+$/.test(t) && t.length < 40) return true
  return false
}

async function loadTutorModels() {
  modelStatusLoading.value = true
  try {
    modelStatus.value = await api.getXfyunStatus()
    const preferenceKey = knowledgeModelPreferenceKey(user.value.id)
    selectedSparkModel.value = resolveTutorModel(
      modelStatus.value,
      localStorage.getItem(preferenceKey) || ''
    )
    if (selectedSparkModel.value) {
      localStorage.setItem(preferenceKey, selectedSparkModel.value)
    }
  } catch (error) {
    console.error(error)
    modelStatus.value = null
    selectedSparkModel.value = ''
    ElMessage.error('模型状态加载失败，暂时无法开始辅导')
  } finally {
    modelStatusLoading.value = false
  }
}

function saveModelPreference(model) {
  const resolved = resolveKnowledgeModel(modelStatus.value || {}, model)
  selectedSparkModel.value = resolved
  if (resolved) {
    localStorage.setItem(knowledgeModelPreferenceKey(user.value.id), resolved)
  }
}

async function loadPathContext() {
  try {
    const data = await api.getPaths(user.value.id)
    const paths = data.paths || []
    if (!paths.length) return
    const subject = selectedSubject.value
    const path = (subject && paths.find((p) => p.subject === subject)) || paths[0]
    if (!path) return
    if (!pathContext.value.title) pathContext.value.title = path.title || `${path.subject} 学习路径`
    if (!selectedSubject.value && path.subject) selectedSubject.value = path.subject
    const idx = Math.max((path.current_stage || 1) - 1, 0)
    const stage = path.stages?.[idx]
    if (stage) {
      if (!pathContext.value.stage) pathContext.value.stage = stage.name || ''
      if (!pathContext.value.topics.length) pathContext.value.topics = (stage.topics || []).slice(0, 4)
      if (!pathContext.value.topic && stage.topics?.[0]) pathContext.value.topic = stage.topics[0]
    }
  } catch (error) {
    console.error(error)
  }
}

async function loadSubjects() {
  try {
    const data = await api.getSubjects()
    subjects.value = data.subjects || []
    if (!selectedSubject.value && subjects.value.length) selectedSubject.value = subjects.value[0]
  } catch {}
}

async function loadStats() {
  try {
    stats.value = await api.getPracticeStatistics(user.value.id)
  } catch {}
}

async function loadLearningSnapshot() {
  const requestId = ++learningSnapshotRequestId.value
  if (!user.value.id) return
  const [analytics, diagnosis, reviews, wrongQuestions] = await Promise.allSettled([
    api.getLearningAnalytics(user.value.id, { dimension: 'subject', range_key: '30d' }),
    api.getLearningDiagnosis(user.value.id, { dimension: 'subject', range_key: '30d' }),
    api.getReviewTasks(user.value.id, 'today'),
    api.getWrongQuestions(user.value.id, { subject: selectedSubject.value || undefined })
  ])
  if (requestId !== learningSnapshotRequestId.value) return
  learningSnapshot.value = {
    analytics: analytics.status === 'fulfilled' ? analytics.value : null,
    diagnosis: diagnosis.status === 'fulfilled' ? diagnosis.value : null,
    reviews: reviews.status === 'fulfilled' ? reviews.value?.tasks || [] : [],
    wrongQuestions: wrongQuestions.status === 'fulfilled' ? wrongQuestions.value?.items || [] : []
  }
}

async function loadProfile() {
  try {
    const res = await api.getProfile(user.value.id)
    if (res.exists) profile.value = res.profile
  } catch {}
}

async function loadConversation() {
  try {
    const res = await api.getConversation(user.value.id, {
      scenario: 'tutor',
      ...(activeConversationKey.value ? { conversation_key: activeConversationKey.value } : {})
    })
    if (res.exists && res.conversation?.messages?.length) {
      messages.value = res.conversation.messages
      if (res.conversation.subject && !selectedSubject.value) selectedSubject.value = res.conversation.subject
      const summary = res.conversation.context_summary || ''
      // 只恢复用户手写补充；系统模板不进输入框
      contextNote.value = isSystemContextBoilerplate(summary) ? '' : summary
      const workflowId = res.conversation.extra?.workflow_id
      if (workflowId) {
        currentWorkflowId.value = workflowId
        await loadWorkflow(workflowId)
      }
      scrollToBottom()
      return
    }
  } catch {}

  const initialMessages = [{
    role: 'assistant',
    content: '直接提问或粘贴题目。'
  }]
  messages.value = initialMessages
  try {
    await api.ensureConversation(user.value.id, {
      scenario: 'tutor',
      ...(activeConversationKey.value ? { conversation_key: activeConversationKey.value } : {}),
      title: 'AI 智能辅导',
      subject: selectedSubject.value || null,
      context_summary: contextNote.value || '',
      initial_messages: initialMessages
    })
  } catch {}
}

async function loadTutorCards() {
  if (!user.value.id) return
  try {
    const data = await api.getTutorKnowledgeCards(user.value.id, activeConversationKey.value
      ? { conversation_key: activeConversationKey.value }
      : {})
    cards.value = data.cards || []
  } catch {}
}

async function loadConversationList() {
  if (!user.value.id) return
  historyLoading.value = true
  try {
    const data = await api.getConversationList(user.value.id, { scenario: 'tutor' })
    conversationList.value = data.conversations || []
  } catch {
    conversationList.value = []
  } finally {
    historyLoading.value = false
  }
}

function openConversationHistory() {
  historyDrawer.value = true
  loadConversationList()
}

async function newConversation() {
  if (streaming.value) {
    ElMessage.warning('AI 正在生成回答，请完成后再新建对话')
    return
  }
  activeConversationKey.value = `tutor-${Date.now()}`
  messages.value = [{
    role: 'assistant',
    content: '这是一个新的辅导窗口。告诉我你正在学习什么，或者直接粘贴题目。'
  }]
  currentWorkflowId.value = ''
  currentWorkflowLogs.value = []
  retryPrompt.value = ''
  cards.value = []
  try {
    await api.ensureConversation(user.value.id, {
      scenario: 'tutor',
      conversation_key: activeConversationKey.value,
      title: 'AI 智能辅导',
      subject: selectedSubject.value || null,
      context_summary: contextNote.value || '',
      initial_messages: messages.value
    })
    await loadConversationList()
    historyDrawer.value = false
    ElMessage.success('已新建独立辅导对话')
  } catch {}
}

async function openConversation(conversation) {
  if (streaming.value) {
    ElMessage.warning('AI 正在生成回答，请完成后再切换历史对话')
    return
  }
  activeConversationKey.value = conversation.conversation_key || ''
  currentWorkflowId.value = ''
  currentWorkflowLogs.value = []
  retryPrompt.value = ''
  await Promise.all([loadConversation(), loadTutorCards()])
  historyDrawer.value = false
}

async function loadTutorAttachments() {
  if (!user.value.id) return
  try {
    const data = await api.getTutorAttachments(user.value.id)
    attachedFiles.value = (data.attachments || []).filter(item => item.status !== 'failed').slice(0, 3)
  } catch {}
}

async function sendMessage(retryText = '', assistantIndex = null) {
  const msg = String(retryText || inputMsg.value).trim()
  if (!msg || streaming.value) return
  if (!selectedSparkModel.value) {
    ElMessage.error('请先选择已配置的对话模型')
    return
  }

  let aiMsgIndex = assistantIndex
  if (aiMsgIndex === null) {
    messages.value.push({ role: 'user', content: msg })
    inputMsg.value = ''
    aiMsgIndex = messages.value.length
    messages.value.push({ role: 'assistant', content: '', citations: [], workflow_id: '', streaming: true })
  }
  if (!messages.value[aiMsgIndex]) return
  const streamRequestToken = ++streamRequestId.value
  const conversationKeySnapshot = activeConversationKey.value
  const subjectSnapshot = selectedSubject.value
  const contextNoteSnapshot = contextNote.value
  const pathContextSnapshot = {
    title: pathContext.value.title,
    stage: pathContext.value.stage,
    topic: pathContext.value.topic,
    topics: [...(pathContext.value.topics || [])]
  }
  const attachmentIdsSnapshot = attachedFiles.value.map(item => item.id)
  scrollToBottom()
  streaming.value = true
  currentWorkflowId.value = ''
  currentWorkflowLogs.value = []
  retryPrompt.value = ''

  try {
    let profileData = null
    try {
      const p = await api.getProfile(user.value.id)
      if (p.exists) profileData = p.profile
    } catch {}

    // 结构化上下文单独组装给模型；补充说明仅当用户手写时才带上
    const contextParts = []
    if (subjectSnapshot) contextParts.push(`科目：${subjectSnapshot}`)
    if (pathContextSnapshot.stage) contextParts.push(`阶段：${pathContextSnapshot.stage}`)
    if (pathContextSnapshot.topic) contextParts.push(`主题：${pathContextSnapshot.topic}`)
    else if (pathContextSnapshot.topics.length) contextParts.push(`主题：${pathContextSnapshot.topics.slice(0, 3).join('、')}`)
    if (pathContextSnapshot.title) contextParts.push(`路径：${pathContextSnapshot.title}`)
    const userNote = contextNoteSnapshot.trim()
    if (userNote && !isSystemContextBoilerplate(userNote)) {
      contextParts.push(`学生补充：${userNote}`)
    }
    if ((stats.value.total_questions || 0) > 0) {
      contextParts.push(`历史练习：共 ${stats.value.total_questions} 题，正确率 ${formatPercent(stats.value.accuracy || 0)}`)
    }

    for await (const chunk of api.tutorStreamFetch(withTutorModel({
      question: msg,
      context: contextParts.join('\n'),
      profile: profileData,
      user_id: user.value.id,
      subject: subjectSnapshot,
      document_ids: linkedDocument.value?.id ? [linkedDocument.value.id] : [],
      scenario: 'tutor',
      title: conversationTitle(msg),
      ...(conversationKeySnapshot ? { conversation_key: conversationKeySnapshot } : {}),
      attachment_ids: attachmentIdsSnapshot,
      history: messages.value.filter(item => !item.streaming).map(item => ({
        role: item.role,
        content: item.content,
        citations: item.citations || [],
        workflow_id: item.workflow_id || null
      }))
    }, selectedSparkModel.value))) {
      if (!isCurrentTutorStream(streamRequestToken, conversationKeySnapshot)) break
      if (chunk.workflow_id && messages.value[aiMsgIndex]) {
        messages.value[aiMsgIndex].workflow_id = chunk.workflow_id
        currentWorkflowId.value = chunk.workflow_id
      }
      if (chunk.citations && messages.value[aiMsgIndex]) {
        messages.value[aiMsgIndex].citations = chunk.citations
      }
      if (messages.value[aiMsgIndex]) {
        messages.value[aiMsgIndex].content += chunk.content || ''
      }
      scrollToBottom()
    }

    if (!isCurrentTutorStream(streamRequestToken, conversationKeySnapshot)) return
    if (messages.value[aiMsgIndex]) messages.value[aiMsgIndex].streaming = false
    if (currentWorkflowId.value) await loadWorkflow(currentWorkflowId.value)
  } catch (e) {
    if (!isCurrentTutorStream(streamRequestToken, conversationKeySnapshot)) return
    if (messages.value[aiMsgIndex]) {
      const current = messages.value[aiMsgIndex]
      const retryable = Boolean(e?.retryable) || /繁忙|超时|中断|重新尝试/.test(String(e?.message || ''))
      if (retryable) {
        current.content = current.content.trim()
          ? `${current.content}\n\n> 已有回答因连接中断未能完整生成，请点击下方按钮重新尝试。`
          : String(e?.message || 'AI 服务暂时繁忙，请稍后重试。')
        retryPrompt.value = msg
      } else {
        current.content = String(e?.message || '抱歉，辅导服务暂时不可用。你可以调整问题后再试。')
      }
      current.streaming = false
    }
  } finally {
    if (isCurrentTutorStream(streamRequestToken, conversationKeySnapshot)) {
      streaming.value = false
      void loadConversationList()
      void loadLearningSnapshot()
    }
  }
}

function isCurrentTutorStream(requestToken, conversationKey) {
  return requestToken === streamRequestId.value && conversationKey === activeConversationKey.value
}

function retryLastPrompt() {
  if (!retryPrompt.value || streaming.value) return
  inputMsg.value = retryPrompt.value
  retryPrompt.value = ''
  sendMessage()
}

async function copyAssistantMessage(message) {
  if (!message?.content) return
  try {
    await navigator.clipboard.writeText(message.content)
    ElMessage.success('已复制回答')
  } catch {
    ElMessage.warning('复制失败，请手动选择内容')
  }
}

async function regenerateAssistantMessage(index) {
  if (streaming.value || messages.value[index]?.role !== 'assistant') return
  const question = messages.value.slice(0, index).reverse().find(message => message.role === 'user')
  if (!question?.content) return ElMessage.warning('未找到对应问题，无法重新生成')
  messages.value.splice(index, 1, { role: 'assistant', content: '', citations: [], workflow_id: '', streaming: true })
  await sendMessage(question.content, index)
}

function focusAssistantFollowup(message) {
  if (!message?.content) return
  inputMsg.value = '请基于刚才的回答，把我还可能混淆的地方继续讲清楚。'
  ElMessage.info('已关联这条回答，请继续输入你的追问')
}

async function addAssistantMessageToReview(message) {
  if (!message?.content || !user.value.id) return
  try {
    await api.createReviewTask({
      user_id: user.value.id,
      source_type: 'tutor',
      source_id: `tutor:${selectedSubject.value}:${message.content.slice(0, 80)}`
    })
    ElMessage.success('已加入复盘')
  } catch (error) {
    ElMessage.warning(error?.response?.data?.detail || '加入复盘失败，请稍后再试')
  }
}

function applyPrompt(prompt) {
  inputMsg.value = prompt
  sendMessage()
}

async function uploadAttachment(event) {
  const file = event.target?.files?.[0]
  if (!file || uploadingAttachment.value) return
  if (attachedFiles.value.length >= 3) return ElMessage.warning('每轮辅导最多保留 3 个附件')
  uploadingAttachment.value = true
  try {
    const uploaded = await api.uploadTutorAttachment(file, user.value.id, selectedSubject.value)
    attachedFiles.value.push(uploaded)
    ElMessage.success(uploaded.status === 'ready' ? '附件已解析，可用于本轮辅导' : '附件已上传，正在解析与向量化')
  } catch (error) {
    console.error(error)
  } finally {
    uploadingAttachment.value = false
    if (attachmentInput.value) attachmentInput.value.value = ''
  }
}

async function removeAttachment(file) {
  try {
    await api.deleteTutorAttachment(file.id, user.value.id)
    attachedFiles.value = attachedFiles.value.filter(item => item.id !== file.id)
  } catch {}
}

function attachmentStatusLabel(status) {
  return ({ ready: '可引用', processing: '解析中', uploaded: '待向量化', failed: '解析失败' })[status] || '处理中'
}

async function createKnowledgeCard() {
  const sourceMessages = messages.value.filter(item => ['user', 'assistant'].includes(item.role) && item.content && !item.streaming)
  if (sourceMessages.filter(item => item.role === 'user').length < 1 || sourceMessages.filter(item => item.role === 'assistant').length < 1) {
    return ElMessage.warning('请先完成至少一轮问答')
  }
  try {
    const result = await api.createTutorKnowledgeCard({
      user_id: user.value.id,
      subject: selectedSubject.value,
      ...(activeConversationKey.value ? { conversation_key: activeConversationKey.value } : {}),
      messages: sourceMessages
    })
    cards.value.unshift(result.card)
    cardsDrawer.value = true
    ElMessage.success('已根据当前窗口全部问答生成知识卡片')
  } catch (error) { console.error(error) }
}

async function deleteKnowledgeCard(card) {
  try {
    await api.deleteTutorKnowledgeCard(card.id, user.value.id)
    cards.value = cards.value.filter(item => item.id !== card.id)
  } catch {}
}

function exportKnowledgeCards() {
  const body = ['# AI 辅导知识卡片', '', ...cards.value.flatMap(card => [
    `## ${card.title}`,
    '',
    card.summary || '',
    '',
    `- 科目：${card.subject || '未分类'}`,
    `- 关键词：${(card.keywords || []).join('、') || '暂无'}`,
    `- 生成时间：${card.created_at || ''}`,
    ''
  ])].join('\n')
  const url = URL.createObjectURL(new Blob([body], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'AI辅导知识卡片.md'
  link.click()
  URL.revokeObjectURL(url)
}

function clearConversation() {
  const initialMessages = [{
    role: 'assistant',
    content: '我们重新开始这轮辅导吧。你可以直接贴题目，或者告诉我你卡在哪一步。'
  }]
  messages.value = initialMessages
  currentWorkflowId.value = ''
  currentWorkflowLogs.value = []
  api.clearConversationHistory(user.value.id, {
    scenario: 'tutor',
    ...(activeConversationKey.value ? { conversation_key: activeConversationKey.value } : {})
  }).catch(() => {})
  api.ensureConversation(user.value.id, {
    scenario: 'tutor',
    ...(activeConversationKey.value ? { conversation_key: activeConversationKey.value } : {}),
    title: 'AI 智能辅导',
    subject: selectedSubject.value || null,
    context_summary: contextNote.value || '',
    initial_messages: initialMessages
  }).catch(() => {})
  void loadConversationList()
}

async function loadWorkflow(workflowId) {
  if (!workflowId) return
  try {
    const data = await api.getWorkflowLogs(workflowId, user.value.id)
    currentWorkflowLogs.value = data.logs || []
  } catch {
    currentWorkflowLogs.value = []
  }
}

async function copyLatestAnswer() {
  if (!latestAssistantMessage.value?.content) return
  try {
    await navigator.clipboard.writeText(latestAssistantMessage.value.content)
    ElMessage.success('已复制最近一条回答')
  } catch {
    ElMessage.warning('复制失败，请手动选择内容')
  }
}

function openLearningPlan() {
  router.push({
    path: '/learn',
    query: {
      subject: selectedSubject.value || '',
      stage_name: pathContext.value.stage || ''
    }
  })
}

function openPracticeCenter() {
  router.push({ path: '/practice-center', query: { category: weakTopic.value || undefined } })
}

function openReviewCenter() {
  router.push({ path: '/practice-center', query: { tab: 'history' } })
}

function openLearningAnalytics() {
  router.push('/analytics')
}

function openKnowledgeGraph() {
  router.push({
    path: '/knowledge-graph',
    query: {
      subject: selectedSubject.value || '',
      topic: relatedTopics.value[0] || ''
    }
  })
}

function scrollToBottom() {
  nextTick(() => {
    if (msgContainer.value && followLatest.value) msgContainer.value.scrollTop = msgContainer.value.scrollHeight
  })
}

function handleChatScroll() {
  const box = msgContainer.value
  if (!box) return
  followLatest.value = box.scrollHeight - box.scrollTop - box.clientHeight <= 72
}

function scrollToLatest() {
  followLatest.value = true
  nextTick(() => {
    if (msgContainer.value) msgContainer.value.scrollTop = msgContainer.value.scrollHeight
  })
}

function renderContent(text) {
  if (!text) return ''
  return marked(text)
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(1)}%`
}

function formatConversationTime(value) {
  const date = value ? new Date(value) : null
  if (!date || Number.isNaN(date.getTime())) return '刚刚'
  const diff = Date.now() - date.getTime()
  if (diff < 60 * 1000) return '刚刚'
  if (diff < 60 * 60 * 1000) return `${Math.floor(diff / (60 * 1000))} 分钟前`
  if (diff < 24 * 60 * 60 * 1000) return `${Math.floor(diff / (60 * 60 * 1000))} 小时前`
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function conversationTitle(fallback = '') {
  const firstQuestion = messages.value.find(item => item.role === 'user' && item.content)?.content || fallback
  const compact = String(firstQuestion || '').replace(/\s+/g, ' ').trim()
  return compact ? compact.slice(0, 24) : 'AI 智能辅导'
}
</script>

<style scoped>
.tutor-hero {
  display: grid;
  gap: 16px;
}

.linked-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--brand-tint);
  border: 1px solid var(--line-soft);
  color: var(--ink-default);
  font-size: 13px;
  line-height: 1.55;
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
  max-width: 62ch;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
  align-items: center;
}

.model-picker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--color-muted);
  font-size: 13px;
  white-space: nowrap;
}

.model-picker :deep(.el-select) {
  width: 150px;
}

.tutor-layout {
  display: grid;
  grid-template-columns: minmax(240px, 280px) minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
  min-height: min(70vh, 640px);
}

.context-panel {
  display: flex;
  flex-direction: column;
  gap: 0;
  padding: 0 !important;
  overflow: hidden;
  max-height: min(74vh, calc(100vh - 200px));
  position: sticky;
  top: var(--rail-gap, 12px);
  align-self: start;
}

.panel-block {
  padding: 14px 14px 16px;
}

.panel-block + .panel-block {
  border-top: 1px solid var(--line-default);
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.panel-block h3 {
  margin: 0 0 10px;
  font-size: 0.88rem;
  font-weight: 650;
  color: var(--ink-strong);
}

.panel-head h3 {
  margin: 0;
}

.panel-link {
  font-size: 0.75rem !important;
  padding: 0 4px !important;
  min-height: auto !important;
}

.field-full {
  width: 100%;
  margin-bottom: 8px;
}

.field-full:last-child {
  margin-bottom: 0;
}

.context-meta {
  display: grid;
  gap: 6px;
  margin-bottom: 8px;
  padding: 10px 11px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.meta-row {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: 8px;
  align-items: baseline;
}

.meta-row span {
  color: var(--ink-faint);
  font-size: 0.7rem;
}

.meta-row strong {
  color: var(--ink-default);
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.4;
  word-break: break-word;
}

.meta-topics {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 2px;
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  flex: 1;
  min-width: 0;
}

.attachment-block { display: grid; gap: 7px; margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--line-default); }
.attachment-block .panel-head { margin: 0; }.attachment-block h3 { margin: 0; }.attachment-input { display: none; }.attachment-empty { margin: 0; color: var(--ink-faint); font-size: .74rem; line-height: 1.55; }.attachment-item { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; gap: 6px; padding: 7px 8px; border: 1px solid var(--line-default); border-radius: 9px; font-size: .74rem; }.attachment-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.attachment-item em { font-style: normal; color: var(--ink-faint); }.attachment-item em.ready { color: var(--success-600, #16855b); }.attachment-item em.failed { color: var(--danger-500); }

.card-drawer-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }.knowledge-card-item { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; padding: 14px 0; border-bottom: 1px solid var(--line-default); }.knowledge-card-item strong { color: var(--ink-strong); }.knowledge-card-item p { margin: 7px 0; color: var(--ink-soft); font-size: .86rem; line-height: 1.65; }.keyword-row { display: flex; flex-wrap: wrap; gap: 5px; }.keyword-row span { padding: 3px 7px; border-radius: 999px; color: var(--brand-700); background: var(--brand-soft); font-size: .72rem; }.card-action { color: var(--brand-700); }

.history-drawer-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 14px; }.history-drawer-head p { margin: 0; color: var(--ink-faint); font-size: .78rem; line-height: 1.55; }.conversation-list { display: grid; gap: 8px; }.conversation-item { width: 100%; display: grid; gap: 4px; padding: 12px; text-align: left; border: 1px solid var(--line-default); border-radius: var(--radius-md); background: var(--surface-strong, #fff); color: var(--ink-default); cursor: pointer; transition: border-color .16s ease, background .16s ease; }.conversation-item:hover, .conversation-item.active { border-color: var(--brand-400); background: var(--brand-soft); }.conversation-item strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--ink-strong); font-size: .86rem; }.conversation-item span { color: var(--ink-faint); font-size: .72rem; }.conversation-item small { display: -webkit-box; overflow: hidden; color: var(--ink-soft); font-size: .75rem; line-height: 1.45; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }

.topic-tag {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 9px;
  border-radius: var(--radius-pill);
  background: var(--brand-soft);
  color: var(--brand-700);
  font-size: 0.7rem;
  font-weight: 500;
}

.prompts-block {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.suggestion-list {
  display: grid;
  gap: 6px;
}

.prompt-chip {
  width: 100%;
  padding: 8px 10px;
  text-align: left;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
  cursor: pointer;
  color: var(--ink-default);
  font: inherit;
  font-size: 0.76rem;
  line-height: 1.45;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.prompt-chip:hover:not(:disabled) {
  border-color: var(--line-strong);
  background: var(--brand-soft);
  color: var(--brand-700);
}

.prompt-chip:disabled,
.follow-tag:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.follow-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 12px;
}

.follow-label {
  flex-shrink: 0;
  margin-top: 5px;
  color: var(--ink-faint);
  font-size: 0.7rem;
  font-weight: 600;
}

.follow-tag {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 10px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-pill);
  background: var(--surface-strong, #fff);
  color: var(--ink-soft);
  font: inherit;
  font-size: 0.72rem;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease;
}

.follow-tag:hover:not(:disabled) {
  color: var(--ink-strong);
  border-color: var(--line-strong);
  background: var(--brand-soft);
}

.chat-card {
  display: flex;
  flex-direction: column;
  height: min(74vh, calc(100vh - 200px));
  min-height: 480px;
  padding: 0 !important;
  overflow: hidden;
}

.chat-topbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
  padding: 14px 18px 12px;
  border-bottom: 1px solid var(--line-default);
  flex-shrink: 0;
}

.chat-topbar strong {
  display: block;
  color: var(--ink-strong);
  font-size: 0.95rem;
}

.chat-topbar p {
  margin: 4px 0 0;
  color: var(--ink-faint);
  font-size: 0.76rem;
  line-height: 1.45;
  max-width: 48ch;
}

.chat-topbar-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  flex-shrink: 0;
}

.chat-messages {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.assistant-message-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
}

.assistant-message-content {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  align-items: flex-start;
}

.assistant-message-content .msg-bubble {
  max-width: 100%;
}

.assistant-message-actions button {
  padding: 4px 7px;
  border: 1px solid var(--line-default);
  border-radius: 7px;
  background: var(--surface-base);
  color: var(--ink-faint);
  font-size: .72rem;
  cursor: pointer;
}

.assistant-message-actions button:hover:not(:disabled) {
  border-color: rgba(var(--brand-rgb), .4);
  color: var(--brand-700);
}

.latest-message-button {
  align-self: center;
  margin: 6px 0;
  padding: 5px 10px;
  border: 1px solid rgba(var(--brand-rgb), .28);
  border-radius: 999px;
  background: var(--surface-base);
  color: var(--brand-700);
  font-size: .75rem;
  font-weight: 700;
  cursor: pointer;
}

.chat-empty {
  align-self: center;
  margin: auto 0;
  padding: 10px 16px;
  color: var(--ink-faint);
  font-size: 0.8rem;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-pill);
  background: var(--surface-muted);
}

.inline-followups {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 0 16px 10px;
  flex-shrink: 0;
}

.chat-msg {
  display: flex;
  gap: 10px;
  max-width: min(88%, 52rem);
}

.chat-msg.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.msg-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--surface-tint);
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  color: #666;
  flex-shrink: 0;
}

.chat-msg.assistant .msg-avatar {
  background: var(--brand-600);
  color: #fff;
}

.msg-bubble {
  padding: 12px 16px;
  border-radius: 12px;
  line-height: 1.8;
  font-size: 14px;
  background: var(--surface-muted);
  word-break: break-word;
  color: var(--ink-default);
}

.msg-bubble :deep(p) {
  margin: 0;
}

.msg-bubble :deep(p + p) {
  margin-top: 0.6em;
}

.msg-bubble :deep(pre) {
  padding: 12px;
  color: #cdd6f4;
  background: #1e1e2e;
  border-radius: 8px;
  overflow-x: auto;
  margin: 0.6em 0 0;
}

.msg-bubble :deep(code) {
  font-family: var(--font-mono);
  font-size: 0.9em;
}

.chat-msg.user .msg-bubble {
  background: var(--brand-600);
  color: #fff;
}

.citation-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--line-soft);
}

.citation-strip strong {
  width: 100%;
  color: var(--ink-soft);
  font-size: 12px;
}

.citation-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  color: var(--brand-700);
  font-size: 12px;
  line-height: 1.45;
  word-break: break-word;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-pill);
  background: var(--brand-soft);
}

.cursor-blink {
  color: var(--brand-700);
  opacity: 0.65;
  margin-left: 2px;
}

.typing {
  display: flex;
  gap: 5px;
  align-items: center;
  padding: 16px 20px !important;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #999;
  animation: thinkingPulse 1.2s ease-in-out infinite;
}

.dot:nth-child(2) { animation-delay: 0.12s; }
.dot:nth-child(3) { animation-delay: 0.24s; }

@keyframes thinkingPulse {
  0%, 100% { opacity: 0.35; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1); }
}

.chat-input-row {
  display: flex;
  gap: 10px;
  padding: 12px 16px 0;
  border-top: 1px solid var(--line-default);
  align-items: flex-end;
  flex-shrink: 0;
}

.chat-input-row .el-input {
  flex: 1;
}

.helper-copy {
  margin: 6px 16px 12px;
  color: var(--ink-faint);
  font-size: 0.72rem;
  flex-shrink: 0;
}

.collaboration-panel {
  display: grid;
  gap: 7px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--line-default);
}

.collaboration-action {
  width: 100%;
  padding: 7px 9px;
  border: 1px solid rgba(var(--brand-rgb), .18);
  border-radius: 8px;
  background: var(--brand-soft);
  color: var(--brand-700);
  font-size: .76rem;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
}

.retry-banner {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  margin: 0 16px 14px;
  padding: 12px 14px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--warning-soft);
}

.retry-banner strong {
  display: block;
  color: var(--ink-strong);
  font-size: 13px;
}

.retry-banner p {
  margin: 4px 0 0;
  color: var(--color-muted);
  font-size: 12px;
  line-height: 1.55;
}

@media (max-width: 1100px) {
  .hero-main {
    grid-template-columns: 1fr;
  }

  .hero-actions {
    justify-content: flex-start;
  }

  .tutor-layout {
    grid-template-columns: 1fr;
    min-height: 0;
  }

  .context-panel {
    position: static;
    max-height: none;
  }

  .chat-card {
    order: -1;
    height: min(62vh, calc(100vh - 240px));
    min-height: 420px;
  }
}

@media (max-width: 760px) {
  .chat-topbar,
  .chat-input-row,
  .retry-banner {
    flex-direction: column;
    align-items: stretch;
  }

  .chat-msg {
    max-width: 94%;
  }

  .hero-actions .btn-secondary,
  .hero-actions .btn-text {
    flex: 1 1 auto;
  }

  .prompts-block .suggestion-list {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dot {
    animation: none;
  }
}
</style>
