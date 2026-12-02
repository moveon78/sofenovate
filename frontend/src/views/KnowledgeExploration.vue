<template>
  <main class="exploration-page" v-loading="loading">
    <nav class="focus-nav" aria-label="知识探索导航">
      <el-button text size="small" @click="goBack"><el-icon><ArrowLeft /></el-icon> 返回</el-button>
      <span>{{ question?.title || '知识探索' }}</span>
      <el-tag v-if="tree" size="small" effect="plain">{{ tree.cards?.length || 0 }} 个探索节点</el-tag>
    </nav>

    <el-empty v-if="!loading && !tree" description="还没有深入探索记录。请从题后追问中选择一段内容，沉淀为知识分支。">
      <el-button type="primary" @click="goBack">返回题目详解</el-button>
    </el-empty>

    <section v-else-if="tree" class="workspace">
      <aside class="tree-column">
        <KnowledgeTreeCanvas
          :cards="tree.cards"
          :selected-id="selectedCardId"
          :collapsed-ids="collapsedIds"
          @select="openCard"
          @toggle="toggleCollapse"
        />
      </aside>

      <section v-if="card" class="card-column">
        <section v-if="question" class="question-context">
          <span>当前题目</span>
          <strong>{{ question.title }}</strong>
          <p>{{ question.content }}</p>
        </section>

        <header class="card-head">
          <div class="card-title-group">
            <div class="title-line">
              <h2 v-if="!editingTitle">{{ card.title }}</h2>
              <el-input v-else v-model="titleDraft" size="small" @keyup.enter="saveTitle" />
              <el-button circle text size="small" :aria-label="editingTitle ? '保存标题' : '编辑标题'" @click="editingTitle ? saveTitle() : startEditTitle()">
                <el-icon><component :is="editingTitle ? 'Check' : 'EditPen'" /></el-icon>
              </el-button>
            </div>
            <div class="tag-row"><el-tag v-for="keyword in card.keywords || []" :key="keyword" size="small" effect="plain">{{ keyword }}</el-tag></div>
          </div>
          <div class="card-actions">
            <el-button size="small" @click="addCurrentCardToReview">加入复盘</el-button>
            <el-button size="small" :disabled="card.child_count >= maxChildren" @click="createChildFromCard"><el-icon><Plus /></el-icon> 新建分支</el-button>
            <el-button v-if="card.parent_id" size="small" @click="openCard(card.parent_id)"><el-icon><Back /></el-icon> 父卡片</el-button>
            <el-button v-if="!isRoot" size="small" type="danger" plain @click="confirmDelete">删除</el-button>
          </div>
        </header>

        <el-alert v-if="card.child_count >= maxChildren" type="warning" :closable="false" show-icon title="当前节点已达到分支上限，请在已有分支中继续追问。" />

        <el-collapse class="source-collapse">
          <el-collapse-item name="source" title="查看这张卡片的来源内容">
            <div class="source-content">{{ card.source_content }}</div>
          </el-collapse-item>
        </el-collapse>

        <div ref="messageBox" class="messages" @scroll="handleMessageScroll">
          <article v-for="(message, index) in messages" :key="message.id || message.sequence" class="message-row" :class="message.role">
            <div class="avatar">{{ message.role === 'assistant' ? 'AI' : '我' }}</div>
            <div class="message-body">
              <div class="bubble" @mouseup="captureSelectedBranch(message, index)">
                <div class="markdown-body" v-html="DOMPurify.sanitize(renderMarkdown(message.content))"></div>
                <div v-if="message.citations?.length" class="citations">
                  <span v-for="citation in message.citations" :key="citation.chunk_id || citation.title">{{ citation.title }}</span>
                </div>
              </div>
              <el-button v-if="message.role === 'assistant' && message.status === 'failed'" text type="primary" size="small" @click="retryMessage(message)">重新生成</el-button>
            </div>
          </article>
        </div>
        <button
          v-if="selectionBranch && card.child_count < maxChildren"
          class="selection-branch-button"
          type="button"
          :style="{ left: `${selectionBranch.x}px`, top: `${selectionBranch.y}px` }"
          @mousedown.prevent
          @click="createSelectedChildBranch"
        >
          基于选中内容新建节点
        </button>
        <div class="message-tools">
          <span>对话记录</span>
          <div>
            <el-button text size="small" @click="scrollMessages('top')">顶部</el-button>
            <el-button text size="small" @click="scrollToLatest">最新</el-button>
          </div>
        </div>

        <div class="composer">
          <el-input v-model="questionInput" type="textarea" :autosize="{ minRows: 2, maxRows: 5 }" :disabled="streaming" placeholder="继续追问当前知识点…" @keyup.enter.ctrl="sendQuestion()" />
          <div><span>Ctrl + Enter 发送</span><el-button type="primary" :loading="streaming" :disabled="!questionInput.trim()" @click="sendQuestion()">继续追问</el-button></div>
        </div>
      </section>
    </section>
  </main>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import api from '../api'
