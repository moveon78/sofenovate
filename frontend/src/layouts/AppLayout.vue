<template>
  <div class="app-shell">
    <aside
      ref="sidebarRef"
      class="app-sidebar"
      aria-label="主导航"
      @pointermove="onDockMove"
      @pointerleave="onDockLeave"
    >
      <div class="sidebar-scroll">
        <div class="nav-group">
          <el-menu :default-active="activeMenu" class="side-menu">
            <el-menu-item
              v-for="item in primaryNavItems"
              :key="item.path"
              :index="item.path"
              @click="navigateMain(item.path)"
            >
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.label }}</span>
            </el-menu-item>
          </el-menu>
        </div>

        <div class="nav-group secondary-group">
          <div class="nav-label">更多</div>
          <el-menu :default-active="activeMenu" class="side-menu">
            <el-menu-item
              v-for="item in moreNavItems"
              :key="item.path"
              :index="item.path"
              @click="navigateMain(item.path)"
            >
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.label }}</span>
            </el-menu-item>
          </el-menu>
        </div>
      </div>
    </aside>

    <div class="app-main">
      <!-- 右上角账户：替代整条顶栏 -->
      <div class="account-dock">
        <div class="desktop-subject-switcher subject-switcher">
          <span>当前学科</span>
          <el-select
            v-model="selectedSubject"
            :disabled="switching || generating"
            placeholder="选择学科"
            @change="handleSubjectChange"
          >
            <el-option-group label="已有路径">
              <el-option v-for="item in existingSubjects" :key="item.subject" :label="item.subject" :value="item.subject" />
            </el-option-group>
            <el-option-group v-if="newSubjects.length" label="新学科">
              <el-option v-for="item in newSubjects" :key="item.subject" :label="item.subject" :value="item.subject" />
            </el-option-group>
          </el-select>
        </div>
        <div class="account-menu-root" ref="accountRootRef">
          <button
            type="button"
            class="account-trigger"
            :class="{ open: menuOpen }"
            :aria-expanded="menuOpen"
            aria-haspopup="menu"
            aria-label="打开账户菜单"
            @click="toggleAccountMenu"
          >
            <span class="account-avatar" aria-hidden="true">{{ userInitial }}</span>
            <span class="account-meta">
              <strong>{{ displayName }}</strong>
              <em>{{ accountHint }}</em>
            </span>
            <el-icon class="account-caret"><ArrowDown /></el-icon>
          </button>

          <Teleport to="body">
            <Transition name="account-scrim">
              <div
                v-if="menuOpen"
                class="account-scrim"
                aria-hidden="true"
                @click="closeDropdown"
              />
            </Transition>
            <Transition name="account-fly">
              <div
                v-if="menuOpen"
                class="account-flyout"
                :style="flyoutStyle"
                role="menu"
                @keydown.esc="closeDropdown"
              >
                <div class="account-panel" :class="{ ready: menuOpen }">
                  <div class="account-panel-head account-stagger" style="--i: 0">
                    <span class="account-avatar lg" aria-hidden="true">{{ userInitial }}</span>
                    <div class="account-panel-copy">
                      <strong>{{ displayName }}</strong>
                      <span>{{ accountSubline }}</span>
                    </div>
                  </div>

                  <div class="mobile-subject-switcher subject-switcher account-stagger" style="--i: 1">
                    <span>当前学科</span>
                    <el-select
                      v-model="selectedSubject"
                      :disabled="switching || generating"
                      placeholder="选择学科"
                      @change="handleSubjectChange"
                    >
                      <el-option-group label="已有路径">
                        <el-option v-for="item in existingSubjects" :key="item.subject" :label="item.subject" :value="item.subject" />
                      </el-option-group>
                      <el-option-group v-if="newSubjects.length" label="新学科">
                        <el-option v-for="item in newSubjects" :key="item.subject" :label="item.subject" :value="item.subject" />
                      </el-option-group>
                    </el-select>
                  </div>

                  <div class="account-panel-section">
                    <button type="button" class="account-item account-stagger" style="--i: 1" role="menuitem" @click="goProfile">
                      <el-icon><UserFilled /></el-icon>
                      <span class="account-item-text">
                        <strong>学情画像</strong>
                        <em>查看完整度与学习偏好</em>
                      </span>
                      <span class="account-item-chevron" aria-hidden="true">›</span>
                    </button>
                    <button type="button" class="account-item account-stagger" style="--i: 2" role="menuitem" @click="goAnalytics">
                      <el-icon><DataAnalysis /></el-icon>
                      <span class="account-item-text">
                        <strong>学习分析</strong>
                        <em>正确率与薄弱点</em>
                      </span>
                      <span class="account-item-chevron" aria-hidden="true">›</span>
                    </button>
                    <button type="button" class="account-item account-stagger" style="--i: 3" role="menuitem" @click="goSetup">
                      <el-icon><Setting /></el-icon>
                      <span class="account-item-text">
                        <strong>学习设置</strong>
                        <em>科目与引导偏好</em>
                      </span>
                      <span class="account-item-chevron" aria-hidden="true">›</span>
                    </button>
                  </div>

                  <div class="account-panel-section account-theme-section account-stagger" style="--i: 4" @click.stop>
                    <ThemePicker
                      compact
                      density="dense"
                      title="主题色"
                      subtitle="全局生效 · 自动保存"
                      @change="onThemeChange"
                    />
                  </div>

                  <div class="account-panel-foot account-stagger" style="--i: 5">
                    <button type="button" class="account-item danger" role="menuitem" @click="logout">
                      <el-icon><SwitchButton /></el-icon>
                      <span class="account-item-text">
                        <strong>退出登录</strong>
                        <em>清除本机会话</em>
                      </span>
                    </button>
                  </div>
                </div>
              </div>
            </Transition>
          </Teleport>
        </div>
      </div>

      <nav class="mobile-nav" aria-label="主导航">
        <button
          v-for="item in mobileNavItems"
          :key="item.path"
          :class="{ active: activeMenu === item.path }"
          type="button"
          @click="navigateMain(item.path)"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </button>
      </nav>

      <main class="page-content">
        <slot />
      </main>

      <el-dialog v-model="setupDialogVisible" title="创建学科学习路径" width="min(92vw, 460px)" :close-on-click-modal="!generating" @closed="restoreSubjectSelection">
        <p class="setup-subject">为 <strong>{{ pendingSubject }}</strong> 选择学习目标</p>
        <el-radio-group v-model="selectedGoal" class="goal-list" :disabled="generating">
          <el-radio v-for="goal in onboardingGoals" :key="goal.value" :value="goal.value" border>
            {{ goal.label }} · {{ goal.description }}
          </el-radio>
        </el-radio-group>
        <PathGenerationProgress :state="generationState" @retry="confirmSubjectSetup" />
        <template #footer>
          <el-button :disabled="generating" @click="cancelSubjectSetup">取消</el-button>
          <el-button type="primary" :loading="generating" @click="confirmSubjectSetup">生成并切换</el-button>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { useSubjectContext } from '../composables/useSubjectContext'
