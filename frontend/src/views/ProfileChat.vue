<template>
  <div class="page-stack profile-page bits-ready">
    <!-- Appearance -->
    <section class="section-card appearance-section">
      <ThemePicker />
    </section>

    <!-- A. Identity Hero -->
    <section class="section-card profile-hero">
      <div class="hero-main">
        <div class="avatar-ring" aria-hidden="true">
          <span>{{ userInitial }}</span>
        </div>
        <div class="hero-copy">
          <div class="hero-title-row">
            <h2>{{ displayName }}</h2>
            <span class="status-pill" :class="completenessPillClass">
              完整度 <CountUp :value="completenessPercent" suffix="%" />
            </span>
          </div>
          <p class="hero-summary">{{ diagnosisSummary }}</p>
        </div>
        <div class="hero-actions">
          <button type="button" class="btn-primary" :disabled="loading" @click="openPortraitDialog">继续完善画像</button>
          <button type="button" class="btn-secondary" :disabled="loading" @click="refreshPortrait">检查更新</button>
          <button type="button" class="btn-text" @click="exportPortrait">导出 Markdown</button>
        </div>
      </div>
    </section>

    <!-- B. Portrait dimensions -->
    <section class="section-card portrait-section">
      <header class="block-head">
        <div>
          <h3>学习画像</h3>
          <p class="sub">{{ resolvedDimensionCount }}/8 个维度已有结论；已确认信息不会被单次学习行为直接覆盖。</p>
        </div>
      </header>
      <div class="dim-grid">
        <article
          v-for="item in portraitDimensions"
          :key="item.key"
          class="dim-item"
          :class="[item.tone, { filled: item.filled }]"
        >
          <div class="dim-icon">
            <el-icon><component :is="item.icon" /></el-icon>
          </div>
          <span class="dim-label">{{ item.label }}</span>
          <strong>{{ item.value }}</strong>
          <small>{{ item.evidence }}</small>
          <small>可信度 {{ item.confidence }}% · {{ item.confirmed ? '已确认' : '待确认' }}</small>
          <div class="dimension-actions">
            <button v-if="!item.confirmed && item.filled" type="button" class="btn-text" @click="confirmDimension(item)">确认</button>
            <button type="button" class="btn-text" @click="editDimension(item)">修改</button>
          </div>
        </article>
      </div>
    </section>

    <!-- C + D. Insight rail + diagnosis chat -->
    <section v-if="false" class="profile-layout">
      <aside class="insight-panel section-card">
        <div class="insight-block">
          <h3>系统总结</h3>
          <p class="insight-copy">{{ diagnosisSummary }}</p>
        </div>

        <div class="insight-block">
          <h3>下一步</h3>
          <div class="tag-wrap">
            <el-tag v-for="item in nextActions" :key="item" type="info" effect="plain">
              {{ item }}
            </el-tag>
          </div>
        </div>

        <div class="insight-block">
          <h3>诊断线索</h3>
          <div class="metric-row">
            <span>已练习题数</span>
            <strong>{{ stats.total_questions || 0 }}</strong>
          </div>
          <div class="metric-row">
            <span>总体正确率</span>
            <strong>{{ formatPercent(stats.accuracy || 0) }}</strong>
          </div>
          <div class="tag-panel">
            <span class="dim-label">薄弱环节</span>
            <div class="tag-wrap">
              <el-tag
                v-for="(wp, i) in weakPointList.slice(0, 6)"
                :key="'w' + i"
                type="danger"
                effect="plain"
              >
                {{ wp }}
              </el-tag>
              <span v-if="!weakPointList.length" class="empty-note">先聊聊你的难点，系统会慢慢补全。</span>
            </div>
          </div>
          <div class="tag-panel">
            <span class="dim-label">感兴趣科目</span>
            <div class="tag-wrap">
              <el-tag
                v-for="(interest, i) in subjectInterestList.slice(0, 6)"
                :key="'i' + i"
                effect="plain"
                type="primary"
              >
                {{ interest }}
              </el-tag>
              <span v-if="!subjectInterestList.length" class="empty-note">未填写</span>
            </div>
          </div>
        </div>

        <div class="insight-block">
          <h3>推荐切入点</h3>
          <button
            v-for="(prompt, i) in starterPrompts"
            :key="i"
            type="button"
            class="prompt-chip"
            @click="usePrompt(prompt)"
          >
            {{ prompt }}
          </button>
        </div>
      </aside>

      <section class="section-card chat-card">
        <div class="chat-topbar">
          <div>
            <strong>连续诊断对话</strong>
            <p>系统会保留最近对话，不会每次都从头开始。</p>
          </div>
          <div class="chat-topbar-side">
            <span class="completeness-mini">完整度 {{ completenessPercent }}%</span>
            <el-progress
              :percentage="completenessPercent"
              :stroke-width="6"
              :color="brandProgressColor"
              :show-text="false"
            />
          </div>
        </div>

        <div class="chat-messages" ref="msgContainer" @scroll="handleProfileScroll">
          <div
            v-for="(msg, i) in messages"
            :key="i"
            class="chat-msg"
            :class="msg.role"
          >
            <div class="msg-avatar">
              <span v-if="msg.role === 'assistant'">AI</span>
              <span v-else>我</span>
            </div>
            <div class="msg-bubble" v-html="DOMPurify.sanitize(renderMarkdown(msg.content))"></div>
          </div>

          <div v-if="loading" class="chat-msg assistant">
            <div class="msg-avatar"><span>AI</span></div>
            <div class="msg-bubble typing">
              <span class="dot"></span><span class="dot"></span><span class="dot"></span>
            </div>
          </div>
        </div>

        <div class="chat-input-row">
          <el-input
            v-model="inputMsg"
            placeholder="例如：我最近在学 Python，函数和列表题错得比较多。"
            @keyup.enter="sendMessage"
            :disabled="loading"
            size="large"
            type="textarea"
            :autosize="{ minRows: 1, maxRows: 4 }"
          />
          <el-button type="primary" @click="sendMessage" :loading="loading" size="large">
            发送
          </el-button>
        </div>

        <div v-if="suggestedQuestions.length" class="quick-questions">
          <span class="dim-label">建议继续补充：</span>
          <el-button
            v-for="(q, i) in suggestedQuestions"
            :key="i"
            size="small"
            round
            @click="usePrompt(q)"
          >
            {{ q }}
          </el-button>
        </div>
      </section>
    </section>

    <section class="profile-management section-card">
      <div class="management-block">
        <div>
          <h3>画像联动</h3>
          <p>学习路径、资源、AI 辅导和复盘会读取已确认或高可信的画像结论。</p>
        </div>
        <div class="recommendation-list">
          <button v-for="item in portraitRecommendations" :key="item.label" type="button" class="recommendation-item" @click="$router.push(item.path)">
            <strong>{{ item.label }}</strong><span>{{ item.description }}</span>
          </button>
        </div>
      </div>
      <div class="management-block history-block">
        <div><h3>更新依据与历史</h3><p>自动推断和手动确认都会留下记录，未覆盖的建议也会保留。</p></div>
        <article v-for="item in portraitHistory.slice(0, 5)" :key="`${item.at}-${item.dimension}`" class="history-item">
          <strong>{{ portraitLabel(item.dimension) }}</strong><span>{{ item.reason || '画像更新' }}</span><small>{{ formatDateTime(item.at) }}{{ item.applied === false ? ' · 已保留为建议' : '' }}</small>
        </article>
        <p v-if="!portraitHistory.length" class="empty-note">完成一次画像对话或学习活动后，这里会显示更新依据。</p>
      </div>
      <div class="management-block privacy-block">
        <div><h3>隐私与控制</h3><p>你可以控制行为更新和模块个性化读取。</p></div>
        <label><span><strong>画像自动更新</strong><small>根据练习、错题、复盘、资源、AI 问答和路径完成情况补充未确认维度。</small></span><el-switch v-model="portraitSettings.auto_update" @change="saveSettings" /></label>
        <label><span><strong>个性化推荐</strong><small>允许学习模块读取画像结论。</small></span><el-switch v-model="portraitSettings.personalized_recommendations" @change="saveSettings" /></label>
        <button type="button" class="btn-text danger" @click="resetPortrait">重置画像</button>
      </div>
    </section>

    <el-drawer v-model="portraitDrawerVisible" title="完善学习画像" direction="rtl" size="min(560px, 94vw)" :close-on-click-modal="false" @opened="scrollToBottom">
      <div class="portrait-dialog-intro"><span>一次只回答一个问题</span><h3>第 {{ dialogueTurns + 1 }} 轮画像对话</h3><p>对话进度会保存；你也可以随时修改或确认任意维度。</p></div>
      <div class="chat-card portrait-chat-drawer">
        <div class="chat-messages" ref="msgContainer" @scroll="handleProfileScroll">
          <div v-for="(msg, i) in messages" :key="i" class="chat-msg" :class="msg.role"><div class="msg-avatar"><span v-if="msg.role === 'assistant'">AI</span><span v-else>我</span></div><div class="msg-bubble" v-html="DOMPurify.sanitize(renderMarkdown(msg.content))"></div></div>
          <div v-if="loading" class="chat-msg assistant"><div class="msg-avatar"><span>AI</span></div><div class="msg-bubble typing"><span class="dot"></span><span class="dot"></span><span class="dot"></span></div></div>
        </div>
        <button v-if="!followLatest" type="button" class="latest-message-button" @click="scrollToLatest">回到最新</button>
        <div class="chat-input-row"><el-input v-model="inputMsg" placeholder="用自己的话回答即可，也可以补充或修正已有结论。" @keyup.enter="sendMessage" :disabled="loading" size="large" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" /><el-button type="primary" @click="sendMessage" :loading="loading" size="large">提交本题</el-button></div>
        <div v-if="suggestedQuestions.length" class="quick-questions"><span class="dim-label">下一题：</span><el-button v-for="(q, i) in suggestedQuestions.slice(0, 1)" :key="i" size="small" round @click="usePrompt(q)">{{ q }}</el-button></div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed, nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import api from '../api'
