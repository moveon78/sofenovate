<template>
  <el-drawer
    :model-value="modelValue"
    title="生成学习资源"
    direction="rtl"
    size="min(420px, 94vw)"
    destroy-on-close
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="gen-form">
      <p class="gen-hint">围绕当前主题生成讲解、导图、习题或代码案例，生成后会出现在资料库中。</p>

      <label class="field">
        <span>资源类型</span>
        <el-select v-model="localType" class="field-full">
          <el-option
            v-for="item in RESOURCE_TYPES"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
      </label>

      <label class="field">
        <span>资源依据</span>
        <el-select v-model="localBankKey" class="field-full" @change="onBankChange">
          <el-option
            v-for="item in questionBankOptions"
            :key="`${item.scope}:${item.id}`"
            :label="item.label"
            :value="`${item.scope}:${item.id}`"
          >
            <small>{{ item.question_count || 0 }} 题</small>
          </el-option>
        </el-select>
      </label>
      <p v-if="resourceContext?.source_path" class="context-hint">将结合 {{ resourceContext.source_path }} 的学习记录生成。</p>

      <label class="field">
        <span>科目</span>
        <el-select
          v-model="localSubject"
          filterable
          allow-create
          default-first-option
          placeholder="选择或输入科目"
          class="field-full"
        >
          <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
        </el-select>
      </label>

      <label class="field">
        <span>难度</span>
        <el-select v-model="localDifficulty" class="field-full">
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>
      </label>

      <label class="field">
        <span>预计学习时长</span>
        <el-select v-model="localExpectedMinutes" class="field-full">
          <el-option label="5 分钟" :value="5" />
          <el-option label="15 分钟" :value="15" />
          <el-option label="30 分钟" :value="30" />
          <el-option label="45 分钟" :value="45" />
        </el-select>
      </label>

      <label class="field">
        <span>主题</span>
        <el-input
          v-model="localTopic"
          type="textarea"
          :rows="3"
          placeholder="例如：递归终止条件、列表推导式"
        />
      </label>

      <label v-if="localType === 'presentation_deck'" class="field">
        <span>PPT 模板</span>
        <el-select v-model="localTemplate" class="field-full">
          <el-option label="简约蓝" value="classic" />
          <el-option label="薄荷绿" value="mint" />
          <el-option label="深色科技" value="dark" />
          <el-option label="暖色课堂" value="warm" />
        </el-select>
      </label>

      <p v-if="documentId" class="doc-hint">
        将引用上传资料 #{{ documentId }} 作为生成上下文
      </p>

      <button
        type="button"
        class="btn-primary submit"
        :disabled="!canSubmit || loading"
        @click="submit"
      >
        {{ loading ? '生成中…' : `生成${typeLabel}` }}
      </button>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { RESOURCE_TYPES, typeMeta } from '../../utils/resourceHelpers.mjs'

const props = defineProps({
  modelValue: Boolean,
  loading: Boolean,
  subjects: { type: Array, default: () => [] },
  topic: { type: String, default: '' },
  subject: { type: String, default: '' },
  resourceType: { type: String, default: 'lecture_doc' },
  difficulty: { type: String, default: 'medium' },
  expectedMinutes: { type: Number, default: 15 },
  documentId: { type: [Number, String], default: null },
  resourceContext: { type: Object, default: null },
  bankKey: { type: String, default: 'all:all' }
})

const emit = defineEmits(['update:modelValue', 'submit', 'bank-change'])

const localType = ref(props.resourceType)
const localSubject = ref(props.subject)
const localDifficulty = ref(props.difficulty)
const localExpectedMinutes = ref(props.expectedMinutes)
const localTopic = ref(props.topic)
const localTemplate = ref('classic')
const localBankKey = ref(props.bankKey)

const questionBankOptions = computed(() => {
  const current = { id: 'all', scope: 'all', label: '当前学习状态', question_count: 0 }
  const options = props.resourceContext?.question_bank_options || []
  return [current, ...options]
})

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      localType.value = props.resourceType || 'lecture_doc'
      localSubject.value = props.subject || ''
      localDifficulty.value = props.difficulty || 'medium'
      localExpectedMinutes.value = Number(props.expectedMinutes) || 15
      localTopic.value = props.topic || ''
      localTemplate.value = 'classic'
      localBankKey.value = props.bankKey || 'all:all'
    }
  }
)

watch(() => props.bankKey, value => { localBankKey.value = value || 'all:all' })

const canSubmit = computed(
  () => Boolean(localTopic.value.trim() && localSubject.value.trim())
)

const typeLabel = computed(() => typeMeta(localType.value).label)

function submit() {
  if (!canSubmit.value || props.loading) return
  emit('submit', {
    resource_type: localType.value,
    subject: localSubject.value.trim(),
    difficulty: localDifficulty.value,
    expected_minutes: Number(localExpectedMinutes.value) || 15,
    topic: localTopic.value.trim(),
    presentation_template: localType.value === 'presentation_deck' ? localTemplate.value : undefined,
    question_bank_scope: localBankKey.value.split(':')[0] || 'all',
    question_bank_id: localBankKey.value.split(':').slice(1).join(':') || undefined
  })
}

function onBankChange(value) {
  const [scope, ...idParts] = String(value || 'all:all').split(':')
  emit('bank-change', { scope: scope || 'all', id: idParts.join(':') || null })
}
</script>

<style scoped>
.gen-form {
  display: grid;
  gap: 14px;
}

.gen-hint {
  margin: 0;
  color: var(--ink-soft);
  font-size: 0.82rem;
  line-height: 1.65;
}

.field {
  display: grid;
  gap: 6px;
}

.field > span {
  color: var(--ink-soft);
  font-size: 0.76rem;
  font-weight: 600;
}

.field-full {
  width: 100%;
}

.doc-hint {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent-600);
  font-size: 0.76rem;
  line-height: 1.5;
}

.context-hint {
  margin: -4px 0 0;
  color: var(--ink-faint);
  font-size: .75rem;
  line-height: 1.55;
}

.submit {
  min-height: 42px;
  width: 100%;
  margin-top: 4px;
}
</style>
