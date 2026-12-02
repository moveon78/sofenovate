<template>
  <SingleChoiceQuestion v-if="normalizedType === 'single_choice'" v-model="answer" :question="question" :disabled="disabled" />
  <MultipleChoiceQuestion v-else-if="normalizedType === 'multiple_choice'" v-model="answer" :question="question" :disabled="disabled" />
  <TrueFalseQuestion v-else-if="normalizedType === 'true_false'" v-model="answer" :disabled="disabled" />
  <FillBlankQuestion v-else-if="normalizedType === 'fill_blank'" v-model="answer" :question="question" :disabled="disabled" />
  <ShortAnswerQuestion v-else v-model="answer" :disabled="disabled" />
</template>

<script setup>
import { computed } from 'vue'
import SingleChoiceQuestion from './SingleChoiceQuestion.vue'
import MultipleChoiceQuestion from './MultipleChoiceQuestion.vue'
import TrueFalseQuestion from './TrueFalseQuestion.vue'
import FillBlankQuestion from './FillBlankQuestion.vue'
import ShortAnswerQuestion from './ShortAnswerQuestion.vue'

const props = defineProps({ question: { type: Object, required: true }, modelValue: { type: Object, default: () => ({}) }, disabled: Boolean })
const emit = defineEmits(['update:modelValue'])
const normalizedType = computed(() => props.question?.question_type === 'essay' ? 'short_answer' : props.question?.question_type || 'single_choice')
const answer = computed({ get: () => props.modelValue || {}, set: value => emit('update:modelValue', value || {}) })
</script>
