<template>
  <el-radio-group v-model="value" class="choice-list" :disabled="disabled">
    <el-radio :label="true">正确</el-radio>
    <el-radio :label="false">错误</el-radio>
  </el-radio-group>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ modelValue: { type: Object, default: () => ({}) }, disabled: Boolean })
const emit = defineEmits(['update:modelValue'])
const value = computed({ get: () => props.modelValue?.value, set: current => emit('update:modelValue', { value: current }) })
</script>
<style scoped>
.choice-list{display:grid;width:100%;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;padding:0;border:0;border-radius:0;background:transparent;box-shadow:none}.choice-list :deep(.el-radio){box-sizing:border-box;justify-content:center;height:auto;margin:0;padding:12px;border:1px solid var(--color-border);border-radius:var(--radius);background:#fff}.choice-list :deep(.el-radio.is-checked){border-color:var(--color-primary);background:var(--color-primary-soft)}
</style>