import KnowledgeTreeCanvas from '../components/knowledge-exploration/KnowledgeTreeCanvas.vue'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const question = ref(null)
const tree = ref(null)
const card = ref(null)
const messages = ref([])
const selectedCardId = ref(null)
const collapsedIds = ref([])
const loading = ref(false)
const streaming = ref(false)
const followLatest = ref(true)
const questionInput = ref('')
const editingTitle = ref(false)
const titleDraft = ref('')
const messageBox = ref(null)
const selectionBranch = ref(null)
const maxChildren = 5

const questionId = computed(() => Number(route.params.questionId))
const isRoot = computed(() => card.value?.id === tree.value?.root_node_id)

onMounted(loadWorkspace)
watch(() => route.params.questionId, loadWorkspace)
watch(() => route.query.card, (id) => {
  if (id && Number(id) !== selectedCardId.value) openCard(Number(id))
})

async function loadWorkspace() {
  if (!questionId.value || !user.value.id) return
  loading.value = true
  try {
    const [questionData, treeData] = await Promise.all([
      api.getQuestion(questionId.value),
      api.getKnowledgeTree(questionId.value, user.value.id)
    ])
    question.value = questionData
    tree.value = treeData.tree
    const target = Number(route.query.card) || treeData.tree?.last_viewed_card_id || treeData.tree?.root_node_id
    if (target) await openCard(target, false)
  } catch {
    ElMessage.error('知识探索记录加载失败')
  } finally {
    loading.value = false
  }
}

async function refreshTree() {
  const result = await api.getKnowledgeTree(questionId.value, user.value.id)
  tree.value = result.tree
}

async function openCard(cardId, syncRoute = true) {
  if (!cardId || !user.value.id) return
  try {
    const [cardResult, messageResult] = await Promise.all([
      api.getKnowledgeCard(cardId, user.value.id),
      api.getKnowledgeCardMessages(cardId, user.value.id)
    ])
    card.value = cardResult.card
    messages.value = messageResult.messages || []
    selectionBranch.value = null
    selectedCardId.value = cardId
    if (syncRoute) router.replace({ query: { ...route.query, card: String(cardId) } })
    await api.updateKnowledgeTreeLastViewed(questionId.value, cardId, user.value.id)
    await refreshTree()
    scrollToLatest()
  } catch {
    ElMessage.warning('该知识卡片可能已被删除')
  }
}

function toggleCollapse(cardId) {
  collapsedIds.value = collapsedIds.value.includes(cardId)
    ? collapsedIds.value.filter(id => id !== cardId)
    : [...collapsedIds.value, cardId]
}
function renderMarkdown(content) { return marked.parse(content || '') }
function scrollMessages(position = 'bottom') {
  nextTick(() => {
    if (!messageBox.value) return
    messageBox.value.scrollTo({ top: position === 'top' ? 0 : messageBox.value.scrollHeight, behavior: 'smooth' })
  })
}
function scrollToLatest() { followLatest.value = true; scrollMessages('bottom') }
function handleMessageScroll() {
  const box = messageBox.value
  if (box) followLatest.value = box.scrollHeight - box.scrollTop - box.clientHeight <= 72
}
function scrollIfFollowing() { if (followLatest.value) scrollMessages('bottom') }