import { buildSubjectQuery, subjectNeedsSetup } from '../utils/subjectContext.mjs'
import { planLearningPathForUser } from '../utils/learningContext'
import { buildGuidedProfileMessage, markSetupComplete, onboardingGoals } from '../config/onboarding'
import PathGenerationProgress from '../components/PathGenerationProgress.vue'
import ThemePicker from '../components/ui/ThemePicker.vue'
import {
  advancePathGeneration,
  createPathGenerationState,
  failPathGeneration
} from '../utils/pathGeneration.mjs'

const route = useRoute()
const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const menuOpen = ref(false)
const accountRootRef = ref(null)
const sidebarRef = ref(null)
const flyoutStyle = ref({})
const selectedSubject = ref('')
const previousSubject = ref('')
const pendingSubject = ref('')
const selectedGoal = ref(onboardingGoals[0].value)
const setupDialogVisible = ref(false)
const generating = ref(false)
const generationState = ref(createPathGenerationState())
const {
  context,
  currentSubject,
  currentPath,
  subjectOptions,
  switching,
  loadContext,
  switchContext,
  resetContext
} = useSubjectContext()

const existingSubjects = computed(() => subjectOptions.value.filter(item => !subjectNeedsSetup(item.subject, subjectOptions.value)))
const newSubjects = computed(() => subjectOptions.value.filter(item => subjectNeedsSetup(item.subject, subjectOptions.value)))

