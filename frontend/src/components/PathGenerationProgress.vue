<template>
  <section v-if="state.status !== 'idle'" class="path-generation" :class="`is-${state.status}`" aria-live="polite">
    <div class="generation-head">
      <div>
        <strong>{{ state.status === 'failed' ? '生成未完成' : state.phaseLabel }}</strong>
        <span>{{ state.status === 'failed' ? `停在：${state.error?.phaseLabel || state.phaseLabel}` : progressHint }}</span>
      </div>
      <b>{{ state.progress }}%</b>
    </div>
    <el-progress
      :percentage="state.progress"
      :status="progressStatus"
      :stroke-width="8"
      :show-text="false"
    />
    <ol class="generation-steps">
      <li v-for="step in state.steps" :key="step.key" :class="`is-${step.status}`">
        <span aria-hidden="true"></span>
        {{ step.label }}
      </li>
    </ol>
    <div v-if="state.status === 'failed'" class="generation-error">
      <p>{{ state.error?.message }}</p>
      <button type="button" class="retry-button" @click="$emit('retry')">重新生成</button>
    </div>
    <p v-else class="generation-note">这是当前处理阶段，不代表服务端精确耗时。</p>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  state: { type: Object, required: true }
})

defineEmits(['retry'])

const progressStatus = computed(() => {
  if (props.state.status === 'failed') return 'exception'
  if (props.state.status === 'completed') return 'success'
  return undefined
})

const progressHint = computed(() => (
  props.state.status === 'completed' ? '学习路径已准备好' : '正在处理，请保持页面打开'
))
</script>

<style scoped>
.path-generation {
  display: grid;
  gap: 12px;
  margin-top: 18px;
  padding: 16px;
  border: 1px solid rgba(24, 48, 34, 0.12);
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.5);
}

.path-generation.is-failed {
  border-color: rgba(181, 69, 58, 0.26);
  background: rgba(181, 69, 58, 0.05);
}

.generation-head,
.generation-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.generation-head > div {
  display: grid;
  gap: 3px;
}

.generation-head strong { color: var(--ink-strong); font-size: 0.9rem; }
.generation-head span,
.generation-note { color: var(--ink-faint); font-size: 0.72rem; }
.generation-head b { color: var(--brand-700); font-size: 0.9rem; }

.generation-steps {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.generation-steps li {
  display: flex;
  align-items: center;
  gap: 5px;
  color: var(--ink-faint);
  font-size: 0.68rem;
  line-height: 1.3;
}

.generation-steps li > span {
  width: 7px;
  height: 7px;
  flex: 0 0 auto;
  border-radius: 50%;
  background: rgba(28, 27, 25, 0.16);
}

.generation-steps .is-running,
.generation-steps .is-completed { color: var(--ink-default); }
.generation-steps .is-running > span { background: var(--brand-600); box-shadow: 0 0 0 4px rgba(var(--brand-rgb), 0.12); }
.generation-steps .is-completed > span { background: var(--success-500, #3f7d5d); }
.generation-steps .is-failed { color: var(--danger-500, #b5453a); }
.generation-steps .is-failed > span { background: var(--danger-500, #b5453a); }

.generation-error p,
.generation-note { margin: 0; line-height: 1.5; }
.generation-error p { color: var(--danger-500, #9f3f36); font-size: 0.78rem; }

.retry-button {
  flex: 0 0 auto;
  border: 0;
  border-radius: 10px;
  padding: 8px 12px;
  color: #fff;
  background: var(--ink-strong, #22201d);
  cursor: pointer;
}

@media (max-width: 680px) {
  .generation-steps { grid-template-columns: 1fr 1fr; }
}
</style>
