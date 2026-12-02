<template><el-input :model-value="text" type="textarea" :autosize="{ minRows: 5, maxRows: 12 }" :disabled="disabled" placeholder="请简洁说明你的思路和关键结论" @update:model-value="$emit('update:modelValue', { text: $event })" /></template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ modelValue: { type: Object, default: () => ({}) }, disabled: Boolean })
defineEmits(['update:modelValue'])
const text = computed(() => props.modelValue?.text || '')
</script>