/* ── Vue Bits Dock–style icon magnification (icons only; menu always visible) ── */
const DOCK_DISTANCE = 110
const DOCK_BASE = 1
const DOCK_MAG = 1.28
const DOCK_SPRING = { mass: 0.12, stiffness: 160, damping: 14 }
let dockMouseY = Infinity
let dockScales = []
let dockVels = []
let dockTargets = []
let dockItems = []
let dockRaf = 0
let dockRunning = false
let dockLastTs = 0
let dockReduced = false

function collectDockItems() {
  const root = sidebarRef.value
  if (!root) return
  dockItems = Array.from(root.querySelectorAll('.side-menu .el-menu-item'))
  const n = dockItems.length
  while (dockScales.length < n) {
    dockScales.push(DOCK_BASE)
    dockVels.push(0)
    dockTargets.push(DOCK_BASE)
  }
  dockScales.length = n
  dockVels.length = n
  dockTargets.length = n
  paintDock()
}

function dockTarget(dist) {
  if (!Number.isFinite(dist)) return DOCK_BASE
  const clamped = Math.max(-DOCK_DISTANCE, Math.min(DOCK_DISTANCE, dist))
  const t = 1 - Math.abs(clamped) / DOCK_DISTANCE
  return DOCK_BASE + (DOCK_MAG - DOCK_BASE) * t
}

function recomputeDockTargets() {
  for (let i = 0; i < dockItems.length; i++) {
    const el = dockItems[i]
    if (!el || !Number.isFinite(dockMouseY)) {
      dockTargets[i] = DOCK_BASE
      continue
    }
    const rect = el.getBoundingClientRect()
    dockTargets[i] = dockTarget(dockMouseY - (rect.top + rect.height / 2))
  }
}

function paintDock() {
  for (let i = 0; i < dockItems.length; i++) {
    const el = dockItems[i]
    if (!el) continue
    const s = Number.isFinite(dockScales[i]) ? dockScales[i] : DOCK_BASE
    el.style.setProperty('--dock-scale', Math.max(0.85, s).toFixed(4))
  }
}

function stepDock(dt) {
  const { mass, stiffness, damping } = DOCK_SPRING
  let moving = false
  for (let i = 0; i < dockItems.length; i++) {
    const x = dockScales[i] ?? DOCK_BASE
    const target = dockTargets[i] ?? DOCK_BASE
    const force = -stiffness * (x - target) - damping * (dockVels[i] || 0)
    dockVels[i] = (dockVels[i] || 0) + (force / mass) * dt
    dockScales[i] = x + dockVels[i] * dt
    if (Math.abs(dockScales[i] - target) > 0.0008 || Math.abs(dockVels[i]) > 0.0008) {
      moving = true
    } else {
      dockScales[i] = target
      dockVels[i] = 0
    }
  }
  paintDock()
  return moving
}

function dockLoop(ts) {
  if (!dockRunning) return
  if (!dockLastTs) dockLastTs = ts
  const dt = Math.min(0.032, (ts - dockLastTs) / 1000) || 0.016
  dockLastTs = ts
  recomputeDockTargets()
  const moving = stepDock(dt)
  if (moving || Number.isFinite(dockMouseY)) {
    dockRaf = requestAnimationFrame(dockLoop)
  } else {
    dockRunning = false
    dockRaf = 0
    dockLastTs = 0
  }
}

function ensureDockLoop() {
  if (dockReduced) return
  if (!dockRunning) {
    dockRunning = true
    dockLastTs = 0
    dockRaf = requestAnimationFrame(dockLoop)
  }
}

function onDockMove(e) {
  if (dockReduced) return
  if (!dockItems.length) collectDockItems()
  dockMouseY = e.clientY
  ensureDockLoop()
}

function onDockLeave() {
  dockMouseY = Infinity
  for (let i = 0; i < dockTargets.length; i++) dockTargets[i] = DOCK_BASE
  ensureDockLoop()
}

