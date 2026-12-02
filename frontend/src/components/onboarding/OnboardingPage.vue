<template>
  <main class="onboard">
    <header class="top">
      <div class="brand">
        <span class="mark">学</span>
        <strong>智能学习</strong>
      </div>
      <button type="button" class="link" @click="$emit('login')">登录</button>
    </header>

    <section class="panel">
      <h1>选择学习重点</h1>

      <div class="goals" role="list">
        <button
          v-for="goal in goals"
          :key="goal.value"
          type="button"
          class="goal"
          :class="{ selected: selectedGoal === goal.value }"
          :aria-pressed="selectedGoal === goal.value"
          @click="selectGoal(goal.value)"
        >
          <strong>{{ goal.label }}</strong>
          <span>{{ goal.description }}</span>
        </button>
      </div>

      <button
        type="button"
        class="primary"
        :disabled="!selectedGoal"
        @click="$emit('continue')"
      >
        继续
      </button>
    </section>
  </main>
</template>

<script setup>
import { computed } from 'vue'
import { onboardingGoals } from '../../config/onboarding'

const props = defineProps({
  modelValue: { type: Object, required: true }
})

const emit = defineEmits(['update:modelValue', 'login', 'continue'])

const goals = onboardingGoals
const selectedGoal = computed(() => props.modelValue.goal || '')

function selectGoal(value) {
  emit('update:modelValue', { ...props.modelValue, goal: value })
}
</script>

<style scoped>
.onboard {
  min-height: 100vh;
  display: grid;
  grid-template-rows: auto 1fr;
  background: var(--page-shell);
}

.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--line-default);
  background: var(--surface-base);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.mark {
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border-radius: 6px;
  background: var(--brand-600);
  color: #fff;
  font-size: 0.8rem;
  font-weight: 700;
}

.brand strong {
  font-size: 0.9rem;
  font-weight: 650;
  color: var(--ink-strong);
}

.link {
  border: 0;
  background: transparent;
  color: var(--brand-600);
  font-weight: 600;
  font-size: 0.875rem;
  cursor: pointer;
  padding: 6px 8px;
  border-radius: 6px;
}

.link:hover { background: var(--brand-tint); }

.panel {
  width: min(420px, calc(100% - 32px));
  margin: 48px auto;
  padding: 0;
}

.panel h1 {
  margin: 0 0 20px;
  font-size: 1.35rem;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--ink-strong);
}

.goals {
  display: grid;
  gap: 8px;
}

.goal {
  display: grid;
  gap: 2px;
  padding: 14px 14px;
  text-align: left;
  border: 1px solid var(--line-default);
  border-radius: 10px;
  background: var(--surface-base);
  cursor: pointer;
  transition: border-color 120ms ease, background 120ms ease, box-shadow 120ms ease;
}

.goal:hover {
  border-color: var(--line-strong);
  background: var(--surface-muted);
}

.goal.selected {
  border-color: var(--brand-600);
  background: var(--brand-tint);
  box-shadow: 0 0 0 1px var(--brand-600);
}

.goal strong {
  font-size: 0.95rem;
  font-weight: 650;
  color: var(--ink-strong);
}

.goal span {
  font-size: 0.8rem;
  color: var(--ink-soft);
}

.primary {
  width: 100%;
  margin-top: 16px;
  min-height: 40px;
  border: 1px solid var(--brand-700);
  border-radius: 8px;
  background: var(--brand-600);
  color: #fff;
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
  transition: background 120ms ease;
}

.primary:hover:not(:disabled) { background: var(--brand-700); }
.primary:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

@media (max-width: 520px) {
  .panel { margin-top: 28px; }
}
</style>
