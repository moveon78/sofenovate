<template>
  <el-checkbox-group v-model="selected" class="choice-list" :disabled="disabled">
    <el-checkbox v-for="(option, index) in options" :key="`${index}-${option}`" :value="choiceValue(index)">{{ option }}</el-checkbox>
  </el-checkbox-group>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ question: Object, modelValue: { type: Object, default: () => ({}) }, disabled: Boolean })
const emit = defineEmits(['update:modelValue'])
const options = computed(() => { try { return JSON.parse(props.question?.options || '[]') } catch { return [] } })
const selected = computed({ get: () => props.modelValue?.selected || [], set: value => emit('update:modelValue', { selected: value || [] }) })
function choiceValue(index) { return String.fromCharCode(65 + index) }
</script>
<style scoped>
.choice-list{display:grid;width:100%;gap:12px}.choice-list :deep(.el-checkbox){box-sizing:border-box;width:100%;height:auto;margin:0;padding:12px 14px;border:1px solid var(--color-border);border-radius:var(--radius);background:#fff}.choice-list :deep(.el-checkbox.is-checked){border-color:var(--color-primary);background:var(--color-primary-soft)}.choice-list :deep(.el-checkbox__label){white-space:normal;line-height:1.6}
</style>