watch(currentSubject, (subject) => {
  if (!setupDialogVisible.value) selectedSubject.value = subject || ''
}, { immediate: true })

onMounted(async () => {
  window.addEventListener('resize', onWindowResize)
  window.addEventListener('scroll', onWindowResize, true)
  document.addEventListener('keydown', onDocKeydown)
  dockReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  nextTick(() => collectDockItems())
  if (!user.value.id) return
  try {
    await loadContext(api, user.value.id)
    selectedSubject.value = currentSubject.value || ''
  } catch (error) {
    console.error(error)
  }
})

const primaryNavItems = [
  { path: '/home', label: '今日', icon: 'HomeFilled' },
  { path: '/learn', label: '学习', icon: 'Guide' },
  { path: '/practice-center', label: '练习', icon: 'Reading' },
  { path: '/resources', label: '资源', icon: 'FolderOpened' },
  { path: '/tutor', label: '辅导', icon: 'ChatDotRound' },
  { path: '/profile', label: '我的', icon: 'UserFilled' }
]

const moreNavItems = [
  { path: '/analytics', label: '分析', icon: 'DataAnalysis' },
  { path: '/knowledge-graph', label: '图谱', icon: 'Connection' },
  { path: '/resources/manage', label: '上传', icon: 'UploadFilled' }
]

const mobileNavItems = [
  { path: '/home', label: '今日', icon: 'HomeFilled' },
  { path: '/learn', label: '学习', icon: 'Guide' },
  { path: '/practice-center', label: '练习', icon: 'Reading' },
  { path: '/resources', label: '资源', icon: 'FolderOpened' },
  { path: '/tutor', label: '辅导', icon: 'ChatDotRound' },
  { path: '/profile', label: '我的', icon: 'UserFilled' }
]

const activeMenu = computed(() => {
  if (route.path.startsWith('/practice/')) return '/practice-center'
  if (route.path.startsWith('/resources/manage')) return '/resources/manage'
  if (route.path.startsWith('/resources')) return '/resources'
  if (route.path.startsWith('/learn') || route.path.startsWith('/learning-plan')) return '/learn'
  return route.path
})

const displayName = computed(() => {
  const name = String(user.value.username || '').trim()
  return name || '学习者'
})

const userInitial = computed(() => {
  const name = displayName.value
  return name.slice(0, 1).toUpperCase()
})

const accountHint = computed(() => {
  if (user.value.email) return String(user.value.email)
  if (user.value.id) return `ID ${user.value.id}`
  return '已登录'
})

const accountSubline = computed(() => {
  if (user.value.email) return String(user.value.email)
  return '本地会话 · 智能学习平台'
})

function positionFlyout() {
  const root = accountRootRef.value
  const trigger = root?.querySelector?.('.account-trigger')
  if (!trigger) return
  const rect = trigger.getBoundingClientRect()
  const width = Math.min(360, window.innerWidth - 24)
  let left = rect.right - width
  left = Math.max(12, Math.min(left, window.innerWidth - width - 12))
  const top = Math.min(rect.bottom + 10, window.innerHeight - 24)
  flyoutStyle.value = {
    top: `${top}px`,
    left: `${left}px`,
    width: `${width}px`,
    maxHeight: `${Math.max(240, window.innerHeight - top - 16)}px`
  }
}

function toggleAccountMenu() {
  if (menuOpen.value) {
    closeDropdown()
    return
  }
  positionFlyout()
  menuOpen.value = true
  nextTick(() => positionFlyout())
}

function closeDropdown() {
  menuOpen.value = false
}

function onWindowResize() {
  if (menuOpen.value) positionFlyout()
}

function onDocKeydown(e) {
  if (e.key === 'Escape' && menuOpen.value) closeDropdown()
}

onBeforeUnmount(() => {
  window.removeEventListener('resize', onWindowResize)
  window.removeEventListener('scroll', onWindowResize, true)
  document.removeEventListener('keydown', onDocKeydown)
  dockRunning = false
  if (dockRaf) cancelAnimationFrame(dockRaf)
})

// Close account menu on route change
watch(() => route.fullPath, () => {
  if (menuOpen.value) closeDropdown()
})