async function sendQuestion(retryText = '') {
  const prompt = String(retryText || questionInput.value).trim()
  if (!prompt || streaming.value || !card.value) return
  const userMessage = { id: `local-user-${Date.now()}`, role: 'user', content: prompt, status: 'completed' }
  const assistantMessage = { id: `local-ai-${Date.now()}`, role: 'assistant', content: '', citations: [], status: 'completed' }
  messages.value.push(userMessage, assistantMessage)
  questionInput.value = ''
  streaming.value = true
  scrollIfFollowing()
  try {
    for await (const chunk of api.knowledgeCardStream(card.value.id, { question: prompt }, user.value.id)) {
      if (chunk.citations) assistantMessage.citations = chunk.citations
      if (chunk.content) assistantMessage.content += chunk.content
      if (chunk.error) { assistantMessage.content = chunk.error; assistantMessage.status = 'failed' }
      scrollIfFollowing()
    }
    await openCard(card.value.id, false)
  } catch (error) {
    assistantMessage.content = error.message || '发送失败，请重新生成。'
    assistantMessage.status = 'failed'
  } finally {
    streaming.value = false
  }
}

function retryMessage(message) {
  const index = messages.value.findIndex(item => item.id === message.id || item.sequence === message.sequence)
  const previous = messages.value[index - 1]
  if (previous?.role === 'user') sendQuestion(previous.content)
}
function captureSelectedBranch(message, index) {
  if (!card.value || card.value.child_count >= maxChildren || streaming.value) return
  const selectedText = window.getSelection?.().toString().trim()
  if (!selectedText || selectedText.length < 2) {
    selectionBranch.value = null
    return
  }
  const selection = window.getSelection?.()
  const range = selection?.rangeCount ? selection.getRangeAt(0) : null
  const rect = range?.getBoundingClientRect()
  if (!rect) return
  selectionBranch.value = {
    text: selectedText,
    message,
    index,
    x: Math.min(window.innerWidth - 208, Math.max(12, rect.right - 196)),
    y: Math.max(12, rect.bottom + 8)
  }
}

function createSelectedChildBranch() {
  const selection = selectionBranch.value
  selectionBranch.value = null
  if (!selection) return
  createChildFromCard(selection.text, selection.message)
}

async function createChildFromCard(sourceOverride = '', selection = null) {
  if (!card.value || card.value.child_count >= maxChildren) return
  const sourceContent = String(sourceOverride || card.value.source_content || card.value.summary || '').trim()
  if (!sourceContent) return
  try {
    const result = await api.createKnowledgeCard({
      user_id: user.value.id,
      question_id: questionId.value,
      parent_id: card.value.id,
      source_content: sourceContent,
      source_message_id: selection?.sequence || selection?.id || null
    })
    collapsedIds.value = collapsedIds.value.filter(id => id !== card.value.id)
    await refreshTree()
    await openCard(result.card.id)
    ElMessage.success('已创建新的深入方向')
  } catch (error) {
    ElMessage.warning(error?.response?.data?.detail || '创建分支失败')
  }
}
function startEditTitle() { titleDraft.value = card.value?.title || ''; editingTitle.value = true }
async function saveTitle() {
  const title = titleDraft.value.trim()
  if (!title) return
  try {
    const result = await api.updateKnowledgeCard(card.value.id, { title }, user.value.id)
    card.value = result.card
    editingTitle.value = false
    await refreshTree()
  } catch {
    ElMessage.warning('标题保存失败')
  }
}
async function addCurrentCardToReview() {
  try {
    await api.createReviewTask({ user_id: user.value.id, source_type: 'knowledge_card', source_id: String(card.value.id) })
    ElMessage.success('已加入复盘')
  } catch {}
}
async function confirmDelete() {
  try {
    await ElMessageBox.confirm(card.value.child_count ? '删除当前卡片会同时删除其下方所有分支和对话记录。' : '确定删除当前知识卡片及其对话记录吗？', '删除知识卡片', { type: 'warning' })
    const result = await api.deleteKnowledgeCard(card.value.id, user.value.id)
    await refreshTree()
    await openCard(result.return_card_id)
    ElMessage.success(`已删除 ${result.deleted_count} 张卡片`)
  } catch (error) {
    if (error !== 'cancel') ElMessage.warning(error?.response?.data?.detail || '删除失败')
  }
}
function goBack() {
  const recordId = String(route.query.record_id || '')
  if (route.query.return_to === 'practice' && recordId && questionId.value) {
    router.push({ name: 'Practice', params: { id: questionId.value }, query: { record_id: recordId } })
    return
  }
  router.push('/practice-center')
}
</script>

