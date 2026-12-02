<template>
  <section class="subject-confirmation" :class="mode">
    <header>
      <div>
        <span>{{ mode === 'confirm' ? '需要你确认' : '修改科目归档' }}</span>
        <h3>{{ mode === 'confirm' ? 'AI 对这份资料的科目判断不够确定' : '资料会同步迁移到新的讯飞知识库' }}</h3>
      </div>
      <b v-if="confidence !== null">{{ Math.round(confidence * 100) }}%</b>
    </header>
    <p v-if="classification.evidence" class="evidence">{{ classification.evidence }}</p>
    <div v-if="candidates.length" class="candidates">
      <button
        v-for="candidate in candidates"
        :key="candidate.subject"
        type="button"
        :class="{ active: subject === candidate.subject }"
        @click="subject = candidate.subject"
      >
        {{ candidate.subject }}
        <small v-if="candidate.confidence !== undefined">{{ Math.round(candidate.confidence * 100) }}%</small>
      </button>
    </div>
    <div class="confirm-row">
      <el-input v-model="subject" maxlength="100" placeholder="输入正确的科目名称，新科目会自动创建" />
      <button type="button" class="btn-primary" :disabled="!subject.trim() || loading" @click="submit">
        {{ loading ? '正在同步…' : mode === 'confirm' ? '确认并继续' : '保存科目' }}
      </button>
      <button v-if="mode === 'edit'" type="button" class="btn-text" :disabled="loading" @click="$emit('cancel')">取消</button>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  classification: { type: Object, default: () => ({}) },
  currentSubject: { type: String, default: '' },
  mode: { type: String, default: 'confirm' },
  loading: Boolean
})
const emit = defineEmits(['confirm', 'cancel'])
const subject = ref('')

const confidence = computed(() => {
  const value = Number(props.classification?.confidence)
  return Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : null
})
const candidates = computed(() => {
  const values = [
    props.classification?.subject
      ? { subject: props.classification.subject, confidence: props.classification.confidence }
      : null,
    ...(props.classification?.candidates || [])
  ].filter(Boolean)
  return values.filter((item, index) =>
    item.subject && values.findIndex((candidate) => candidate.subject === item.subject) === index
  )
})

watch(
  () => [props.classification?.subject, props.currentSubject, props.mode],
  () => { subject.value = props.classification?.subject || props.currentSubject || '' },
  { immediate: true }
)

function submit() {
  const value = subject.value.trim()
  if (value && !props.loading) emit('confirm', value)
}
</script>

<style scoped>
.subject-confirmation {
  display: grid;
  gap: 12px;
  margin-bottom: 16px;
  padding: 16px;
  border: 1px solid color-mix(in srgb, var(--warning-500) 35%, var(--line-default));
  border-radius: var(--radius-md);
  background: var(--warning-soft);
}
.subject-confirmation.edit { background: var(--surface-muted); border-color: var(--line-strong); }
header, .confirm-row { display: flex; align-items: center; gap: 10px; }
header { justify-content: space-between; }
header span { color: var(--warning-500); font-size: .7rem; font-weight: 700; }
header h3 { margin: 4px 0 0; font-size: .9rem; }
header b { font: 700 1.1rem var(--font-mono); color: var(--warning-500); }
.evidence { margin: 0; color: var(--ink-soft); font-size: .78rem; line-height: 1.65; }
.candidates { display: flex; flex-wrap: wrap; gap: 6px; }
.candidates button { border: 1px solid var(--line-default); border-radius: 999px; padding: 6px 10px; background: var(--surface-default); color: var(--ink-default); cursor: pointer; }
.candidates button.active { border-color: var(--accent-500); color: var(--accent-600); background: var(--accent-soft); }
.candidates small { margin-left: 4px; color: var(--ink-faint); }
.confirm-row :deep(.el-input) { flex: 1; min-width: 150px; }
.confirm-row .btn-primary { min-height: 38px; white-space: nowrap; }
@media (max-width: 680px) { .confirm-row { flex-wrap: wrap; } .confirm-row :deep(.el-input) { flex-basis: 100%; } }
</style>