function goProfile() {
  closeDropdown()
  navigateMain('/profile')
}

function goAnalytics() {
  closeDropdown()
  navigateMain('/analytics')
}

function navigateMain(path) {
  closeDropdown()
  router.push({ path, query: buildSubjectQuery(currentPath.value) })
}

async function handleSubjectChange(subject) {
  if (!subject || switching.value || generating.value) return
  previousSubject.value = currentSubject.value || ''
  const option = subjectOptions.value.find(item => item.subject === subject)
  if (!option || subjectNeedsSetup(subject, subjectOptions.value)) {
    pendingSubject.value = subject
    selectedGoal.value = onboardingGoals[0].value
    generationState.value = createPathGenerationState()
    setupDialogVisible.value = true
    return
  }

  try {
    const nextContext = await switchContext(api, user.value.id, {
      subject,
      path_id: option.path_id ?? option.id
    })
    selectedSubject.value = nextContext.active_subject || subject
    await router.push({ path: '/home', query: buildSubjectQuery(nextContext.current_path) })
  } catch (error) {
    selectedSubject.value = previousSubject.value
    ElMessage.error('学科切换失败，请重试')
  }
}

function restoreSubjectSelection() {
  if (!generating.value && setupDialogVisible.value === false) {
    selectedSubject.value = currentSubject.value || previousSubject.value
  }
}

function cancelSubjectSetup() {
  setupDialogVisible.value = false
  selectedSubject.value = previousSubject.value
}

async function confirmSubjectSetup() {
  if (!pendingSubject.value || generating.value) return
  generating.value = true
  generationState.value = advancePathGeneration(createPathGenerationState(), 'profile')
  try {
    try {
      await api.profileChat(user.value.id, buildGuidedProfileMessage(selectedGoal.value, pendingSubject.value))
    } catch (error) {
      console.error(error)
    }
    const path = await planLearningPathForUser(api, user.value.id, pendingSubject.value, {
      onProgress: ({ phase, progress }) => {
        generationState.value = advancePathGeneration(generationState.value, phase, { progress })
      }
    })
    if (!path?.id) throw new Error('学习路径生成结果缺少 id')
    generationState.value = advancePathGeneration(generationState.value, 'switching')
    const nextContext = await switchContext(api, user.value.id, {
      subject: pendingSubject.value,
      path_id: path.id
    })
    generationState.value = advancePathGeneration(generationState.value, 'complete')
    markSetupComplete({ subject: pendingSubject.value, goal: selectedGoal.value, pathId: path.id })
    selectedSubject.value = nextContext.active_subject || pendingSubject.value
    setupDialogVisible.value = false
    ElMessage.success('学习路径已生成')
    await router.push({ path: '/home', query: buildSubjectQuery(nextContext.current_path || path) })
  } catch (error) {
    console.error(error)
    generationState.value = failPathGeneration(generationState.value, error)
  } finally {
    generating.value = false
  }
}

function goSetup() {
  closeDropdown()
  router.push('/setup')
}

function onThemeChange() {
  ElMessage.success({ message: '主题已切换', duration: 1400, showClose: false })
}

const logout = async () => {
  const result = await fetch("/api/logout", { method: "POST" })
  if (!result.ok && result.status !== 401) { ElMessage.error("退出失败，请重试"); return }
  closeDropdown()
  resetContext()
  localStorage.removeItem('user')
  ElMessage.success('已退出')
  router.push('/')
}
</script>

<style scoped>
.sidebar-scroll {
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  height: 100%;
  min-height: 0;
  gap: 4px;
  overflow-y: auto;
  overflow-x: hidden;
  scrollbar-width: thin;
}

.nav-group {
  margin-top: 2px;
}

.secondary-group {
  margin-top: auto;
  padding-top: 16px;
}

.secondary-group::before {
  content: '';
  display: block;
  height: 1px;
  margin: 0 8px 12px;
  background: linear-gradient(90deg, transparent, rgba(26, 25, 23, 0.1), transparent);
}

.nav-label {
  padding: 0 12px 8px;
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-faint);
}

/* ── Account dock (top-right) ─────────────────────────── */