<style scoped>
.exploration-page { min-height:100vh; box-sizing:border-box; padding:16px; display:grid; gap:12px; background:var(--surface-muted); }.focus-nav { display:flex; align-items:center; gap:9px; min-height:32px; color:var(--ink-soft); font-size:.86rem; font-weight:700; }.focus-nav span { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }.workspace { display:grid; grid-template-columns:minmax(320px,.88fr) minmax(0,1.24fr); height:calc(100vh - 76px); min-height:600px; gap:14px; }.tree-column { min-height:0; display:flex; }.tree-column :deep(.tree-panel) { flex:1; }.card-column { min-height:0; display:flex; flex-direction:column; gap:11px; padding:16px; border:1px solid var(--color-border); border-radius:18px; background:var(--surface-strong); box-shadow:var(--shadow-soft); overflow:hidden; }.question-context { display:flex; align-items:center; gap:9px; min-height:42px; padding:9px 11px; border:1px solid var(--color-border); border-radius:12px; background:var(--surface-muted); }.question-context span { flex:0 0 auto; color:var(--ink-faint); font-size:.72rem; font-weight:800; }.question-context strong,.question-context p { min-width:0; margin:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }.question-context strong { color:var(--ink-strong); font-size:.9rem; }.question-context p { flex:1; color:var(--ink-soft); font-size:.82rem; }.card-head { display:flex; justify-content:space-between; gap:12px; }.card-title-group { min-width:0; }.title-line { display:flex; align-items:center; gap:4px; }.title-line h2 { margin:0; color:var(--ink-strong); font-size:1.18rem; }.tag-row,.card-actions,.citations { display:flex; flex-wrap:wrap; gap:6px; }.tag-row { margin-top:7px; }.card-actions { justify-content:flex-end; align-content:flex-start; }.source-collapse { padding:0 12px; border:1px solid var(--color-border); border-radius:12px; }.source-content { padding-bottom:10px; color:var(--ink-soft); line-height:1.75; white-space:pre-wrap; }.messages { flex:1 1 0; min-height:180px; overflow:auto; display:flex; flex-direction:column; gap:13px; padding:4px; }.message-row { display:flex; gap:9px; max-width:90%; }.message-row.user { align-self:flex-end; flex-direction:row-reverse; }.avatar { width:30px; height:30px; flex:0 0 30px; display:grid; place-items:center; border-radius:50%; background:var(--brand-soft); color:var(--brand-700); font-size:10px; font-weight:800; }.user .avatar { background:#edf0f3; color:var(--ink-soft); }.message-body { min-width:0; }.bubble { padding:10px 12px; border:1px solid var(--color-border); border-radius:13px; background:#fff; line-height:1.75; word-break:break-word; }.user .bubble { border-color:rgba(var(--brand-rgb),.22); background:var(--brand-soft); }.citations { margin-top:8px; }.citations span { padding:2px 6px; border-radius:6px; color:var(--brand-700); background:rgba(var(--brand-rgb),.08); font-size:.68rem; }.message-tools,.composer>div { display:flex; align-items:center; justify-content:space-between; color:var(--ink-faint); font-size:.72rem; }.message-tools>div { display:flex; gap:3px; }.composer { display:grid; gap:7px; padding-top:10px; border-top:1px solid var(--color-border); }.selection-branch-button { position:fixed; z-index:2200; padding:8px 12px; border:1px solid var(--brand-500); border-radius:8px; background:var(--brand-600); color:#fff; box-shadow:0 8px 20px rgba(var(--brand-rgb),.26); font-size:13px; font-weight:600; cursor:pointer; }.selection-branch-button:hover { background:var(--brand-700); }
@media (max-width:980px) { .workspace { grid-template-columns:1fr; height:auto; min-height:0; }.tree-column { min-height:360px; }.card-column { min-height:580px; }.exploration-page { min-height:100%; }.card-actions { justify-content:flex-start; } } @media (max-width:640px) { .exploration-page { padding:10px; }.card-head,.question-context { align-items:flex-start; flex-direction:column; }.question-context p { width:100%; }.card-column { padding:13px; } }
</style>