import ThemePicker from '../components/ui/ThemePicker.vue'
import { CountUp } from '../components/bits'
import { useTheme } from '../composables/useTheme'

const { themeId } = useTheme()
const brandProgressColor = computed(() => {
  // re-read CSS var when theme changes
  void themeId.value
  if (typeof window === 'undefined') return '#1c1b19'
  return getComputedStyle(document.documentElement).getPropertyValue('--brand-600').trim() || '#1c1b19'
})

const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const messages = ref([])
const inputMsg = ref('')
const loading = ref(false)
const followLatest = ref(true)
const currentProfile = ref(null)
const completeness = ref(0)
const suggestedQuestions = ref([])
const msgContainer = ref(null)
const stats = ref({ total_questions: 0, accuracy: 0 })
const portraitDrawerVisible = ref(false)
const portraitSettings = ref({ auto_update: true, personalized_recommendations: true })

const displayName = computed(() => user.value.username || '学习者')
const userInitial = computed(() => (displayName.value || '学')[0])
const completenessPercent = computed(() => Math.round((completeness.value || 0) * 100))
const completenessPillClass = computed(() => {
  const p = completenessPercent.value
  if (p >= 70) return 'success'
  if (p >= 35) return 'warning'
  return 'info'
})

const weakPointList = computed(() => normalizeList(currentProfile.value?.weak_points))
const subjectInterestList = computed(() => normalizeList(currentProfile.value?.subject_interests))

