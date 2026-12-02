export const GUIDED_STORAGE_KEY = 'smart-learning-guided-intake'
export const SETUP_STORAGE_KEY = 'smart-learning-setup'

export const onboardingGoals = [
  {
    value: 'score',
    label: '刷题提分',
    description: '题库 · 错题 · 正确率',
    illustration: 'score',
    tone: 'gold',
    route: '/practice-center',
    homeTitle: '练习',
    homeDescription: '从薄弱点开始巩固'
  },
  {
    value: 'advance',
    label: '系统路径',
    description: '阶段 · 目标 · 推进',
    illustration: 'advance',
    tone: 'sage',
    route: '/learn',
    homeTitle: '学习',
    homeDescription: '按阶段系统推进'
  },
  {
    value: 'understand',
    label: '搞懂原理',
    description: '讲解 · 追问 · 拆解',
    illustration: 'understand',
    tone: 'mist',
    route: '/tutor',
    homeTitle: '辅导',
    homeDescription: '把卡住的点问清楚'
  },
  {
    value: 'momentum',
    label: '保持手感',
    description: '日练 · 进度 · 复盘',
    illustration: 'momentum',
    tone: 'soft',
    route: '/practice-center',
    homeTitle: '节奏',
    homeDescription: '完成今日练习'
  }
]

export function getGoalByValue(value) {
  return onboardingGoals.find((item) => item.value === value) || onboardingGoals[0]
}

export function buildGuidedIntakeSummary(value, extra = {}) {
  const goal = getGoalByValue(value)
  return {
    goal: goal.value,
    label: goal.label,
    route: goal.route,
    homeTitle: goal.homeTitle,
    homeDescription: goal.homeDescription,
    subject: extra.subject || '',
    ...extra
  }
}

export function buildGuidedProfileMessage(goalValue, subject = '') {
  const goal = getGoalByValue(goalValue)
  const subjectPart = subject ? `主攻科目：${subject}。` : ''
  return `${subjectPart}学习重点：${goal.label}。请据此调整画像、路径推荐与辅导风格。`
}

export function readSetupState() {
  try {
    return JSON.parse(localStorage.getItem(SETUP_STORAGE_KEY) || 'null')
  } catch {
    return null
  }
}

export function writeSetupState(state) {
  localStorage.setItem(SETUP_STORAGE_KEY, JSON.stringify(state))
}

export function markSetupComplete({ subject, goal, pathId } = {}) {
  const payload = {
    completed: true,
    subject: subject || '',
    goal: goal || '',
    pathId: pathId || null,
    completedAt: new Date().toISOString()
  }
  writeSetupState(payload)
  if (goal) {
    localStorage.setItem(
      GUIDED_STORAGE_KEY,
      JSON.stringify(buildGuidedIntakeSummary(goal, { subject }))
    )
  }
  return payload
}

export function isSetupComplete() {
  const state = readSetupState()
  return Boolean(state?.completed)
}

export function clearSetupState() {
  localStorage.removeItem(SETUP_STORAGE_KEY)
}
