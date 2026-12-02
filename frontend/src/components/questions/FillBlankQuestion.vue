<template><div class="blank-list"><el-input v-for="(_, index) in blanks" :key="index" :model-value="values[index] || ''" :disabled="disabled" :placeholder="`填写第 ${index + 1} 空`" @update:model-value="updateBlank(index, $event)" /></div></template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ question: Object, modelValue: { type: Object, default: () => ({}) }, disabled: Boolean })
const emit = defineEmits(['update:modelValue'])
const config = computed(() => { try { return JSON.parse(props.question?.answer_config || '{}') } catch { return {} } })
const blanks = computed(() => Array.isArray(config.value.blanks) && config.value.blanks.length ? config.value.blanks : [{}])
const values = computed(() => props.modelValue?.blanks || [])
function updateBlank(index, value) { const next = [...values.value]; next[index] = value; emit('update:modelValue', { blanks: next }) }
</script>
<style scoped>.blank-list{display:grid;gap:12px}</style>
