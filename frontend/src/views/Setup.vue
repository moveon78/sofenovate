<template>
  <main class="setup">
    <header class="top">
      <div class="brand">
        <span class="mark">学</span>
        <strong>设置学习计划</strong>
      </div>
      <div class="steps" aria-label="进度">
        <span v-for="n in 3" :key="n" :class="{ on: step >= n }"></span>
      </div>
    </header>

    <section class="panel" v-loading="bootstrapping">
      <!-- Step 1: subject -->
      <div v-if="step === 1" class="step-body">
        <h1>你想学什么？</h1>
        <p class="sub">先选一个主攻科目，系统会据此生成阶段路径。</p>
        <div class="option-grid">
          <button
            v-for="s in subjects"
            :key="s"
            type="button"
            class="option"
            :class="{ selected: subject === s }"
            @click="subject = s"
          >
            <strong>{{ s }}</strong>
          </button>
        </div>
        <div class="actions">
          <button type="button" class="btn-primary" :disabled="!subject" @click="step = 2">
            下一步
          </button>
          <button type="button" class="btn-text" @click="skipSetup">稍后再说</button>
        </div>
      </div>

      <!-- Step 2: goal -->
      <div v-else-if="step === 2" class="step-body">
        <h1>你的学习重点？</h1>
        <p class="sub">这会影响今日任务的推荐方式，随时可以改。</p>
        <div class="goal-list">
          <button
            v-for="g in goals"
            :key="g.value"
            type="button"
            class="goal"
            :class="{ selected: goal === g.value }"
            @click="goal = g.value"
          >
            <strong>{{ g.label }}</strong>
            <span>{{ g.description }}</span>
          </button>
        </div>
        <div class="actions">
          <button type="button" class="btn-secondary" @click="step = 1">上一步</button>
          <button type="button" class="btn-primary" :disabled="!goal" @click="step = 3">
            下一步
          </button>
        </div>
      </div>

      <!-- Step 3: generate path -->
      <div v-else class="step-body">
        <h1>生成你的学习路径</h1>
        <p class="sub">
          科目 <b>{{ subject }}</b> · 重点 <b>{{ goalLabel }}</b>。
          AI 将规划 3～5 个阶段。
        </p>

        <div v-if="generatedPath" class="path-preview">
          <div class="preview-head">
            <strong>{{ generatedPath.title }}</strong>
            <span>{{ (generatedPath.stages || []).length }} 个阶段 · 约 {{ generatedPath.total_estimated_hours || '—' }} 小时</span>
          </div>
          <ol>
            <li v-for="(st, i) in (generatedPath.stages || []).slice(0, 5)" :key="i">
              <em>{{ i + 1 }}</em>
              <div>
                <strong>{{ st.name }}</strong>
                <span>{{ (st.topics || []).slice(0, 2).join(' · ') || (st.goals || [])[0] || '' }}</span>
              </div>
            </li>
          </ol>
        </div>

        <div v-else class="gen-placeholder">
          <p>确认后，系统会调用路径规划并带你进入「今日」任务。</p>
        </div>

        <div class="actions">
          <button type="button" class="btn-secondary" :disabled="generating" @click="step = 2">上一步</button>
          <button
            v-if="!generatedPath"
            type="button"
            class="btn-primary"
            :disabled="generating"
            @click="generatePath"
          >
            {{ generating ? '正在规划…' : '生成路径' }}
          </button>
          <button
            v-else
            type="button"
            class="btn-primary"
            @click="finish"
          >
            进入今日学习
          </button>
        </div>
      </div>
    </section>
  </main>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import {
  onboardingGoals,
  getGoalByValue,
  markSetupComplete,
  buildGuidedProfileMessage,
  isSetupComplete
} from '../config/onboarding'
import { planLearningPathForUser } from '../utils/learningContext'

const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const step = ref(1)
const subjects = ref([])
const subject = ref('')
const goal = ref('advance')
const generating = ref(false)
const bootstrapping = ref(true)
const generatedPath = ref(null)

const goals = onboardingGoals
const goalLabel = computed(() => getGoalByValue(goal.value).label)

onMounted(async () => {
  try {
    // If already setup or has paths, go home
    if (isSetupComplete()) {
      router.replace('/home')
      return
    }
    const pathData = await api.getPaths(user.value.id)
    if ((pathData.paths || []).length) {
      markSetupComplete({
        subject: pathData.paths[0].subject || '',
        pathId: pathData.paths[0].id
      })
      router.replace('/home')
      return
    }

    const data = await api.getSubjects()
    subjects.value = data.subjects || ['Python', '数学', '英语', '物理', '化学', '数据结构']
    if (!subject.value && subjects.value.length) {
      subject.value = subjects.value.includes('Python') ? 'Python' : subjects.value[0]
    }
  } catch (error) {
    console.error(error)
    subjects.value = ['Python', '数学', '英语', '物理', '化学', '数据结构']
    subject.value = 'Python'
  } finally {
    bootstrapping.value = false
  }
})

async function generatePath() {
  if (!subject.value) return
  generating.value = true
  try {
    // Seed profile with goal
    try {
      await api.profileChat(user.value.id, buildGuidedProfileMessage(goal.value, subject.value))
    } catch {}

    generatedPath.value = await planLearningPathForUser(api, user.value.id, subject.value)
    ElMessage.success('学习路径已生成')
  } catch (error) {
    console.error(error)
    ElMessage.error('生成路径失败，请稍后重试')
  } finally {
    generating.value = false
  }
}

function finish() {
  markSetupComplete({
    subject: subject.value,
    goal: goal.value,
    pathId: generatedPath.value?.id
  })
  localStorage.removeItem('smart-learning-setup-skipped')
  router.push('/home')
}

