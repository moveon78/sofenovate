import { createRouter, createWebHistory } from 'vue-router'
const Landing = () => import('../views/Landing.vue')
const Login = () => import('../views/Login.vue')
const Setup = () => import('../views/Setup.vue')
const Home = () => import('../views/Home.vue')
const Practice = () => import('../views/Practice.vue')
const ProfileChat = () => import('../views/ProfileChat.vue')
const AITutor = () => import('../views/AITutor.vue')
const ResourceHub = () => import('../views/ResourceHub.vue')
const PracticeCenter = () => import('../views/PracticeCenter.vue')
const ReviewSession = () => import('../views/ReviewSession.vue')
const LearningHub = () => import('../views/LearningHub.vue')
const KnowledgeGraph = () => import('../views/KnowledgeGraph.vue')
const KnowledgeExploration = () => import('../views/KnowledgeExploration.vue')
const ResourceManager = () => import('../views/ResourceManager.vue')
const LearningAnalytics = () => import('../views/LearningAnalytics.vue')
import { isSetupComplete } from '../config/onboarding'

const routes = [
  { path: '/study', component: () => import('../views/StudyDesk.vue'), meta: { requiresAuth: true, bare: true, title: '课程手记' } },
  { path: '/', name: 'Landing', component: Landing, meta: { public: true, title: '智能学习' } },
  { path: '/login', name: 'Login', component: Login, meta: { public: true, title: '登录' } },
  {
    path: '/setup',
    name: 'Setup',
    component: Setup,
    meta: { requiresAuth: true, bare: true, title: '开始学习' }
  },
  {
    path: '/home',
    name: 'Home',
    component: Home,
    meta: { requiresAuth: true, title: '今日' }
  },
  {
    path: '/practice-center',
    name: 'PracticeCenter',
    component: PracticeCenter,
    meta: { requiresAuth: true, title: '练习' }
  },
  {
    path: '/practice/:id',
    name: 'Practice',
    component: Practice,
    meta: { requiresAuth: true, title: '做题' }
  },
  {
    path: '/review-session/:taskId',
    name: 'ReviewSession',
    component: ReviewSession,
    meta: { requiresAuth: true, title: '复盘' }
  },
  {
    path: '/review/:taskId',
    redirect: (to) => ({ path: `/review-session/${to.params.taskId}`, query: { ...to.query } })
  },
  {
    path: '/learn',
    name: 'Learn',
    component: LearningHub,
    meta: { requiresAuth: true, title: '学习' }
  },
  {
    path: '/learning-plan',
    redirect: (to) => ({ path: '/learn', query: { ...to.query } })
  },
  {
    path: '/knowledge-graph',
    name: 'KnowledgeGraph',
    component: KnowledgeGraph,
    meta: { requiresAuth: true, title: '图谱' }
  },
  {
    path: '/knowledge-exploration/:questionId',
    name: 'KnowledgeExploration',
    component: KnowledgeExploration,
    meta: { requiresAuth: true, bare: true, title: '知识探索' }
  },
  {
    path: '/resources/manage',
    name: 'ResourceManager',
    component: ResourceManager,
    meta: { requiresAuth: true, title: '上传' }
  },
  {
    path: '/profile',
    name: 'ProfileChat',
    component: ProfileChat,
    meta: { requiresAuth: true, title: '我的' }
  },
  {
    path: '/tutor',
    name: 'AITutor',
    component: AITutor,
    meta: { requiresAuth: true, title: '辅导' }
  },
  {
    path: '/resources',
    name: 'ResourceHub',
    component: ResourceHub,
    meta: { requiresAuth: true, title: '资源' }
  },
  {
    path: '/analytics',
    name: 'LearningAnalytics',
    component: LearningAnalytics,
    meta: { requiresAuth: true, title: '分析' }
  },
  {
    path: '/questions',
    redirect: (to) => ({ path: '/practice-center', query: { ...to.query, tab: 'bank' } })
  },
  {
    path: '/history',
    redirect: (to) => ({ path: '/practice-center', query: { ...to.query, tab: 'history' } })
  },
  {
    path: '/progress',
    redirect: (to) => ({ path: '/analytics', query: { ...to.query } })
  },
  {
    path: '/recommendations',
    redirect: (to) => ({ path: '/home', query: { ...to.query } })
  },
  {
    path: '/learning-path',
    redirect: (to) => ({ path: '/learn', query: { ...to.query } })
  },
  {
    path: '/import',
    redirect: (to) => ({ path: '/resources/manage', query: { ...to.query } })
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const user = localStorage.getItem('user')

  if (to.meta.requiresAuth && !user) {
    next({ path: '/login', query: { redirect: to.fullPath } })
    return
  }

  // Logged-in users hitting landing go to home/setup
  if (to.path === '/' && user) {
    next(isSetupComplete() ? '/home' : '/setup')
    return
  }

  // Soft gate: authenticated users without setup go to /setup
  // (except setup itself, login, and public pages)
  if (
    user &&
    to.meta.requiresAuth &&
    !to.meta.bare &&
    to.path !== '/setup' &&
    !isSetupComplete()
  ) {
    // Allow users who already have paths to skip forced setup (handled in Setup via paths check)
    // Only force setup when never completed and not explicitly skipping
    const skipKey = 'smart-learning-setup-skipped'
    if (!localStorage.getItem(skipKey)) {
      next('/setup')
      return
    }
  }

  next()
})

export default router