.account-dock {
  position: sticky;
  top: var(--rail-gap, 12px);
  z-index: 40;
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin: var(--rail-gap, 12px) 0 0;
  padding: 0 2px 0 0;
  pointer-events: none;
  gap: 10px;
}

.account-menu-root,
.desktop-subject-switcher {
  pointer-events: auto;
}

.account-menu-root {
  position: relative;
}

.subject-switcher {
  display: flex;
  align-items: center;
  gap: 8px;
}

.subject-switcher > span {
  color: var(--ink-faint);
  font-size: 12px;
  white-space: nowrap;
}

.subject-switcher :deep(.el-select) {
  width: 150px;
}

.mobile-subject-switcher {
  display: none;
  padding: 12px 14px;
  border-bottom: 1px solid var(--color-border);
}

.goal-list {
  display: grid;
  gap: 10px;
}

.goal-list :deep(.el-radio) {
  width: 100%;
  margin: 0;
}

.setup-subject {
  margin: 0 0 16px;
  color: var(--ink-default);
}

.account-trigger {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  max-width: min(260px, 72vw);
  padding: 5px 12px 5px 6px;
  border: 0.5px solid var(--glass-stroke);
  border-radius: 999px;
  background: var(--glass-veil), var(--glass-fill-chrome);
  box-shadow: var(--glass-highlight), var(--glass-shadow-float);
  backdrop-filter: blur(16px) saturate(160%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
  color: var(--ink-default);
  cursor: pointer;
  transition:
    border-color 200ms cubic-bezier(0.16, 1, 0.3, 1),
    box-shadow 220ms cubic-bezier(0.16, 1, 0.3, 1),
    background 200ms ease,
    transform 280ms cubic-bezier(0.22, 1.2, 0.36, 1);
}

.account-trigger:hover {
  transform: translateY(-1px);
  box-shadow: var(--glass-highlight), var(--glass-shadow-lift);
}

.account-trigger.open {
  border-color: rgba(var(--brand-rgb), 0.28);
  box-shadow:
    var(--glass-highlight),
    0 0 0 3px rgba(var(--brand-rgb), 0.1),
    var(--glass-shadow-float);
  transform: translateY(0) scale(0.98);
}

.account-trigger:focus-visible {
  outline: none;
  box-shadow:
    var(--glass-highlight),
    var(--glass-shadow-float),
    0 0 0 3px rgba(24, 48, 34, 0.12);
}

.account-avatar {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border-radius: 50%;
  color: var(--brand-on, #fff);
  font-size: 0.85rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  background: linear-gradient(145deg, var(--brand-500), var(--brand-700));
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
}

.account-avatar.lg {
  width: 44px;
  height: 44px;
  font-size: 1.05rem;
}

.account-meta {
  display: grid;
  gap: 1px;
  min-width: 0;
  text-align: left;
}

.account-meta strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.84rem;
  font-weight: 650;
  color: var(--ink-strong);
  line-height: 1.2;
}

.account-meta em {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-style: normal;
  font-size: 0.7rem;
  color: var(--ink-faint);
  line-height: 1.2;
}

.account-caret {
  flex-shrink: 0;
  color: var(--ink-faint);
  font-size: 0.75rem;
  transition: transform 320ms cubic-bezier(0.22, 1.2, 0.36, 1), color 160ms ease;
}

.account-trigger.open .account-caret {
  transform: rotate(180deg);
  color: var(--brand-600);
}

/* Panel styles live mostly in unscoped block (teleported) */

@media (max-width: 980px) {
  .secondary-group {
    margin-top: 8px;
    padding-top: 0;
  }
  .secondary-group::before { display: none; }

  .account-dock {
    margin: 10px 12px 0;
  }

  .account-meta em {
    display: none;
  }

  .account-trigger {
    max-width: none;
    padding-right: 10px;
  }

  .desktop-subject-switcher {
    display: none;
  }

  .mobile-subject-switcher {
    display: flex;
  }
}

@media (max-width: 520px) {
  .account-meta {
    display: none;
  }

  .account-trigger {
    min-height: 40px;
    padding: 4px;
    gap: 0;
  }

  .account-caret {
    display: none;
  }
}
</style>

<!-- Teleported account flyout (outside scoped root) -->
<style>
.account-scrim {
  position: fixed;
  inset: 0;
  z-index: 1990;
  background: color-mix(in srgb, var(--overlay-scrim, rgba(28, 27, 25, 0.42)) 45%, transparent);
  backdrop-filter: blur(3px);
  -webkit-backdrop-filter: blur(3px);
}

@supports not (background: color-mix(in srgb, white 50%, black)) {
  .account-scrim {
    background: rgba(28, 27, 25, 0.18);
  }
  [data-theme="night"] .account-scrim {
    background: rgba(0, 0, 0, 0.45);
  }
}

.account-scrim-enter-active,
.account-scrim-leave-active {
  transition: opacity 240ms cubic-bezier(0.16, 1, 0.3, 1);
}
.account-scrim-enter-from,
.account-scrim-leave-to {
  opacity: 0;
}

.account-flyout {
  position: fixed;
  z-index: 2000;
  transform-origin: top right;
  perspective: 900px;
}

.account-fly-enter-active {
  transition:
    opacity 280ms cubic-bezier(0.16, 1, 0.3, 1),
    transform 420ms cubic-bezier(0.22, 1.25, 0.36, 1);
}
.account-fly-leave-active {
  transition:
    opacity 200ms cubic-bezier(0.4, 0, 1, 1),
    transform 240ms cubic-bezier(0.4, 0, 1, 1);
}
.account-fly-enter-from {
  opacity: 0;
  transform: translate3d(0, -12px, 0) scale(0.92) rotateX(-8deg);
  filter: blur(6px);
}
.account-fly-leave-to {
  opacity: 0;
  transform: translate3d(0, -8px, 0) scale(0.96);
  filter: blur(2px);
}

.account-panel {
  position: relative;
  width: 100%;
  max-height: inherit;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 8px;
  /* Leave room so custom scrollbar doesn't sit on the rounded edge */
  padding-right: 6px;
  border: 0.5px solid var(--glass-stroke);
  border-radius: 20px;
  /* Theme tokens only — no hardcoded white (breaks night mode) */
  background: var(--glass-veil), var(--glass-fill-chrome);
  box-shadow: var(--glass-highlight), var(--glass-shadow-float);
  backdrop-filter: blur(22px) saturate(170%);
  -webkit-backdrop-filter: blur(22px) saturate(170%);
  color: var(--ink-default);
  /* Firefox: slim, soft, almost invisible until hover */
  scrollbar-width: thin;
  scrollbar-color: transparent transparent;
}

/* Dark theme: denser fill so glass doesn't wash out to gray-white */
[data-theme="night"] .account-panel {
  background:
    linear-gradient(165deg, rgba(255, 255, 255, 0.04), rgba(0, 0, 0, 0.18)),
    var(--glass-fill-elevated, rgba(37, 41, 50, 0.96));
  border-color: rgba(255, 255, 255, 0.1);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.06),
    0 20px 48px rgba(0, 0, 0, 0.5),
    0 4px 14px rgba(0, 0, 0, 0.28);
}

