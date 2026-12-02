<template>
  <SpotlightCard
    tag="article"
    class="resource-card"
    :class="{
      completed: resource.learning_status === 'completed',
      priority: isPriority
    }"
    radius="lg"
  >
    <div class="resource-card-top">
      <div class="resource-badge-row">
        <span v-if="isPriority" class="badge next">下一步</span>
        <span class="badge" :class="type.tag">{{ type.label }}</span>
        <span class="badge plain">{{ DIFF_TEXT[resource.difficulty] || resource.difficulty }}</span>
        <span class="badge status">{{ status.label }}</span>
      </div>
      <span class="resource-date">{{ formatTime(resource.completed_at || resource.created_at) }}</span>
    </div>

    <div class="resource-card-body">
      <h4>{{ resource.title }}</h4>
      <p>{{ preview || '暂无内容预览' }}</p>
    </div>

    <dl class="resource-context">
      <div v-if="sourcePath">
        <dt>关联路径</dt>
        <dd>{{ sourcePath }}</dd>
      </div>
      <div v-if="relatedKnowledge">
        <dt>关联知识</dt>
        <dd>{{ relatedKnowledge }}</dd>
      </div>
      <div>
        <dt>生成依据</dt>
        <dd>{{ resource.generation_reason || evidenceLabel }}</dd>
      </div>
    </dl>

    <div class="resource-evidence">
      <span>{{ evidenceLabel }}</span>
    </div>

    <div class="resource-card-footer">
      <span class="resource-time">{{ resource.estimated_minutes || 5 }} 分钟</span>
      <div class="resource-progress" aria-label="学习进度">
        <span>{{ Number(resource.progress_percent || 0) }}%</span>
        <el-progress :percentage="Number(resource.progress_percent || 0)" :show-text="false" :stroke-width="5" />
      </div>
      <div class="resource-actions">
        <button type="button" class="btn-text" @click="$emit('detail', resource)">详情</button>
        <button
          v-if="resource.learning_status === 'completed'"
          type="button"
          class="btn-secondary"
          @click="$emit('relearn', resource)"
        >
          重看
        </button>
        <button v-else type="button" class="btn-primary" @click="$emit('detail', resource)">
          开始
        </button>
      </div>
    </div>
  </SpotlightCard>
</template>

<script setup>
import { computed } from 'vue'
import {
  DIFF_TEXT,
  formatTime,
  resourcePreviewText,
  statusMeta,
  typeMeta
} from '../../utils/resourceHelpers.mjs'
import { resourceEvidenceLabel } from '../../utils/mastery.mjs'
import { SpotlightCard } from '../bits'

const props = defineProps({
  resource: { type: Object, required: true },
  isPriority: { type: Boolean, default: false }
})

defineEmits(['detail', 'relearn'])

const type = computed(() => typeMeta(props.resource.resource_type))
const status = computed(() => statusMeta(props.resource.learning_status))
const preview = computed(() => resourcePreviewText(props.resource))
const evidenceLabel = computed(() => resourceEvidenceLabel(props.resource))
const sourcePath = computed(() => props.resource.source_path || props.resource.subject || '')
const relatedKnowledge = computed(() => (props.resource.related_knowledge_points || props.resource.tags || [])
  .map(item => String(item || '').trim())
  .filter(Boolean)
  .slice(0, 3)
  .join('、'))
</script>

<style scoped>
.resource-card {
  display: grid;
  align-content: start;
  gap: 12px;
  min-height: 240px;
  padding: 18px;
  cursor: default;
}

.resource-card :deep(.spotlight-body) {
  display: grid;
  align-content: start;
  gap: 12px;
  min-height: 100%;
  height: 100%;
}

.resource-card.completed {
  background: var(--success-soft);
  border-color: rgba(61, 107, 79, 0.22);
}

.resource-card.priority {
  border-color: rgba(139, 107, 74, 0.35);
  box-shadow: 0 10px 24px rgba(28, 27, 25, 0.06);
}

.resource-card-top {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: flex-start;
}

.resource-badge-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.badge {
  display: inline-flex;
  align-items: center;
  min-height: 22px;
  padding: 0 8px;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 600;
  background: var(--brand-soft);
  color: var(--brand-700);
}

.badge.primary {
  background: var(--brand-soft);
  color: var(--brand-700);
}
.badge.success {
  background: var(--success-soft);
  color: var(--success-500);
}
.badge.warning {
  background: var(--warning-soft);
  color: var(--warning-500);
}
.badge.danger {
  background: var(--danger-soft);
  color: var(--danger-500);
}
.badge.info {
  background: var(--info-soft);
  color: var(--info-500);
}
.badge.plain,
.badge.status {
  background: var(--surface-muted);
  color: var(--ink-soft);
  border: 1px solid var(--line-default);
}
.badge.next {
  background: var(--accent-soft);
  color: var(--accent-600);
}

.resource-date {
  color: var(--ink-faint);
  font-size: 0.68rem;
  white-space: nowrap;
}

.resource-card-body h4 {
  margin: 0 0 8px;
  font-size: 0.95rem;
  line-height: 1.4;
  color: var(--ink-strong);
}

.resource-card-body p {
  margin: 0;
  color: var(--ink-soft);
  font-size: 0.78rem;
  line-height: 1.65;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.resource-evidence {
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--brand-700);
}

.resource-context {
  display: grid;
  gap: 6px;
  margin: 0;
}

.resource-context div {
  display: grid;
  gap: 2px;
}

.resource-context dt {
  color: var(--ink-faint);
  font-size: .67rem;
}

.resource-context dd {
  margin: 0;
  color: var(--ink-soft);
  font-size: .72rem;
  line-height: 1.45;
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.resource-card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-top: auto;
  padding-top: 4px;
}

.resource-time {
  color: var(--ink-faint);
  font-size: 0.72rem;
}

.resource-progress {
  display: grid;
  grid-template-columns: 28px minmax(52px, 1fr);
  align-items: center;
  gap: 5px;
  flex: 1;
  min-width: 92px;
  max-width: 132px;
}

.resource-progress span {
  color: var(--ink-faint);
  font-size: .68rem;
  font-variant-numeric: tabular-nums;
}

.resource-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: flex-end;
}

.resource-actions .btn-primary,
.resource-actions .btn-secondary {
  min-height: 34px;
  padding: 0 12px;
  font-size: 0.76rem;
}
</style>