const profileSummary = computed(() => ({
  knowledgeBase: formatKnowledgeBase(currentProfile.value?.knowledge_base),
  cognitiveStyle: currentProfile.value?.cognitive_style || '待了解',
  learningPace: currentProfile.value?.learning_pace || '待了解',
  goalOrientation: currentProfile.value?.goal_orientation || '待了解',
}))

const portraitDimensions = computed(() => {
  const dimensions = currentProfile.value?.portrait_dimensions || {}
  const palette = [
    ['knowledge_base', '知识基础', 'Reading', 'tone-blue'], ['cognitive_style', '认知风格', 'Compass', 'tone-violet'],
    ['learning_pace', '学习节奏', 'Timer', 'tone-teal'], ['goal_orientation', '学习目标', 'Flag', 'tone-amber'],
    ['error_tendency', '易错倾向', 'Warning', 'tone-rose'], ['explanation_preference', '讲解偏好', 'ChatDotRound', 'tone-sky'],
    ['resource_preference', '资源偏好', 'Files', 'tone-blue'], ['study_time', '学习时间', 'Clock', 'tone-violet']
  ]
  return palette.map(([key, label, icon, tone]) => {
    const entry = dimensions[key] || {}
    const value = entry.value || '待了解'
    return {
      key, label, icon, tone, value, confirmed: Boolean(entry.confirmed),
      confidence: Math.round(Number(entry.confidence || 0) * 100),
      evidence: entry.evidence?.[0] || '等待更多学习依据',
      filled: value !== '待了解'
    }
  })
})

