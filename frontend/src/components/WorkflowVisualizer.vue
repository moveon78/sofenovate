<template>
  <section class="workflow-visualizer" :class="{ compact }">
    <div class="workflow-hero">
      <div>
        <h3>{{ headline }}</h3>
        <p>{{ caption }}</p>
      </div>
      <div class="workflow-stats">
        <div>
          <span>角色数</span>
          <strong>{{ stageCards.length }}</strong>
        </div>
        <div>
          <span>完成步骤</span>
          <strong>{{ completedCount }}</strong>
        </div>
        <div>
          <span>引用证据</span>
          <strong>{{ totalCitations }}</strong>
        </div>
      </div>
    </div>

    <div class="workflow-track">
      <article
        v-for="(card, index) in stageCards"
        :key="card.step_name"
        class="stage-card"
        :class="[`tone-${card.tone}`, `status-${card.statusKey}`]"
      >
        <div class="stage-badge">
          <span>{{ index + 1 }}</span>
          <i v-if="index < stageCards.length - 1"></i>
        </div>

        <div class="stage-main">
          <div class="stage-top">
            <div class="stage-title-wrap">
              <div class="stage-icon">
                <el-icon><component :is="card.icon" /></el-icon>
              </div>
              <div>
                <strong>{{ card.step_name }}</strong>
                <p>{{ card.summary }}</p>
              </div>
            </div>
            <div class="stage-tags">
              <el-tag size="small" effect="plain">{{ card.agent }}</el-tag>
              <el-tag size="small" :type="card.statusType" effect="plain">{{ card.statusText }}</el-tag>
            </div>
          </div>

          <div class="stage-evidence">
            <div>
              <span>接收内容</span>
              <p>{{ card.input || '等待输入当前任务上下文' }}</p>
            </div>
            <div>
              <span>产出结果</span>
              <p>{{ card.output || '将根据当前目标生成结果' }}</p>
            </div>
          </div>

          <div class="stage-footer">
            <span>协作说明：{{ card.handoff }}</span>
            <span>{{ card.citationCount }} 条依据</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import {
  UserFilled,
  Guide,
  MagicStick,
  CircleCheckFilled,
  Search,
} from '@element-plus/icons-vue'

const props = defineProps({
  logs: {
    type: Array,
    default: () => []
  },
  previewSteps: {
    type: Array,
    default: () => []
  },
  headline: {
    type: String,
    default: '多角色协同工作流'
  },
  caption: {
    type: String,
    default: '不同角色会按顺序接力，完成画像分析、知识检索、内容生成与安全校验。'
  },
  compact: {
    type: Boolean,
    default: false
  }
})

const STEP_META = {
  '画像分析': {
    icon: UserFilled,
    agent: 'Profile Agent',
    summary: '结合学习画像、练习记录和目标，判断内容粒度与难度。',
    handoff: '把学习者画像与当前主题交给下游角色继续处理。',
    tone: 'blue'
  },
  '路径规划': {
    icon: Guide,
    agent: 'Path Agent',
    summary: '决定当前内容在学习路径中的位置与先后顺序。',
    handoff: '把阶段目标和优先知识点交给后续生成角色。',
    tone: 'amber'
  },
  '资料检索': {
    icon: Search,
    agent: 'Knowledge Retriever',
    summary: '从课程知识库、章节片段和关键词中检索证据。',
    handoff: '把可引用的知识片段提供给生成角色作为依据。',
    tone: 'violet'
  },
  '资源生成': {
    icon: MagicStick,
    agent: 'Resource Agent',
    summary: '生成讲解文档、知识导图、练习题、代码示例或动画分镜。',
    handoff: '把结构化内容交由最终校验角色进行核查。',
    tone: 'green'
  },
  '智能辅导': {
    icon: MagicStick,
    agent: 'Tutoring Agent',
    summary: '面向当前问题进行讲解、拆解与追问引导。',
    handoff: '把回答草稿和上下文交给安全角色复核。',
    tone: 'green'
  },
  '安全校验': {
    icon: CircleCheckFilled,
    agent: 'Safety Agent',
    summary: '对结果进行可读性、规范性和内容安全的最终检查。',
    handoff: '确认输出可直接面向学习者展示。',
    tone: 'slate'
  }
}

const previewCards = computed(() => {
  return props.previewSteps.map((step, index) => {
    const meta = STEP_META[step.title] || {}
    return {
      step_name: step.title,
      summary: step.desc || meta.summary || '等待执行该协同步骤',
      handoff: meta.handoff || '完成当前步骤后将继续传递给下一个角色。',
      agent: meta.agent || 'Agent',
      icon: meta.icon || MagicStick,
      tone: meta.tone || 'blue',
      statusKey: index === 0 ? 'active' : 'pending',
      statusText: index === 0 ? '即将开始' : '待接力',
      statusType: index === 0 ? 'warning' : 'info',
      input: '由上一步角色传入当前任务上下文',
      output: step.desc || '将生成本步骤对应结果',
      citationCount: 0
    }
  })
})

