<template>
  <section class="detail">
    <div v-if="loading" class="empty-detail">正在读取资料…</div>
    <div v-else-if="!document" class="empty-detail">
      <EmptyState
        title="尚未选择资料"
        description="从左侧选择一份资料，查看 AI 生成的学习成果。"
      />
    </div>
    <template v-else>
      <header class="detail-head">
        <div class="detail-title">
          <div class="title-meta">
            <span class="subject-label">{{ document.subject || 'AI 识别中' }}</span>
            <span v-if="document.status === 'ready'" class="ready-dot">就绪</span>
          </div>
          <h2 :title="document.file_name">{{ document.file_name }}</h2>
        </div>
        <div class="detail-actions">
          <button v-if="document.status === 'ready'" type="button" class="btn-text" @click="editingSubject = !editingSubject">
            修改科目
          </button>
          <button type="button" class="btn-secondary" @click="$emit('open', 'resources')">资源</button>
          <button type="button" class="btn-text" @click="$emit('open', 'graph')">图谱</button>
          <button type="button" class="btn-text" @click="$emit('open', 'practice')">练习</button>
          <button type="button" class="btn-text" @click="$emit('open', 'tutor')">辅导</button>
        </div>
      </header>

      <SubjectConfirmation
        v-if="document.requires_subject_confirmation || editingSubject"
        :classification="document.classification"
        :current-subject="document.subject"
        :mode="document.requires_subject_confirmation ? 'confirm' : 'edit'"
        :loading="subjectLoading"
        @confirm="submitSubject"
        @cancel="editingSubject = false"
      />

      <ProcessingTimeline
        :job="document.job"
        :retrying="retryLoading"
        @retry="$emit('retry')"
      />

      <el-tabs v-model="tab" class="detail-tabs">
        <el-tab-pane label="学习概览" name="overview">
          <div class="metric-strip" aria-label="处理成果统计">
            <div class="metric-chip">
              <b>{{ document.chunks?.length || 0 }}</b>
              <span>知识分段</span>
            </div>
            <div class="metric-chip">
              <b>{{ document.resource_ids?.length || 0 }}</b>
              <span>学习资源</span>
            </div>
            <div class="metric-chip">
              <b>{{ document.question_ids?.length || 0 }}</b>
              <span>练习题</span>
            </div>
            <div class="metric-chip">
              <b>{{ document.graph_counts?.nodes || 0 }}</b>
              <span>图谱节点</span>
            </div>
          </div>

          <article class="summary-block">
            <h3>AI 概要</h3>
            <p class="summary-content">{{ document.summary || pendingText }}</p>
          </article>

          <div v-if="concepts.length || objectives.length" class="overview-bottom">
            <div v-if="concepts.length" class="concepts">
              <h3>核心概念</h3>
              <div>
                <span v-for="item in concepts" :key="item">{{ item }}</span>
              </div>
            </div>
            <div v-if="objectives.length" class="objectives">
              <h3>学习目标</h3>
              <ol>
                <li v-for="item in objectives" :key="item">{{ item }}</li>
              </ol>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="知识分段" name="chunks">
          <div v-if="document.chunks?.length" class="chunk-list">
            <article v-for="chunk in document.chunks" :key="chunk.source_key || chunk.index">
              <span>分段 {{ chunk.index }}</span>
              <p>{{ chunk.content }}</p>
            </article>
          </div>
          <p v-else class="muted">处理完成后可查看可追溯的原文分段。</p>
        </el-tab-pane>

        <el-tab-pane label="生成成果" name="artifacts">
          <div class="artifact-list">
            <article>
              <div>
                <b>学习资源</b>
                <span>{{ document.resource_ids?.length || 0 }} 份已同步到资源中心</span>
              </div>
              <button type="button" class="btn-text" @click="$emit('open', 'resources')">
                前往
              </button>
            </article>
            <article>
              <div>
                <b>私有练习</b>
                <span>{{ document.question_ids?.length || 0 }} 题仅当前账号可见</span>
              </div>
              <button type="button" class="btn-text" @click="$emit('open', 'practice')">
                前往
              </button>
            </article>
            <article>
              <div>
                <b>知识图谱</b>
                <span>
                  {{ document.graph_counts?.nodes || 0 }} 个节点 ·
                  {{ document.graph_counts?.edges || 0 }} 条关系
                </span>
              </div>
              <button type="button" class="btn-text" @click="$emit('open', 'graph')">
                前往
              </button>
            </article>
            <article>
              <div>
                <b>Spark 用量</b>
                <span>{{ totalTokens }} tokens</span>
              </div>
            </article>
          </div>
        </el-tab-pane>
      </el-tabs>
    </template>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import ProcessingTimeline from './ProcessingTimeline.vue'
import SubjectConfirmation from './SubjectConfirmation.vue'
import EmptyState from '../ui/EmptyState.vue'