.account-panel:hover {
  scrollbar-color: rgba(var(--brand-rgb), 0.28) transparent;
}

/* WebKit: refined glass scrollbar */
.account-panel::-webkit-scrollbar {
  width: 8px;
}

.account-panel::-webkit-scrollbar-track {
  margin: 12px 0;
  background: transparent;
}

.account-panel::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background-clip: padding-box;
  background-color: transparent;
  transition: background-color 160ms ease;
}

.account-panel:hover::-webkit-scrollbar-thumb {
  background-color: rgba(var(--brand-rgb), 0.22);
}

.account-panel::-webkit-scrollbar-thumb:hover {
  background-color: rgba(var(--brand-rgb), 0.38);
}

.account-panel::-webkit-scrollbar-corner {
  background: transparent;
}

.account-panel::before {
  content: '';
  position: absolute;
  inset: 0 0 auto 0;
  height: 64px;
  border-radius: 20px 20px 0 0;
  pointer-events: none;
  background: radial-gradient(120% 80% at 90% 0%, rgba(var(--brand-rgb), 0.12), transparent 60%);
  z-index: 0;
}

.account-panel > * {
  position: relative;
  z-index: 1;
}

.account-stagger {
  opacity: 0;
  transform: translate3d(0, 10px, 0);
  animation: account-item-in 460ms cubic-bezier(0.22, 1.2, 0.36, 1) both;
  animation-delay: calc(70ms + var(--i, 0) * 48ms);
}