const stageCards = computed(() => {
  if (!props.logs.length) return previewCards.value
  return props.logs.map((log) => {
    const meta = STEP_META[log.step_name] || {}
    const statusKey = log.status === 'failed' ? 'failed' : log.status === 'running' ? 'active' : 'done'
    return {
      step_name: log.step_name,
      summary: meta.summary || '该角色已完成对应工作。',
      handoff: meta.handoff || '该步骤完成后继续传递到下游。',
      agent: simplifyAgentName(log.agent_name || meta.agent || 'Agent'),
      icon: meta.icon || MagicStick,
      tone: meta.tone || 'blue',
      statusKey,
      statusText: log.status === 'failed' ? '异常' : log.status === 'running' ? '处理中' : '已完成',
      statusType: log.status === 'failed' ? 'danger' : log.status === 'running' ? 'warning' : 'success',
      input: log.input_summary,
      output: log.output_summary,
      citationCount: Array.isArray(log.citations) ? log.citations.length : 0
    }
  })
})

const completedCount = computed(() => stageCards.value.filter(item => item.statusKey === 'done').length)
const totalCitations = computed(() => stageCards.value.reduce((sum, item) => sum + item.citationCount, 0))

function simplifyAgentName(name = '') {
  return String(name).replace(/^ResourceAgent-/, 'ResourceAgent / ')
}
</script>

<style scoped>
.workflow-visualizer {
  display: grid;
  gap: 16px;
}

.workflow-hero {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  align-items: flex-start;
}

.workflow-hero h3 {
  margin: 0;
  font-size: 18px;
}

.workflow-hero p {
  margin: 6px 0 0;
  color: var(--color-muted);
  line-height: 1.7;
}

.workflow-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(88px, 1fr));
  gap: 10px;
  min-width: 280px;
}

.workflow-stats div {
  padding: 12px;
  background: var(--surface-base);
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 14px;
}

.workflow-stats span,
.stage-evidence span,
.stage-footer span {
  color: var(--color-muted);
  font-size: 12px;
}

.workflow-stats strong {
  display: block;
  margin-top: 6px;
  font-size: 22px;
}

.workflow-track {
  display: grid;
  gap: 12px;
}

.stage-card {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr);
  gap: 14px;
  padding: 16px;
  border-radius: 18px;
  border: 1px solid var(--color-border);
  background: #fff;
}

.stage-card.tone-blue { background: linear-gradient(180deg, #f8fbff, #ffffff); border-color: #bfdbfe; }
.stage-card.tone-violet { background: linear-gradient(180deg, #fbf8ff, #ffffff); border-color: #ddd6fe; }
.stage-card.tone-amber { background: linear-gradient(180deg, #fffaf0, #ffffff); border-color: #fde68a; }
.stage-card.tone-green { background: linear-gradient(180deg, #f4fcf7, #ffffff); border-color: #bbf7d0; }
.stage-card.tone-slate { background: linear-gradient(180deg, #f8fafc, #ffffff); border-color: #cbd5e1; }

.stage-card.status-active {
  box-shadow: 0 12px 28px rgba(37, 99, 235, 0.12);
}

.stage-badge {
  display: grid;
  justify-items: center;
  align-content: start;
  gap: 8px;
}

.stage-badge span {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: 50%;
  background: var(--brand-600);
  color: #fff;
  font-weight: 800;
}

.stage-badge i {
  width: 2px;
  min-height: 100%;
  background: linear-gradient(180deg, rgba(37, 99, 235, 0.28), rgba(148, 163, 184, 0));
}

.stage-main {
  display: grid;
  gap: 12px;
}

.stage-top,
.stage-footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.stage-title-wrap {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.stage-icon {
  display: grid;
  width: 42px;
  height: 42px;
  place-items: center;
  border-radius: 14px;
  background: var(--surface-base);
  color: var(--brand-600);
  border: 1px solid rgba(191, 219, 254, 0.9);
  font-size: 18px;
}

.stage-title-wrap strong {
  display: block;
  font-size: 16px;
}

.stage-title-wrap p {
  margin: 6px 0 0;
  color: #64748b;
  line-height: 1.7;
  font-size: 13px;
}

.stage-tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.stage-evidence {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.stage-evidence div {
  padding: 12px;
  background: var(--surface-base);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 14px;
}

.stage-evidence p {
  margin: 6px 0 0;
  color: #334155;
  line-height: 1.8;
  white-space: pre-wrap;
}

.compact .workflow-hero h3 {
  font-size: 17px;
}

@media (max-width: 900px) {
  .workflow-hero,
  .stage-top,
  .stage-footer {
    flex-direction: column;
  }

  .workflow-stats,
  .stage-evidence {
    grid-template-columns: 1fr;
  }
}
</style>