const legacyPortraitCards = computed(() => [
  {
    label: '知识基础',
    icon: 'Reading',
    tone: 'tone-blue',
    value: profileSummary.value.knowledgeBase,
    hint: '当前掌握层次',
    filled: profileSummary.value.knowledgeBase !== '待了解',
  },
  {
    label: '认知风格',
    icon: 'Compass',
    tone: 'tone-violet',
    value: profileSummary.value.cognitiveStyle,
    hint: '更偏理解还是演练',
    filled: profileSummary.value.cognitiveStyle !== '待了解',
  },
  {
    label: '学习节奏',
    icon: 'Timer',
    tone: 'tone-teal',
    value: profileSummary.value.learningPace,
    hint: '快节奏 or 慢精学',
    filled: profileSummary.value.learningPace !== '待了解',
  },
  {
    label: '学习目标',
    icon: 'Flag',
    tone: 'tone-amber',
    value: profileSummary.value.goalOrientation,
    hint: '提分 / 竞赛 / 项目',
    filled: profileSummary.value.goalOrientation !== '待了解',
  },
  {
    label: '薄弱环节',
    icon: 'Warning',
    tone: 'tone-rose',
    value: weakPointList.value[0] || '待了解',
    hint: weakPointList.value.length > 1 ? `另有 ${weakPointList.value.length - 1} 个待强化点` : '待补充错因',
    filled: weakPointList.value.length > 0,
  },
  {
    label: '兴趣方向',
    icon: 'Star',
    tone: 'tone-sky',
    value: subjectInterestList.value[0] || '待了解',
    hint: subjectInterestList.value.length > 1 ? `另有 ${subjectInterestList.value.length - 1} 个兴趣科目` : '待补充科目兴趣',
    filled: subjectInterestList.value.length > 0,
  },
])

const resolvedDimensionCount = computed(() => portraitDimensions.value.filter(item => item.filled).length)
const dialogueTurns = computed(() => messages.value.filter(item => item.role === 'user').length)
const portraitHistory = computed(() => currentProfile.value?.portrait_history || [])
const portraitRecommendations = computed(() => currentProfile.value?.recommendations || [])

const summaryMetrics = computed(() => [
  { label: '完整度', value: completenessPercent.value, unit: '%' },
  { label: '已识别', value: `${resolvedDimensionCount.value}/6`, unit: '' },
  { label: '对话', value: dialogueTurns.value, unit: '轮' },
  { label: '练习', value: stats.value.total_questions || 0, unit: '题' },
])

const diagnosisSummary = computed(() => {
  const parts = []
  if (subjectInterestList.value.length) parts.push(`当前更关注 ${subjectInterestList.value.join('、')}`)
  if (weakPointList.value.length) parts.push(`主要薄弱点集中在 ${weakPointList.value.join('、')}`)
  if (profileSummary.value.learningPace !== '待了解') parts.push(`节奏：${profileSummary.value.learningPace}`)
  if (profileSummary.value.goalOrientation !== '待了解') parts.push(`当前目标偏向「${profileSummary.value.goalOrientation}」`)
  return parts.length
    ? `${parts.join('；')}。`
    : '当前画像还在补全阶段，继续补充你的学习目标、节奏和薄弱点后，系统会生成更稳定的个性化建议。'
})

const nextActions = computed(() => {
  const actions = []
  if (!subjectInterestList.value.length) actions.push('补充正在学习的课程与知识点')
  if (!weakPointList.value.length) actions.push('说明最近最常出错的题型或章节')
  if (stats.value.total_questions < 10) actions.push('先完成一轮基础练习，方便系统建立判断')
  if (profileSummary.value.goalOrientation === '待了解') actions.push('补充学习目标，便于后续路径规划')
  return actions.length
    ? actions.slice(0, 4)
    : ['画像已较完整，可以去学习路径页生成阶段计划', '也可以进入 AI 辅导继续针对难点提问']
})

const starterPrompts = computed(() => {
  const prompts = [
    '我目前主要在学 Python，函数和列表经常出错',
    '我准备考试，想提高做题正确率',
    '我学得比较慢，喜欢先听解释再做题',
  ]
  if (stats.value.total_questions > 0) {
    prompts.unshift('你结合我的做题进度，帮我判断薄弱点')
  }
  return prompts
})

onMounted(async () => {
  await loadProfileAndHistory()
})

