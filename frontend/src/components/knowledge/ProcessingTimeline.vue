<template>
  <div v-if="job" class="timeline" :class="presentation.tone">
    <div class="timeline-head">
      <div>
        <strong>{{ presentation.label }}</strong>
        <span v-if="job.attempts">已尝试 {{ job.attempts }} 次</span>
      </div>
      <b>{{ presentation.progress }}%</b>
    </div>
    <el-progress
      :percentage="presentation.progress"
      :show-text="false"
      :status="progressStatus"
      :stroke-width="6"
    />
    <div class="stage-track" aria-label="处理阶段">
      <span
        v-for="(stage, index) in visibleStages"
        :key="stage.key"
        :class="{ complete: index <= activeIndex, current: stage.key === effectiveStage }"
      >
        {{ stage.label }}
      </span>
    </div>
    <button
      v-if="presentation.retryable"
      type="button"
      class="btn-secondary retry"
      :disabled="retrying"
      @click="$emit('retry')"
    >
      {{ retrying ? '正在重试…' : '从断点重试' }}
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { jobPresentation, stageIndex } from '../../utils/knowledgeJobs.mjs'

const props = defineProps({
  job: { type: Object, default: null },
  retrying: Boolean
})
defineEmits(['retry'])

const presentation = computed(() => jobPresentation(props.job || {}))
const effectiveStage = computed(() =>
  props.job?.stage === 'failed'
    ? props.job?.last_successful_stage
    : props.job?.stage
)
const activeIndex = computed(() => stageIndex(effectiveStage.value))
const progressStatus = computed(() => {
  if (presentation.value.tone === 'error') return 'exception'
  if (presentation.value.tone === 'success') return 'success'
  return undefined
})

const visibleStages = [
  { key: 'queued', label: '接收' },
  { key: 'parsing', label: '解析' },
  { key: 'classifying', label: '识别科目' },
  { key: 'vectorizing', label: '索引' },
  { key: 'analyzing', label: '分析' },
  { key: 'generating_resources', label: '资料' },
  { key: 'generating_graph', label: '图谱' },
  { key: 'ready', label: '完成' }
]
</script>

<style scoped>
.timeline {
  display: grid;
  gap: 10px;
  padding: 14px 16px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.timeline.error {
  border-color: rgba(181, 69, 58, 0.3);
  background: var(--danger-soft);
}

.timeline-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.timeline-head > div {
  display: grid;
  gap: 2px;
}

.timeline-head strong {
  font-size: 0.84rem;
  color: var(--ink-strong);
}

.timeline-head span {
  font-size: 0.7rem;
  color: var(--ink-faint);
}

.timeline-head b {
  font: 600 0.78rem var(--font-mono);
  color: var(--ink-soft);
}

.stage-track {
  display: flex;
  flex-wrap: nowrap;
  gap: 0;
  overflow-x: auto;
  padding-bottom: 2px;
  scrollbar-width: thin;
}

.stage-track span {
  position: relative;
  flex: 1 0 auto;
  padding: 4px 8px 4px 0;
  color: var(--ink-faint);
  font-size: 0.68rem;
  white-space: nowrap;
}

.stage-track span:not(:last-child)::after {
  content: '›';
  margin-left: 8px;
  color: var(--ink-faint);
  opacity: 0.55;
  font-weight: 400;
}

.stage-track span.complete {
  color: var(--ink-default);
}

.stage-track span.current {
  font-weight: 700;
  color: var(--brand-600);
}

.retry {
  justify-self: start;
  min-height: 32px;
  padding: 0 12px;
  font-size: 0.76rem;
  border-color: var(--danger-500);
  color: var(--danger-500);
}

.retry:hover {
  background: var(--danger-soft);
}
</style>