function skipSetup() {
  localStorage.setItem('smart-learning-setup-skipped', '1')
  router.push('/home')
}
</script>

<style scoped>
.setup {
  min-height: 100vh;
  background:
    radial-gradient(700px 360px at 20% 0%, rgba(var(--brand-rgb), 0.12), transparent 55%),
    var(--page-shell);
}

.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 640px;
  margin: 0 auto;
  padding: 20px 20px 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.mark {
  display: grid;
  width: 30px;
  height: 30px;
  place-items: center;
  border-radius: 8px;
  background: linear-gradient(145deg, var(--brand-500), var(--brand-700));
  color: #fff;
  font-weight: 700;
  font-size: 0.8rem;
}

.brand strong {
  font-size: 0.9rem;
  color: var(--ink-strong);
}

.steps {
  display: flex;
  gap: 6px;
}

.steps span {
  width: 28px;
  height: 4px;
  border-radius: 99px;
  background: var(--line-default);
}

.steps span.on {
  background: var(--brand-600);
}

.panel {
  width: min(640px, calc(100% - 32px));
  margin: 28px auto 48px;
  padding: 32px 28px;
  border-radius: 20px;
  border: 0.5px solid var(--glass-stroke, rgba(255, 255, 255, 0.55));
  background: var(--glass-veil, linear-gradient(155deg, rgba(255, 255, 255, 0.55), rgba(255, 255, 255, 0.28))),
    var(--glass-fill-chrome, rgba(255, 255, 255, 0.6));
  box-shadow: var(--glass-highlight, inset 0 1px 0 rgba(255, 255, 255, 0.85)),
    var(--glass-shadow-float, 0 8px 32px rgba(24, 48, 34, 0.12));
  backdrop-filter: blur(16px) saturate(160%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
}

.step-body h1 {
  margin: 0;
  font-size: 1.5rem;
  letter-spacing: -0.03em;
  color: var(--ink-strong);
}

.sub {
  margin: 10px 0 0;
  color: var(--ink-soft);
  font-size: 0.95rem;
  line-height: 1.55;
}

.sub b {
  color: var(--ink-strong);
}

.option-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 24px;
}

.option {
  min-height: 56px;
  padding: 12px;
  border-radius: 12px;
  border: 1px solid var(--line-default);
  background: var(--surface-raised);
  cursor: pointer;
  text-align: center;
  transition: border-color 140ms ease, box-shadow 140ms ease, background 140ms ease;
}

.option strong {
  font-size: 0.9rem;
  color: var(--ink-default);
}

.option.selected {
  border-color: rgba(var(--brand-rgb), 0.45);
  background: rgba(var(--brand-rgb), 0.1);
  box-shadow: 0 0 0 3px rgba(var(--brand-rgb), 0.12);
}

.option.selected strong {
  color: var(--brand-700);
}

.goal-list {
  display: grid;
  gap: 10px;
  margin-top: 22px;
}

.goal {
  display: grid;
  gap: 4px;
  text-align: left;
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid var(--line-default);
  background: var(--surface-raised);
  cursor: pointer;
  transition: border-color 140ms ease, background 140ms ease, box-shadow 140ms ease;
}

.goal strong {
  font-size: 0.95rem;
  color: var(--ink-strong);
}

.goal span {
  font-size: 0.8rem;
  color: var(--ink-faint);
}

.goal.selected {
  border-color: rgba(var(--brand-rgb), 0.45);
  background: rgba(var(--brand-rgb), 0.1);
  box-shadow: 0 0 0 3px rgba(var(--brand-rgb), 0.12);
}

.gen-placeholder {
  margin-top: 24px;
  padding: 20px;
  border-radius: 12px;
  background: var(--surface-muted);
  color: var(--ink-soft);
  font-size: 0.9rem;
  line-height: 1.6;
}

.path-preview {
  margin-top: 22px;
  border-radius: 14px;
  border: 1px solid var(--line-default);
  overflow: hidden;
}

.preview-head {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  background: linear-gradient(90deg, rgba(var(--brand-rgb), 0.1), transparent);
  border-bottom: 1px solid var(--line-soft);
}

.preview-head strong {
  font-size: 0.95rem;
  color: var(--ink-strong);
}

.preview-head span {
  font-size: 0.78rem;
  color: var(--ink-faint);
}

.path-preview ol {
  list-style: none;
  margin: 0;
  padding: 8px;
  display: grid;
  gap: 4px;
}

.path-preview li {
  display: grid;
  grid-template-columns: 28px 1fr;
  gap: 10px;
  align-items: start;
  padding: 10px;
  border-radius: 10px;
}

.path-preview em {
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border-radius: 8px;
  background: var(--brand-soft);
  color: var(--brand-700);
  font-style: normal;
  font-size: 0.75rem;
  font-weight: 700;
}

.path-preview strong {
  display: block;
  font-size: 0.875rem;
  color: var(--ink-strong);
}

.path-preview li span {
  display: block;
  margin-top: 2px;
  font-size: 0.75rem;
  color: var(--ink-faint);
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 28px;
  align-items: center;
}

.btn-primary,
.btn-secondary {
  border: 0;
  border-radius: 10px;
  min-height: 44px;
  padding: 0 18px;
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
}

.btn-primary {
  background: linear-gradient(145deg, var(--brand-500), var(--brand-700));
  color: #fff;
  box-shadow: 0 8px 18px rgba(var(--brand-rgb), 0.25);
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  box-shadow: none;
}

.btn-secondary {
  background: var(--surface-raised);
  border: 1px solid var(--line-default);
  color: var(--ink-default);
}

.btn-text {
  border: 0;
  background: transparent;
  color: var(--ink-faint);
  font-size: 0.875rem;
  cursor: pointer;
  padding: 8px 4px;
}

@media (max-width: 560px) {
  .option-grid {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