@keyframes account-item-in {
  to {
    opacity: 1;
    transform: none;
  }
}

.account-panel-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 12px 14px;
  margin-bottom: 4px;
  border-bottom: 1px solid var(--line-soft);
}

.account-panel-copy {
  display: grid;
  gap: 3px;
  min-width: 0;
}

.account-panel-copy strong {
  font-size: 1.02rem;
  font-weight: 700;
  color: var(--ink-strong);
  line-height: 1.25;
  letter-spacing: -0.02em;
}

.account-panel-copy span {
  font-size: 0.8rem;
  color: var(--ink-faint);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.account-panel-section,
.account-panel-foot {
  display: grid;
  gap: 2px;
  padding: 4px 0;
}

.account-theme-section {
  margin-top: 2px;
  padding: 10px 8px 8px;
  border-top: 1px solid var(--line-soft);
}

.account-panel-foot {
  margin-top: 2px;
  padding-top: 6px;
  border-top: 1px solid var(--line-soft);
}

.account-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 11px 12px;
  border: none;
  border-radius: 14px;
  background: transparent;
  color: var(--ink-default);
  text-align: left;
  cursor: pointer;
  transition:
    background 180ms cubic-bezier(0.16, 1, 0.3, 1),
    transform 220ms cubic-bezier(0.22, 1.2, 0.36, 1),
    box-shadow 180ms ease;
}

.account-item:hover {
  background: var(--brand-soft);
  transform: translateX(3px);
}

.account-item:active {
  transform: translateX(1px) scale(0.99);
}

.account-item .el-icon {
  margin-top: 2px;
  font-size: 1.05rem;
  color: var(--ink-soft);
  flex-shrink: 0;
  transition: color 160ms ease, transform 220ms cubic-bezier(0.22, 1.2, 0.36, 1);
}

.account-item:hover .el-icon {
  color: var(--brand-600);
  transform: scale(1.08);
}

.account-item-text {
  display: grid;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.account-item-text strong {
  font-size: 0.92rem;
  font-weight: 650;
  color: var(--ink-strong);
  line-height: 1.25;
}

.account-item-text em {
  font-style: normal;
  font-size: 0.78rem;
  color: var(--ink-faint);
  line-height: 1.4;
}

.account-item-chevron {
  margin-top: 2px;
  color: var(--ink-faint);
  font-size: 1rem;
  line-height: 1;
  opacity: 0;
  transform: translateX(-4px);
  transition: opacity 160ms ease, transform 220ms cubic-bezier(0.22, 1.2, 0.36, 1);
}

.account-item:hover .account-item-chevron {
  opacity: 0.7;
  transform: translateX(0);
}

.account-item.danger:hover {
  background: rgba(181, 69, 58, 0.08);
}

.account-item.danger .el-icon,
.account-item.danger .account-item-text strong {
  color: var(--danger-500, #b5453a);
}

.account-panel .mobile-subject-switcher {
  display: none;
  padding: 12px 14px;
  border-bottom: 1px solid var(--line-soft);
}

@media (max-width: 980px) {
  .account-flyout {
    transform-origin: top center;
  }

  .account-panel .mobile-subject-switcher {
    display: flex;
  }
}

@media (prefers-reduced-motion: reduce) {
  .account-scrim-enter-active,
  .account-scrim-leave-active,
  .account-fly-enter-active,
  .account-fly-leave-active,
  .account-stagger,
  .account-item,
  .account-item .el-icon,
  .account-item-chevron {
    animation: none !important;
    transition: none !important;
  }
  .account-stagger {
    opacity: 1;
    transform: none;
  }
  .account-fly-enter-from,
  .account-fly-leave-to {
    filter: none;
  }
}
</style>
