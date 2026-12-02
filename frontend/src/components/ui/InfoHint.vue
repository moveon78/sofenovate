<template>
  <span class="info-hint">
    <button type="button" class="info-hint-trigger" :aria-label="title" @click="visible = true">
      <el-icon><QuestionFilled /></el-icon>
    </button>
    <el-dialog v-model="visible" :title="title" width="480px" append-to-body>
      <div class="info-hint-body">
        <slot>
          <p v-for="(line, index) in lines" :key="index">{{ line }}</p>
        </slot>
      </div>
    </el-dialog>
  </span>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  title: { type: String, default: '功能说明' },
  content: { type: [String, Array], default: '' }
})

const visible = ref(false)
const lines = computed(() => {
  if (Array.isArray(props.content)) return props.content.filter(Boolean)
  if (typeof props.content === 'string' && props.content.trim()) return [props.content]
  return []
})
</script>

<style scoped>
.info-hint {
  display: inline-flex;
  vertical-align: middle;
}

.info-hint-trigger {
  display: inline-grid;
  width: 22px;
  height: 22px;
  place-items: center;
  padding: 0;
  border: 0;
  border-radius: 999px;
  color: var(--ink-faint);
  background: var(--surface-muted);
}

.info-hint-trigger:hover {
  color: var(--brand-700);
  background: var(--brand-soft);
}

.info-hint-body {
  color: var(--ink-default);
  line-height: 1.7;
}

.info-hint-body p {
  margin: 0 0 10px;
}

.info-hint-body p:last-child {
  margin-bottom: 0;
}
</style>
