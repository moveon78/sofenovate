<template>
  <main class="auth-page">
    <AmbientField variant="auth" />

    <header class="top">
      <button type="button" class="brand" @click="router.push('/')">
        <span class="mark">学</span>
        <strong>智能学习</strong>
      </button>
      <button type="button" class="link" @click="router.push('/')">返回首页</button>
    </header>

    <div class="auth-shell">
      <section class="auth-story">
        <p class="eyebrow">{{ authMode === 'login' ? '欢迎回来' : '创建账号' }}</p>
        <SplitHeadline
          class="auth-title"
          :text="authMode === 'login' ? '继续你的学习主线' : '三分钟生成你的学习路径'"
          tag="h1"
        />
        <ul class="stagger-in" :class="{ 'is-on': listReady }">
          <li>按科目生成阶段路径，而不是散落的功能入口</li>
          <li>今日只推一个明确任务：学、练或问</li>
          <li>AI 辅导带着阶段上下文答疑</li>
        </ul>
      </section>

      <Reveal effect="scale" :delay="120" instant>
        <SpotlightCard class="auth-panel" radius="20" elevated>
          <div class="auth-switch" role="tablist">
            <button type="button" :class="{ active: authMode === 'login' }" @click="authMode = 'login'">登录</button>
            <button type="button" :class="{ active: authMode === 'register' }" @click="authMode = 'register'">注册</button>
          </div>

          <el-form
            v-if="authMode === 'login'"
            ref="loginFormRef"
            :model="loginForm"
            :rules="loginRules"
            label-position="top"
            @submit.prevent
          >
            <el-form-item label="用户名" prop="username">
              <el-input v-model.trim="loginForm.username" placeholder="用户名" size="large" />
            </el-form-item>
            <el-form-item label="密码" prop="password">
              <el-input
                v-model="loginForm.password"
                type="password"
                placeholder="密码"
                size="large"
                show-password
                @keyup.enter="handleLogin"
              />
            </el-form-item>
            <StarBorder
              tag="button"
              type="button"
              class="auth-submit-wrap"
              block
              :disabled="loading"
              @click="handleLogin"
            >
              {{ loading ? '登录中…' : '登录' }}
            </StarBorder>
          </el-form>

          <el-form
            v-else
            ref="registerFormRef"
            :model="registerForm"
            :rules="registerRules"
            label-position="top"
            @submit.prevent
          >
            <el-form-item label="用户名" prop="username">
              <el-input v-model.trim="registerForm.username" placeholder="用户名" size="large" />
            </el-form-item>
            <el-form-item label="邮箱" prop="email">
              <el-input v-model.trim="registerForm.email" placeholder="邮箱" size="large" />
            </el-form-item>
            <el-form-item label="密码" prop="password">
              <el-input
                v-model="registerForm.password"
                type="password"
                placeholder="至少 6 位"
                size="large"
                show-password
              />
            </el-form-item>
            <StarBorder
              tag="button"
              type="button"
              class="auth-submit-wrap"
              block
              :disabled="loading"
              @click="handleRegister"
            >
              {{ loading ? '创建中…' : '注册并开始' }}
            </StarBorder>
          </el-form>
        </SpotlightCard>
      </Reveal>
    </div>
  </main>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import { isSetupComplete, markSetupComplete } from '../config/onboarding'
import {
  AmbientField,
  SplitHeadline,
  Reveal,
  SpotlightCard,
  StarBorder
} from '../components/bits'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const listReady = ref(false)
const loginFormRef = ref()
const registerFormRef = ref()
const authMode = ref('login')

const loginForm = ref({ username: '', password: '' })
const registerForm = ref({ username: '', email: '', password: '' })

const loginRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const registerRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '邮箱格式不正确', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '至少 6 位', trigger: 'blur' }
  ]
}

onMounted(() => {
  if (route.query.mode === 'register') authMode.value = 'register'
  if (route.query.mode === 'login') authMode.value = 'login'

  if (localStorage.getItem('user')) {
    router.replace(isSetupComplete() ? '/home' : '/setup')
  }

  requestAnimationFrame(() => {
    listReady.value = true
  })
})