const props = defineProps({
  document: { type: Object, default: null },
  loading: Boolean,
  subjectLoading: Boolean,
  retryLoading: Boolean
})

const emit = defineEmits(['retry', 'open', 'confirm-subject', 'update-subject'])

const tab = ref('overview')
const editingSubject = ref(false)
watch(() => props.document?.id, () => { editingSubject.value = false })
const concepts = computed(() => props.document?.analysis?.concepts || [])
const objectives = computed(() => props.document?.analysis?.learning_objectives || [])
const totalTokens = computed(() => props.document?.token_usage?.spark?.total_tokens || 0)
const pendingText = computed(() =>
  props.document?.job?.stage === 'failed'
    ? '本次处理未完成，可从断点重试。'
    : 'AI 正在阅读并整理这份资料。'
)

function submitSubject(subject) {
  if (props.document?.requires_subject_confirmation) emit('confirm-subject', subject)
  else emit('update-subject', subject)
}
</script>

<style scoped>
.detail {
  min-width: 0;
  min-height: 0;
}

.empty-detail {
  display: grid;
  place-items: center;
  min-height: 280px;
  color: var(--ink-faint);
  text-align: center;
  padding: 24px 12px;
}

.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 14px;
}

.title-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.subject-label {
  color: var(--accent-600);
  font-size: 0.74rem;
  font-weight: 700;
}

.ready-dot {
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--success-soft, rgba(34, 160, 107, 0.12));
  color: var(--success-500, #1f8a5b);
  font-size: 0.66rem;
  font-weight: 650;
}

.detail-title h2 {
  margin: 6px 0 0;
  font-size: 1.12rem;
  line-height: 1.35;
  letter-spacing: -0.02em;
  color: var(--ink-strong);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}

.detail-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex-shrink: 0;
}

.detail-tabs {
  margin-top: 12px;
}

.detail-tabs :deep(.el-tabs__header) {
  margin-bottom: 14px;
}

.detail-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
}

/* Compact horizontal stats — avoids empty 2×2 metric slab */
.metric-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
}

.metric-chip {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
  min-width: 0;
}

.metric-chip b {
  color: var(--ink-strong);
  font: 700 1.05rem / 1.2 var(--font-mono);
  letter-spacing: -0.02em;
}

.metric-chip span {
  color: var(--ink-faint);
  font-size: 0.7rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.summary-block,
.concepts,
.objectives,
.artifact-list article {
  border: 1px solid var(--line-default);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.summary-block {
  padding: 14px 16px;
}

.summary-block h3,
.concepts h3,
.objectives h3 {
  margin: 0 0 8px;
  font-size: 0.82rem;
  color: var(--ink-soft);
  font-weight: 650;
}

.summary-content {
  margin: 0;
  max-height: clamp(140px, 20vh, 220px);
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding-right: 8px;
  color: var(--ink-default);
  line-height: 1.7;
  white-space: pre-wrap;
  font-size: 0.84rem;
  scrollbar-width: thin;
  scrollbar-color: var(--accent-400) transparent;
}

.summary-content::-webkit-scrollbar {
  width: 6px;
}

.summary-content::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: var(--accent-400);
}

.summary-content::-webkit-scrollbar-track {
  background: transparent;
}

.overview-bottom {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
  gap: 12px;
  margin-top: 12px;
}

.concepts,
.objectives {
  padding: 14px 16px;
  min-width: 0;
}

.concepts > div {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.concepts span {
  padding: 4px 9px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent-600);
  font-size: 0.72rem;
  font-weight: 500;
}

.objectives ol {
  margin: 0;
  padding-left: 18px;
  color: var(--ink-default);
  line-height: 1.7;
  font-size: 0.82rem;
}

.chunk-list {
  display: grid;
  gap: 10px;
}

.chunk-list article {
  padding: 12px 14px;
  border-left: 2px solid var(--accent-500);
  background: var(--surface-muted);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
}

.chunk-list span {
  color: var(--ink-faint);
  font: 600 0.68rem var(--font-mono);
}

.chunk-list p {
  margin: 7px 0 0;
  line-height: 1.75;
  color: var(--ink-default);
  white-space: pre-wrap;
  font-size: 0.8rem;
}

.artifact-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.artifact-list article {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
}

.artifact-list article > div {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.artifact-list b {
  font-size: 0.82rem;
  color: var(--ink-strong);
}

.artifact-list span {
  color: var(--ink-soft);
  font-size: 0.76rem;
}

.muted {
  color: var(--ink-faint);
  font-size: 0.8rem;
}

@media (max-width: 900px) {
  .overview-bottom {
    grid-template-columns: 1fr;
  }

  .artifact-list {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .detail-head {
    flex-direction: column;
  }

  .detail-actions {
    justify-content: flex-start;
  }

  .metric-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