async function loadProfileAndHistory() {
  loading.value = true
  try {
    const res = await api.getProfile(user.value.id)
    if (res.exists && res.profile) {
      currentProfile.value = res.profile
      completeness.value = res.profile.profile_completeness || 0
      portraitSettings.value = { auto_update: true, personalized_recommendations: true, ...(res.profile.portrait_settings || {}) }
      messages.value = res.profile.chat_history?.length
        ? res.profile.chat_history.map(normalizeAssistantMessage)
        : [{ role: 'assistant', content: '继续补充画像：最近哪里最吃力？' }]
      suggestedQuestions.value = inferSuggestedQuestions()
    } else {
      const initRes = await api.initProfile(user.value.id)
      if (initRes.initial_message) {
        messages.value = [{ role: 'assistant', content: normalizeAssistantContent(initRes.initial_message) }]
      }
      suggestedQuestions.value = initRes.next_questions || []
      await loadProfileOnly()
    }
  } catch {
    messages.value = [{ role: 'assistant', content: '正在学什么？哪里最吃力？' }]
    suggestedQuestions.value = inferSuggestedQuestions()
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

async function loadProfileOnly() {
  try {
    const res = await api.getProfile(user.value.id)
    if (res.exists && res.profile) {
      currentProfile.value = res.profile
      completeness.value = res.profile.profile_completeness || 0
      portraitSettings.value = { auto_update: true, personalized_recommendations: true, ...(res.profile.portrait_settings || {}) }
    }
  } catch {}
}

async function loadStats() {
  try {
    stats.value = await api.getPracticeStatistics(user.value.id)
  } catch {}
}

async function sendMessage() {
  const msg = inputMsg.value.trim()
  if (!msg || loading.value) return

  messages.value.push({ role: 'user', content: msg })
  inputMsg.value = ''
  suggestedQuestions.value = []
  loading.value = true
  scrollToBottom()

  try {
    const res = await api.profileChat(user.value.id, msg)
    messages.value.push({ role: 'assistant', content: normalizeAssistantContent(res.response || '') })
    suggestedQuestions.value = res.next_questions?.length ? res.next_questions : inferSuggestedQuestions()
    if (res.completeness !== undefined) completeness.value = res.completeness
    await loadProfileOnly()
  } catch {
    messages.value.push({ role: 'assistant', content: '抱歉，这一轮诊断没有成功。你可以换个说法，我继续接着分析。' })
    suggestedQuestions.value = inferSuggestedQuestions()
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

async function restartProfile() {
  loading.value = true
  try {
    const res = await api.initProfile(user.value.id)
    messages.value = res.initial_message ? [{ role: 'assistant', content: normalizeAssistantContent(res.initial_message) }] : []
    suggestedQuestions.value = res.next_questions || []
    await loadProfileOnly()
    ElMessage.success('画像已重新初始化')
  } catch {
    ElMessage.error('初始化失败，请稍后重试')
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

function openPortraitDialog() {
  portraitDrawerVisible.value = true
}

async function refreshPortrait() {
  try {
    const result = await api.refreshProfile(user.value.id)
    currentProfile.value = result.profile
    completeness.value = result.profile.profile_completeness || 0
    portraitSettings.value = { auto_update: true, personalized_recommendations: true, ...(result.profile.portrait_settings || {}) }
    ElMessage.success('已根据最新学习记录检查画像')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '画像更新失败')
  }
}

async function confirmDimension(item) {
  try {
    const result = await api.confirmProfileDimension(user.value.id, item.key)
    currentProfile.value = result.profile
    completeness.value = result.profile.profile_completeness || 0
    ElMessage.success('已确认，系统会保护这项结论')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '确认失败')
  }
}

async function editDimension(item) {
  try {
    const { value } = await ElMessageBox.prompt(`填写“${item.label}”的当前结论`, '修改学习画像', {
      inputValue: item.value === '待了解' ? '' : item.value,
      confirmButtonText: '保存并确认', cancelButtonText: '取消', inputPattern: /\S/,
      inputErrorMessage: '请输入画像结论'
    })
    const result = await api.updateProfileDimension(user.value.id, item.key, { value, confirmed: true })
    currentProfile.value = result.profile
    completeness.value = result.profile.profile_completeness || 0
    ElMessage.success('画像已更新并确认')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error('保存画像失败')
  }
}

async function saveSettings() {
  try {
    const result = await api.updateProfileSettings(user.value.id, portraitSettings.value)
    currentProfile.value = result.profile
    portraitSettings.value = { auto_update: true, personalized_recommendations: true, ...(result.profile.portrait_settings || {}) }
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '设置保存失败')
  }
}

async function exportPortrait() {
  try {
    const result = await api.exportProfile(user.value.id)
    const profile = result.profile || {}
    const dimensions = profile.portrait_dimensions || {}
    const lines = [
      `# ${displayName.value}的学习画像`, '',
      `- 导出时间：${formatDateTime(result.exported_at)}`,
      `- 画像完整度：${Math.round(Number(profile.profile_completeness || 0) * 100)}%`,
      '', '## 画像维度', ''
    ]
    portraitDimensions.value.forEach((item) => {
      const entry = dimensions[item.key] || {}
      lines.push(`### ${item.label}`, `- 当前结论：${entry.value || '待了解'}`, `- 判断依据：${(entry.evidence || []).join('；') || '暂无'}`, `- 可信程度：${Math.round(Number(entry.confidence || 0) * 100)}%`, `- 用户确认：${entry.confirmed ? '是' : '否'}`, '')
    })
    const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `学习画像-${new Date().toISOString().slice(0, 10)}.md`
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success('Markdown 画像报告已导出')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '导出失败')
  }
}

async function resetPortrait() {
  try {
    await ElMessageBox.confirm('重置后会清空画像结论和对话进度，并暂时关闭自动更新。是否继续？', '重置学习画像', {
      confirmButtonText: '重置', cancelButtonText: '取消', type: 'warning'
    })
  } catch {
    return
  }
  try {
    const result = await api.resetProfile(user.value.id)
    currentProfile.value = result.profile
    completeness.value = result.profile.profile_completeness || 0
    portraitSettings.value = { auto_update: true, personalized_recommendations: true, ...(result.profile.portrait_settings || {}) }
    messages.value = [{ role: 'assistant', content: '画像已重置。准备好后，告诉我你当前最想解决的学习问题。' }]
    portraitDrawerVisible.value = true
    ElMessage.success('画像已重置，可重新开始对话构建')
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '重置失败')
  }
}

function inferSuggestedQuestions() {
  const prompts = []
  if (!currentProfile.value?.knowledge_base) prompts.push('你现在主要学到哪一章了？')
  if (!weakPointList.value.length) prompts.push('哪类题最容易让你卡住？')
  if (!currentProfile.value?.goal_orientation) prompts.push('你更偏向考试提分、竞赛还是兴趣学习？')
  if (!currentProfile.value?.learning_pace) prompts.push('你喜欢快速刷题还是慢一点吃透？')
  return prompts.slice(0, 3)
}

function usePrompt(prompt) {
  inputMsg.value = prompt
  sendMessage()
}

function scrollToBottom() {
  nextTick(() => {
    if (msgContainer.value && followLatest.value) {
      msgContainer.value.scrollTop = msgContainer.value.scrollHeight
    }
  })
}

function handleProfileScroll() {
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

function renderMarkdown(text) {
  if (!text) return ''
  return marked(text)
}

function normalizeAssistantMessage(message) {
  if (!message || message.role !== 'assistant') return message
  return { ...message, content: normalizeAssistantContent(message.content) }
}

function normalizeAssistantContent(content) {
  if (typeof content !== 'string') return content
  const trimmed = content.trim()
  if (!trimmed.startsWith('{')) return content
  try {
    const parsed = JSON.parse(trimmed)
    if (parsed && typeof parsed.response === 'string') return parsed.response
  } catch {}
  return content
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(1)}%`
}

function portraitLabel(key) {
  return portraitDimensions.value.find(item => item.key === key)?.label || (key === 'all' ? '全部画像' : '画像更新')
}

function formatDateTime(value) {
  if (!value) return '刚刚'
  const time = new Date(value)
  return Number.isNaN(time.getTime()) ? String(value) : time.toLocaleString('zh-CN', { hour12: false })
}

function formatKnowledgeBase(value) {
  if (!value) return '待了解'
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return value.join('、') || '待了解'
  if (typeof value === 'object') {
    return Object.entries(value).map(([key, val]) => `${key}:${val}`).join('；') || '待了解'
  }
  return String(value)
}

function normalizeList(value) {
  if (!value) return []
  if (Array.isArray(value)) return value.filter(Boolean)
  if (typeof value === 'string') {
    return value
      .split(/[、,，；;]/)
      .map(item => item.trim())
      .filter(Boolean)
  }
  return []
}

</script>

<style scoped>
.appearance-section {
  padding: 18px 18px 16px;
}

.profile-hero {
  display: grid;
  gap: 16px;
}

.hero-main {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 16px;
  align-items: start;
}

.avatar-ring {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--brand-500), var(--brand-700));
  display: grid;
  place-items: center;
  color: var(--brand-on, #fff);
  font-size: 22px;
  font-weight: 800;
  flex-shrink: 0;
}

.hero-copy {
  min-width: 0;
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
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
  align-items: center;
}

.portrait-section .block-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 14px;
}

.portrait-section h3,
.insight-block h3 {
  margin: 0;
  font-size: 1rem;
  color: var(--ink-strong);
}

.sub {
  margin: 4px 0 0;
  color: var(--color-muted);
  font-size: 13px;
}

.dim-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.dim-item {
  position: relative;
  min-height: 184px;
  padding: 12px 12px 14px;
  background: var(--surface-base);
  border: 1px solid rgba(214, 221, 234, 0.66);
  border-radius: 16px;
  overflow: hidden;
}

.dim-item.filled {
  border-color: rgba(174, 193, 224, 0.72);
}

.dim-item::after {
  content: "";
  position: absolute;
  inset: auto -16px -20px auto;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  opacity: 0.5;
  pointer-events: none;
}

.dim-icon {
  display: grid;
  width: 30px;
  height: 30px;
  place-items: center;
  margin-bottom: 8px;
  border-radius: 10px;
  background: var(--surface-base);
  border: 1px solid var(--line-soft);
}

.tone-blue .dim-icon { color: #3f72df; }
.tone-blue::after { background: radial-gradient(circle, rgba(115, 157, 239, 0.26), transparent 68%); }
.tone-violet .dim-icon { color: #7a63dd; }
.tone-violet::after { background: radial-gradient(circle, rgba(155, 129, 235, 0.24), transparent 68%); }
.tone-teal .dim-icon { color: #1f8f8b; }
.tone-teal::after { background: radial-gradient(circle, rgba(113, 203, 196, 0.24), transparent 68%); }
.tone-amber .dim-icon { color: #c28728; }
.tone-amber::after { background: radial-gradient(circle, rgba(236, 193, 113, 0.24), transparent 68%); }
.tone-rose .dim-icon { color: #d46c7f; }
.tone-rose::after { background: radial-gradient(circle, rgba(235, 144, 165, 0.22), transparent 68%); }
.tone-sky .dim-icon { color: #4b83d9; }
.tone-sky::after { background: radial-gradient(circle, rgba(128, 174, 242, 0.24), transparent 68%); }

.dim-item strong,
.dim-item small,
.dim-label {
  position: relative;
  z-index: 1;
}

.dim-label {
  display: block;
  margin-bottom: 4px;
  color: var(--color-muted);
  font-size: 12px;
}

.dim-item strong {
  line-height: 1.5;
  font-size: 13px;
  color: var(--ink-strong);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.dim-item small {
  display: block;
  margin-top: 6px;
  color: var(--color-muted);
  line-height: 1.5;
  font-size: 11px;
}

.dimension-actions {
  position: relative;
  z-index: 1;
  display: flex;
  gap: 8px;
  margin-top: 8px;
}

.dimension-actions .btn-text {
  min-height: auto;
  padding: 0;
  font-size: 0.72rem;
}

.profile-management {
  display: grid;
  grid-template-columns: 1.05fr 1.2fr 1fr;
  gap: 16px;
}

.management-block {
  display: grid;
  align-content: start;
  gap: 11px;
  padding: 4px;
}

.management-block + .management-block {
  padding-left: 20px;
  border-left: 1px solid var(--line-default);
}

.management-block h3 {
  margin: 0;
  color: var(--ink-strong);
  font-size: 0.96rem;
}

.management-block > div > p,
.management-block > p {
  margin: 5px 0 0;
  color: var(--ink-soft);
  font-size: 0.77rem;
  line-height: 1.65;
}

.recommendation-list {
  display: grid;
  gap: 8px;
}

.recommendation-item {
  display: grid;
  gap: 3px;
  width: 100%;
  padding: 10px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
  background: var(--surface-muted);
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.recommendation-item:hover { border-color: var(--brand-500); }
.recommendation-item strong { color: var(--ink-strong); font-size: 0.8rem; }
.recommendation-item span { color: var(--ink-soft); font-size: 0.71rem; line-height: 1.45; }

.history-item {
  display: grid;
  gap: 3px;
  padding-bottom: 9px;
  border-bottom: 1px solid var(--line-soft);
}

.history-item strong { color: var(--ink-strong); font-size: 0.78rem; }
.history-item span, .history-item small { color: var(--ink-soft); font-size: 0.72rem; line-height: 1.45; }

.privacy-block label {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  padding: 8px 0;
}

.privacy-block label strong, .privacy-block label small { display: block; }
.privacy-block label strong { color: var(--ink-strong); font-size: 0.78rem; }
.privacy-block label small { margin-top: 3px; color: var(--ink-soft); font-size: 0.7rem; line-height: 1.45; }
.privacy-block .danger { justify-self: start; color: var(--danger-500); }

.portrait-dialog-intro { padding: 2px 2px 14px; }
.portrait-dialog-intro span { color: var(--brand-700); font-size: 0.75rem; }
.portrait-dialog-intro h3 { margin: 5px 0; color: var(--ink-strong); }
.portrait-dialog-intro p { margin: 0; color: var(--ink-soft); font-size: 0.8rem; line-height: 1.6; }
.portrait-chat-drawer { border: 0; box-shadow: none; padding: 0; }

.profile-layout {
  display: grid;
  grid-template-columns: minmax(260px, 300px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.insight-panel {
  display: grid;
  gap: 18px;
  align-content: start;
}

.insight-block h3 {
  margin-bottom: 10px;
}

.insight-copy {
  margin: 0;
  color: var(--ink-default);
  line-height: 1.75;
  font-size: 13px;
}

.metric-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 13px;
}

.metric-row strong {
  color: var(--color-text);
}

.tag-panel {
  margin-top: 12px;
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.empty-note {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.7;
}

.prompt-chip {
  width: 100%;
  margin-top: 8px;
  padding: 11px 12px;
  text-align: left;
  background: var(--surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  cursor: pointer;
  color: var(--ink-default);
  font: inherit;
  font-size: 13px;
  line-height: 1.5;
  transition: border-color 0.2s ease, background 0.2s ease;
}

.prompt-chip:first-of-type {
  margin-top: 0;
}

.prompt-chip:hover {
  border-color: var(--line-strong);
  background: var(--brand-tint);
}

.chat-card {
  display: flex;
  flex-direction: column;
  height: min(70vh, calc(100vh - 320px));
  min-height: 480px;
  padding: 0 !important;
  overflow: hidden;
}

.chat-topbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  padding: 16px 18px 12px;
  border-bottom: 1px solid var(--color-border);
}

.chat-topbar strong {
  display: block;
  color: var(--ink-strong);
}

.chat-topbar p {
  margin: 4px 0 0;
  color: var(--color-muted);
  font-size: 13px;
}

.chat-topbar-side {
  width: 140px;
  display: grid;
  gap: 6px;
  flex-shrink: 0;
}

.completeness-mini {
  font-size: 12px;
  color: var(--color-muted);
  text-align: right;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.latest-message-button {
  align-self: center;
  margin: -6px 0 8px;
  padding: 6px 12px;
  border: 1px solid var(--line-default);
  border-radius: 999px;
  color: var(--brand-700);
  background: var(--surface-default);
  font-size: 0.76rem;
  font-weight: 650;
  cursor: pointer;
}

.latest-message-button:hover {
  border-color: var(--brand-400);
  background: var(--surface-tint);
}

.chat-msg {
  display: flex;
  gap: 10px;
  max-width: 86%;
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
}

.msg-bubble :deep(p) {
  margin: 0;
}

.msg-bubble :deep(p + p) {
  margin-top: 0.6em;
}

.chat-msg.user .msg-bubble {
  background: var(--brand-600);
  color: #fff;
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
  animation: bounce 1.4s infinite ease-in-out both;
}

.dot:nth-child(2) {
  animation-delay: 0.16s;
}

.dot:nth-child(3) {
  animation-delay: 0.32s;
}

@keyframes bounce {
  0%,
  80%,
  100% {
    transform: scale(0.6);
    opacity: 0.4;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}

.chat-input-row {
  display: flex;
  gap: 10px;
  padding: 14px 16px;
  border-top: 1px solid var(--color-border);
  align-items: flex-end;
}

.chat-input-row .el-input {
  flex: 1;
}

.quick-questions {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px 14px;
  border-top: 1px solid var(--color-border);
  flex-wrap: wrap;
}

@media (max-width: 1200px) {
  .dim-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {
  .hero-main {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .hero-actions {
    grid-column: 1 / -1;
    justify-content: flex-start;
  }

  .profile-layout {
    grid-template-columns: 1fr;
  }

  .chat-card {
    order: -1;
    height: min(62vh, calc(100vh - 280px));
    min-height: 420px;
  }
}

@media (max-width: 760px) {
  .dim-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hero-actions {
    width: 100%;
  }

  .hero-actions .btn-secondary,
  .hero-actions .btn-text {
    flex: 1 1 auto;
  }

  .chat-topbar,
  .chat-input-row {
    flex-direction: column;
    align-items: stretch;
  }

  .chat-topbar-side {
    width: 100%;
  }

  .completeness-mini {
    text-align: left;
  }

  .chat-msg {
    max-width: 94%;
  }
}
</style>