async function resolvePostAuthDestination(userId) {
  if (isSetupComplete()) return '/home'
  try {
    const data = await api.getPaths(userId)
    if ((data.paths || []).length) {
      markSetupComplete({
        subject: data.paths[0].subject || '',
        pathId: data.paths[0].id
      })
      return '/home'
    }
  } catch (error) {
    console.error(error)
  }
  return '/setup'
}

const handleLogin = async () => {
  try {
    await loginFormRef.value?.validate()
  } catch {
    return
  }

  loading.value = true
  try {
    const res = await api.login(loginForm.value)
    localStorage.setItem('user', JSON.stringify(res.user))
    ElMessage.success('登录成功')
    const dest = route.query.redirect === '/study' ? '/study' : await resolvePostAuthDestination(res.user.id)
    router.push(dest)
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

const handleRegister = async () => {
  try {
    await registerFormRef.value?.validate()
  } catch {
    return
  }

  loading.value = true
  try {
    const createdUser = await api.register(registerForm.value)
    const user = {
      id: createdUser.id,
      username: createdUser.username,
      email: createdUser.email
    }
    localStorage.setItem('user', JSON.stringify(user))

    try {
      await api.initProfile(user.id)
    } catch {}

    ElMessage.success('注册成功，开始设置学习计划')
    router.push(route.query.redirect === '/study' ? '/study' : '/setup')
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  position: relative;
  isolation: isolate;
  min-height: 100vh;
  overflow: clip;
  background: transparent;
}

.auth-page > :not(.ambient-field) {
  position: relative;
  z-index: 1;
}

.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 960px;
  margin: 0 auto;
  padding: 20px 24px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  border: 0;
  background: transparent;
  cursor: pointer;
  padding: 0;
}

.mark {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: 8px;
  background: linear-gradient(145deg, var(--brand-500), var(--brand-700));
  color: #fff;
  font-weight: 700;
  box-shadow: 0 8px 18px rgba(var(--brand-rgb), 0.28);
}

.brand strong {
  color: var(--ink-strong);
  font-size: 0.95rem;
}

.link {
  border: 0;
  background: transparent;
  color: var(--brand-600);
  font-weight: 600;
  cursor: pointer;
  padding: 8px 10px;
  border-radius: 8px;
}

.auth-shell {
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  gap: 32px;
  max-width: 960px;
  margin: 24px auto 48px;
  padding: 0 24px;
  align-items: stretch;
}

.auth-story {
  min-width: 0;
  max-width: 100%;
  padding: 36px 8px 24px;
}

.eyebrow {
  margin: 0 0 10px;
  color: var(--brand-600);
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.auth-title {
  font-size: clamp(1.5rem, 1.2rem + 1vw, 2.1rem);
  line-height: 1.3;
  letter-spacing: -0.03em;
  color: var(--ink-strong);
  font-weight: 650;
  max-width: 100%;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.auth-story ul {
  margin: 28px 0 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 14px;
}

.auth-story li {
  position: relative;
  padding-left: 28px;
  color: var(--ink-soft);
  font-size: 0.95rem;
  line-height: 1.55;
}

.auth-story li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.45em;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--brand-600);
  box-shadow: 0 0 0 4px var(--brand-soft);
}

.auth-panel {
  padding: 28px 28px 32px;
}

.auth-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  padding: 4px;
  margin-bottom: 20px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  border-radius: 10px;
}

.auth-switch button {
  min-height: 38px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--ink-soft);
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
  transition: background 160ms ease, color 160ms ease, box-shadow 160ms ease;
}

.auth-switch button.active {
  background: var(--surface-strong);
  color: var(--ink-strong);
  box-shadow: 0 2px 8px rgba(15, 17, 21, 0.06);
}

.auth-submit-wrap {
  margin-top: 8px;
  width: 100%;
}

@media (max-width: 800px) {
  .auth-shell {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  .auth-story {
    padding: 12px 0 0;
  }
}
</style>
